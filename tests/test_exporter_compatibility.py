"""Offline xpu-smi and sysfs compatibility regressions.

Fixtures are synthetic, not hardware captures. Discovery follows Intel's
33afa129d539aaf2643a10b3883ef210b0842dce ial/cmn/cmd_discovery.cpp.
The legacy command contract follows a22960fe0c3479cb4237233c0863e5c4b6464b95
cli/src/comlet_dump.cpp and the exporter on main cc15287e227edeab53153e77d20ff84aad433391.
Run with: python3 -B -m unittest discover -s tests -v
"""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1] / "src/exporter/cockpit-intel-gpu-exporter.py"
SPEC = importlib.util.spec_from_file_location("intel_gpu_exporter_compatibility", SOURCE)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)

DISCOVERY = ("xpu-smi", "discovery")
GROUPS = "MEMORY,UTILIZATION,TEMPERATURE,POWER,CLOCK"
LEGACY_METRICS = "0,1,2,3,5,18,22,23,24,25,26"
V2_TABLE = """Device ID   Device Information
0           Device Name: fixture GPU zero
            PCI BDF Address: 0000:03:00.0
            DRM Device: /dev/dri/card0
1           Device Name: fixture GPU one
            PCI BDF Address: 0000:04:00.0
            DRM Device: /dev/dri/card1
"""
BORDERED_TABLE = """+-----------+--------------------------------------------+
| Device ID | Device Information                         |
| 0         | Device Name: fixture GPU zero              |
|           | PCI BDF Address: 0000:03:00.0               |
| 1         | Device Name: fixture GPU one               |
|           | PCI BDF Address: 0000:04:00.0               |
+-----------+--------------------------------------------+
"""
JSON_METRICS = {
    "utilization.gpu": "42.00", "power.draw": "20.00",
    "clocks.current.graphics": "1000.00", "temperature.gpu": "35.00",
    "utilization.memory": "25.00", "memory.used": "4096.00",
    "utilization.compute": "40.00", "utilization.render": "2.00",
    "utilization.media": "3.00", "utilization.copy": "1.00",
}
CSV_HEADER = (
    "Timestamp,DeviceId,Average % utilization of all GPU Engines,GPU Power (W),"
    "GPU Frequency (MHz),GPU Core Temperature (Celsius Degree),"
    "GPU Memory Utilization (%),GPU Memory Used (MiB),Compute Engine 0 (%),"
    "Render Engine 0 (%),Decoder Engine 0 (%),Encoder Engine 0 (%),Copy Engine 0 (%)\n"
)
CSV_VALUES = (42, 20, 1000, 35, 25, 4096, 40, 2, 3, 4, 1)
ZERO_FIELDS = (
    "utilization_percent", "power_watts", "frequency_mhz", "temperature_c",
    "memory_util_percent", "memory_used_mib", "compute_percent", "render_percent",
    "decoder_percent", "encoder_percent", "copy_percent",
)


def json_command(index, metrics=GROUPS):
    return ("xpu-smi", "dump", "--json", "--device", str(index),
            "--metrics", metrics, "--number", "1")


def legacy_command(index):
    return ("xpu-smi", "dump", "-d", str(index), "-m", LEGACY_METRICS,
            "-i", "1", "-n", "1")


def json_dump(index=0, metrics=None):
    return json.dumps({"timestamp": "19:00:00.000", "device": index,
                       "metrics": JSON_METRICS if metrics is None else metrics})


def csv_dump(index=0, values=CSV_VALUES):
    return CSV_HEADER + f"19:00:00.000,{index}," + ",".join(map(str, values)) + "\n"


def missing_csv_dump(index, power="N/A"):
    values = ["N/A"] * 11
    values[1] = power
    row = f"19:00:00.000, {index}, " + ", ".join(values) + "\n"
    return CSV_HEADER.replace(",", ", ") + row


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.device = Path(root.name) / "device"
        self.idle_files = {}
        self.clock = 0.0
        self.commands = []
        self.table = V2_TABLE
        self.responses = {json_command(0): json_dump()}
        guards = (
            patch.object(exporter, "DRM_DEVICE", str(self.device)),
            patch.object(exporter.subprocess, "run", side_effect=self.command),
            patch.object(exporter.time, "monotonic", side_effect=lambda: self.clock),
        )
        for guard in guards:
            guard.start()
            self.addCleanup(guard.stop)

    def add_sysfs_gpu(self):
        for gt, rate in (("gt0", 950), ("gt1", 750)):
            path = self.device / f"tile0/{gt}/gtidle/idle_residency_ms"
            path.parent.mkdir(parents=True)
            path.write_text("0", encoding="utf-8")
            self.idle_files[path] = rate
        path = self.device / "hwmon/hwmon5/temp2_input"
        path.parent.mkdir(parents=True)
        path.write_text("42000", encoding="utf-8")

    def command(self, args, **options):
        command = tuple(args)
        self.commands.append(command)
        self.assertTrue(options.get("check"))
        self.assertTrue(options.get("text") or options.get("encoding") or options.get("universal_newlines"))
        self.assertEqual(options.get("timeout"), 15)
        self.assertTrue(options.get("capture_output") or (
            options.get("stdout") == options.get("stderr") == subprocess.PIPE
        ))
        if command == DISCOVERY:
            return subprocess.CompletedProcess(args, 0, stdout=self.table)

        self.clock += 1.0
        for path, rate in self.idle_files.items():
            path.write_text(str(int(self.clock * rate)), encoding="utf-8")
        if command not in self.responses:
            raise subprocess.CalledProcessError(1, args, stderr="fixture command rejected")
        return subprocess.CompletedProcess(args, 0, stdout=self.responses[command])

    def assert_metrics(self, result, index=0):
        self.assertEqual(result["device_id"], str(index))
        self.assertEqual(result["utilization_percent"], 42.0)
        self.assertEqual(result["memory_used_mib"], 4096.0)
        self.assertEqual(result["temperature_c"], 35.0)

    def test_discovery_formats_order_and_default(self):
        plain = V2_TABLE.replace("0           Device Name", "17          Device Name")
        plain = plain.replace("1           Device Name", "2           Device Name")
        cases = (
            ("plain", plain, [17, 2]),
            ("bordered", BORDERED_TABLE, [0, 1]),
            ("duplicate labels", "Device ID: 0\nDevice Index: 1\n" + V2_TABLE, [0, 1]),
            ("continuation rows", "Device ID Device Information\n"
             "| Device ID | Device Information |\n"
             "| | PCI BDF Address: 0000:03:00.0 |\n"
             " DRM Device: /dev/dri/card9\n", [0]),
            ("json", json.dumps({"device_list": [{"device_id": 2}, {"device_id": 17}]}), [2, 17]),
        )
        for label, table, expected in cases:
            with self.subTest(format=label):
                self.table = table
                self.assertEqual(exporter.discover_indices(), expected)

    def test_named_json_groups_stop_on_success_and_keep_default_metadata(self):
        metadata = {"device_name": "fixture GPU zero", "memory_total_mib": 16384.0}
        result = exporter.collect(metadata)
        self.assert_metrics(result)
        for key, expected in metadata.items():
            self.assertEqual(result[key], expected)
        self.assertEqual(self.commands, [DISCOVERY, json_command(0)])

    def test_all_json_metrics_retry_failed_or_malformed_named_groups(self):
        for named_output in ({}, {json_command(0): "not metrics"}):
            with self.subTest(named_command_succeeds=bool(named_output)):
                self.commands.clear()
                self.responses = {**named_output, json_command(0, "all"): json_dump()}
                self.assert_metrics(exporter.sample_dump())
                self.assertEqual(self.commands, [DISCOVERY, json_command(0), json_command(0, "all")])

    def test_legacy_retry_uses_numeric_metrics_and_short_count(self):
        malformed = {json_command(0): "not metrics", json_command(0, "all"): "not metrics"}
        for json_outputs in ({}, malformed):
            with self.subTest(json_command_succeeds=bool(json_outputs)):
                self.commands.clear()
                self.responses = {**json_outputs, legacy_command(0): csv_dump()}
                self.assert_metrics(exporter.sample_dump())
                self.assertEqual(self.commands, [
                    DISCOVERY, json_command(0), json_command(0, "all"), legacy_command(0),
                ])

    def test_unavailable_or_wrong_device_zero_leaves_device_one_eligible(self):
        cases = (
            ("JSON", V2_TABLE, {json_command(1): json_dump(1)}),
            ("CSV", BORDERED_TABLE, {legacy_command(1): csv_dump(1)}),
            ("wrong identity", V2_TABLE, {
                json_command(0): json_dump(1, {**JSON_METRICS, "utilization.gpu": "99.00"}),
                json_command(1): json_dump(1),
            }),
        )
        for reason, table, outputs in cases:
            with self.subTest(reason=reason):
                self.table = table
                self.responses = outputs
                self.assert_metrics(exporter.sample_dump(), index=1)

    def test_rejects_json_and_csv_without_matching_device_identity(self):
        self.table = "0 Device Name: fixture GPU zero\n"
        invalid_ids = (None, False, True, 0.0, 1.0, [], {}, "", "0.0")
        json_outputs = [json.dumps({"metrics": JSON_METRICS})]
        json_outputs.extend(json_dump(device) for device in invalid_ids)
        cases = [(json_command(0), output) for output in json_outputs]
        cases.extend((legacy_command(0), csv_dump(device)) for device in ("", 1))
        for command, output in cases:
            with self.subTest(command=command, output=output):
                self.responses = {command: output}
                with self.assertRaisesRegex(RuntimeError, "returned device .*expected 0"):
                    exporter.sample_dump()

    def test_missing_nondefault_metrics_try_same_device_alternatives_first(self):
        self.table = "1 Device Name: fixture GPU one\n2 Device Name: fixture GPU two\n"
        missing = json_dump(1, {key: "N/A" for key in JSON_METRICS})
        cases = (
            (json_command(1, "all"), json_dump(1)),
            (legacy_command(1), missing),
        )
        for expected, all_metrics in cases:
            with self.subTest(fallback=expected):
                self.responses = {
                    json_command(1): missing,
                    json_command(1, "all"): all_metrics,
                    legacy_command(1): csv_dump(1),
                    json_command(2): json_dump(2),
                }
                self.assert_metrics(exporter.sample_dump(), index=1)
                self.assertEqual(self.commands[-1], expected)

    def test_unusable_nondefault_metrics_leave_later_device_eligible(self):
        self.table = "1 Device Name: fixture GPU one\n2 Device Name: fixture GPU two\n"
        for values in ({key: "N/A" for key in JSON_METRICS}, {}, {"future.metric": "42.00"}):
            with self.subTest(json_metrics=values):
                self.responses = {json_command(1): json_dump(1, values), json_command(2): json_dump(2)}
                self.assert_metrics(exporter.sample_dump(), index=2)

        self.responses = {legacy_command(1): missing_csv_dump(1), legacy_command(2): csv_dump(2)}
        self.assert_metrics(exporter.sample_dump(), index=2)

    def test_exhausted_missing_nondefault_metrics_report_failure(self):
        self.table = "1 Device Name: fixture GPU one\n"
        self.responses = {json_command(1): json_dump(1, {key: "N/A" for key in JSON_METRICS})}
        with self.assertRaisesRegex(RuntimeError, "no usable metrics for device 1"):
            exporter.sample_dump()

    def test_nondefault_device_keeps_own_metrics_without_default_metadata(self):
        metadata = {"device_name": "fixture GPU zero", "pci_bdf": "0000:03:00.0",
                    "drm_device": "/dev/dri/card0", "device_indices": [0],
                    "memory_total_mib": 16384.0, "temperature_c": 90.0}
        own_metrics = {**JSON_METRICS, "temperature.gpu": "55.00", "memory.used": "8192.00"}
        self.responses = {json_command(1): json_dump(1, own_metrics)}
        result = exporter.collect(metadata)
        self.assertEqual(result["device_id"], "1")
        self.assertEqual(result["temperature_c"], 55.0)
        self.assertEqual(result["memory_used_mib"], 8192.0)
        self.assertTrue(result["ok"])
        for key in ("device_name", "pci_bdf", "drm_device", "memory_total_mib"):
            self.assertIsNone(result[key])
        self.assertEqual(result["device_indices"], [1])

    def test_nondefault_partial_metrics_including_zero_stay_on_own_device(self):
        self.add_sysfs_gpu()
        for power in ("0.00", "42.00"):
            cases = (
                (json_command(1), json_dump(1, {"power.draw": power})),
                (legacy_command(1), missing_csv_dump(1, power=power)),
            )
            for command, output in cases:
                with self.subTest(command=command, power=power):
                    self.responses = {command: output}
                    result = exporter.collect({"memory_total_mib": 16384.0})
                    self.assertTrue(result["ok"])
                    self.assertEqual(result["device_id"], "1")
                    self.assertEqual(result["power_watts"], float(power))
                    self.assertIsNone(result["utilization_percent"])
                    self.assertIsNone(result["temperature_c"])
                    self.assertIsNone(result["memory_total_mib"])

    def test_default_missing_metrics_use_sysfs_sampled_across_dump(self):
        self.add_sysfs_gpu()
        cases = (
            (json_command(0), json_dump(0, {key: "N/A" for key in JSON_METRICS})),
            (legacy_command(0), missing_csv_dump(0)),
        )
        for command, output in cases:
            with self.subTest(command=command):
                self.responses = {command: output}
                result = exporter.collect({})
                self.assertTrue(result["ok"])
                self.assertEqual(result["device_id"], "0")
                # The busier GT remains idle for 750 ms of the one-second dump.
                self.assertEqual(result["utilization_percent"], 25.0)
                self.assertEqual(result["temperature_c"], 42.0)

    def test_default_missing_sysfs_leaves_missing_metrics_empty(self):
        self.responses = {json_command(0): json_dump(0, {key: "N/A" for key in JSON_METRICS})}
        result = exporter.collect({})
        self.assertTrue(result["ok"])
        self.assertIsNone(result["utilization_percent"])
        self.assertIsNone(result["temperature_c"])

    def test_default_reported_zeros_win_over_available_sysfs(self):
        self.add_sysfs_gpu()
        cases = (
            (json_command(0), json_dump(metrics={key: "0.00" for key in JSON_METRICS})),
            (legacy_command(0), csv_dump(values=[0] * 11)),
        )
        for command, output in cases:
            with self.subTest(command=command):
                self.responses = {command: output}
                result = exporter.collect({})
                self.assertTrue(result["ok"])
                for field in ZERO_FIELDS:
                    self.assertEqual(result[field], 0.0, field)

    def test_failed_collection_keeps_per_device_diagnostics(self):
        self.add_sysfs_gpu()
        self.responses = {}
        with self.assertRaisesRegex(RuntimeError, "fixture command rejected") as caught:
            exporter.collect({})
        self.assertIn("i=0", str(caught.exception))
        self.assertIn("i=1", str(caught.exception))
        self.assertIn(LEGACY_METRICS, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
