<!-- showcase:banner:start -->
<p align="center">
  <img src="docs/images/banner.png" alt="cockpit-intel-gpu-overview by CompleteTech LLC" width="100%">
</p>
<!-- showcase:banner:end -->

<!-- showcase:nav:start -->
**CompleteTech LLC** · [All repositories](https://github.com/CompleteTech-LLC) · [Contributing](https://github.com/CompleteTech-LLC/.github/blob/main/CONTRIBUTING.md) · [Security](https://github.com/CompleteTech-LLC/.github/blob/main/SECURITY.md)
<!-- showcase:nav:end -->

<div align="center">

# Cockpit Intel GPU Overview

<!-- showcase:badges:start -->
![Language Python](https://img.shields.io/badge/language-Python-1E3A8A)
![Type Workspace](https://img.shields.io/badge/type-Workspace-005ADD)
![License MIT](https://img.shields.io/badge/license-MIT-64748B)
<!-- showcase:badges:end -->

<!-- showcase:tagline:start -->
<!-- showcase:tagline:generated sha256=e01dcce967bbf7a721147ee9109aa4a53fa8fb77245fab3090f5ec40a9681800 -->
**Monitor Intel Arc Pro B60 GPU telemetry in Cockpit with data from xpu-smi.**
<!-- showcase:tagline:end -->

</div>

---

## About

<p align="center"><img src="assets/banner.jpg" alt="An isometric graphics card on a server rack sending glowing telemetry traces up into floating gauge, temperature and line-chart dashboards." width="100%"></p>


Cockpit extension that shows Intel Arc Pro B60 GPU telemetry collected from `xpu-smi`, for Linux hosts that already run Cockpit. It was written for one host (an Arc Pro B60 on an apt-based Linux system); other hardware and distributions are not covered here.

The project has three parts:

- A root-owned systemd exporter that polls `xpu-smi` and writes read-only JSON to `/run/cockpit-intel-gpu/metrics.json` plus minute history to `/run/cockpit-intel-gpu/history.json`.
- A Cockpit package that renders the telemetry as a GPU page, inserts separate GPU and GPU memory rows into the Overview page Usage card, adds a standalone Overview GPU card, and adds a GPU card to the Metrics page.
- The upstream Cockpit Sensors package backed by `lm-sensors` for host temperature, fan, voltage, and power-style values exposed through the kernel hwmon stack.

The exporter runs as root because Intel GPU utilization and temperature metrics require MEI device access on this host.

## Install

Use an apt-based Linux host with systemd, Python 3, and Cockpit's Overview and Metrics pages installed. Confirm that `xpu-smi` detects the Intel Arc Pro B60 before running the installer. The installer updates Cockpit's shared pages, so review [the installer](scripts/install.sh) before running it on a managed host.

From the repository root on the target host:

```bash
sudo ./scripts/install.sh
```

Then refresh the Cockpit tab and open the GPU page. The Overview and Metrics pages should also show GPU data.

### Verify telemetry

```bash
systemctl status cockpit-intel-gpu-exporter.service
sudo journalctl -u cockpit-intel-gpu-exporter.service -b -n 50 --no-pager
```

The service writes its latest reading to `/run/cockpit-intel-gpu/metrics.json` and minute history to `/run/cockpit-intel-gpu/history.json`. If the page loads without readings, check the exporter status and confirm `xpu-smi` can see the device on the host.

The installer needs root, installs `lm-sensors` through `apt-get` (it exits on hosts without `apt-get` unless `sensors` is already present), downloads the Cockpit Sensors package from its GitHub releases unless `/usr/share/cockpit/sensors` already exists, and edits Cockpit's Overview and Metrics `index.html` files, saving `.cockpit-intel-gpu.bak` backups beside them.

This host currently uses `xpu-smi` from the Intel graphics package feed. Intel's full `xpumanager` package conflicts with `xpu-smi`, so do not install both on the same system. Keep `xpu-smi` for the Cockpit page unless you explicitly want to switch to the full XPU Manager daemon for REST/Prometheus workflows.

## Notes

### Files Installed

- `/usr/local/libexec/cockpit-intel-gpu-exporter`
- `/etc/systemd/system/cockpit-intel-gpu-exporter.service`
- `/usr/local/share/cockpit/intel-gpu/`
- `/usr/share/cockpit/sensors/`
- `/usr/share/cockpit/systemd/overview-intel-gpu.js`
- `/usr/share/cockpit/systemd/overview-intel-gpu.css`
- `/usr/share/cockpit/metrics/metrics-intel-gpu.js`
- `/usr/share/cockpit/metrics/metrics-intel-gpu.css`
- Small script/style references in `/usr/share/cockpit/systemd/index.html` and `/usr/share/cockpit/metrics/index.html`

### Uninstall

Run [the uninstall script](scripts/uninstall.sh) from the repository root to remove the exporter and restore the saved Cockpit page files.

```bash
sudo ./scripts/uninstall.sh
```

## License

MIT. See [LICENSE](LICENSE).

<!-- showcase:credit:start -->
<!-- generated-by: github-showcase-skill v=1.0.0 std=ct-std-v1 -->
<p align="center"><sub>README styled with <a href="https://github.com/CompleteTech-Skills/github-showcase-skill">github-showcase-skill</a> by CompleteTech LLC · <a href="https://github.com/CompleteTech-Skills/github-showcase-skill#quick-start">Get the skill</a></sub></p>
<!-- showcase:credit:end -->

<!-- showcase:footer:start -->
<p align="center">
  <a href="https://www.complete.tech">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo-dark.png">
      <img src="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo.png" alt="CompleteTech LLC" width="200">
    </picture>
  </a>
  <br>
  Built by <a href="https://www.complete.tech">CompleteTech LLC</a> · Innovation at Every Integration
</p>
<!-- showcase:footer:end -->
