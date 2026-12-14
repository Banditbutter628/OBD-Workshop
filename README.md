# OBD Workbench

A lightweight, cross-platform (Windows & Linux) OBD-II live graphing, 2D heatmap, and diagnostics desktop app built with Python, PySide6, PyQtGraph, and PySerial.

> **Disclaimer (Vibe-Coded / AI-Assisted Software):** This project was vibe-coded and is provided **as-is with no warranty**—use at your own risk. It is designed for read-only telemetry, 2D heatmaps, and standard OBD-II diagnostics (plus confirmation-gated trouble-code resets). It cannot reflash or tune ECUs. **Never operate this app while driving.**

---

## Documentation
* **[Usage Guide (`Usage_guide.md`)](Usage_guide.md)** — Complete walkthrough from connecting an adapter to live graphing, custom math channels, 2D heatmaps, DTCs, and misfire monitors.
* **[Architecture & Patching (`Architecture_and_Patching.md`)](Architecture_and_Patching.md)** — How the code is structured, how the clipboard JSON patcher works, and how to build a standalone `.exe`.

---

## Features
* **Live Multi-Pane Graphing:** Drag-and-drop PIDs, dual Y-axes (`L`/`R`), inline graph naming (`✎`), pane reordering (`▲`/`▼`), rolling time windows (`All` / `30s` / `60s` / `5m`), touchpad scale lock (`Shift` to pan/zoom), Spacebar event markers (`◀` / `▶` jump controls), live sample rate (`Hz`), and saved dashboard layouts.
* **Duplicate PID Grouping & Custom Math:** Automatically collapses duplicate PID units/variants into inline dropdowns, with a custom Math Function and Hardware PID builder (`+ Math/PID`).
* **2D Map / Heatmap:** Live and CSV-replay X/Y tables (such as RPM × MAP) colored by a third channel (such as Timing Advance or Fuel Trims).
* **DTC Reader & Misfires / Monitors:** Reads Confirmed/Pending/Permanent codes, Emissions Readiness, Freeze Frame snapshots, and Mode 06 per-cylinder misfire counts.
* **Multi-Brand Presets & Cross-Platform:** Built-in and custom brand presets (`+`), `Auto-Find` adapter probe (`115200` / `38400` baud), Imperial/Metric units, Light/Dark themes, and optional pop-out windows.

---

## Windows Quick Start

### Option 1: Standalone `.exe`
1. Download `OBD_Workbench.exe` from the **[Releases](https://github.com/Banditbutter628/OBD-Workshop/releases)** page.
2. Because the `.exe` is unsigned, Windows SmartScreen may show a warning—click **More info → Run anyway** (or run from Python source below).

### Option 2: Run from Python Source
```bash
git clone [https://github.com/Banditbutter628/OBD-Workshop.git](https://github.com/Banditbutter628/OBD-Workshop.git)
cd OBD-Workshop
pip install -r requirements.txt
python obd_workbench.py
```

---

## Linux Setup Guide (Arch, Ubuntu, Debian, Mint & More)

OBD Workbench runs natively on Linux with no separate build required.

### 1. Clone the Repository
```bash
git clone [https://github.com/Banditbutter628/OBD-Workshop.git](https://github.com/Banditbutter628/OBD-Workshop.git)
cd OBD-Workshop
```

### 2. Install Python Dependencies
* **Arch Linux / Manjaro / EndeavourOS:**
  ```bash
  sudo pacman -S pyside6 python-pyqtgraph python-pyserial
  ```
* **Ubuntu / Debian / Linux Mint:**
  ```bash
  sudo apt update
  sudo apt install python3-pip python3-venv
  python3 -m venv venv
  source venv/bin/activate
  pip install -r requirements.txt
  ```

### 3. Grant Serial Port Permissions (Required)
Linux restricts access to `/dev/ttyUSB*`, `/dev/ttyACM*`, and `/dev/rfcomm*` devices by default. Add your user to the serial group used by your distribution, then **log out and back in** (or reboot) for the group change to take effect:
* **Arch Linux / Manjaro / EndeavourOS:**
  ```bash
  sudo usermod -aG uucp $USER
  ```
* **Ubuntu / Debian / Linux Mint / Fedora:**
  ```bash
  sudo usermod -aG dialout $USER
  ```

### 4. Connect Your OBD Adapter
* **USB Adapters (Easiest on Linux):**
  1. Plug the adapter into a USB port—it typically appears automatically as `/dev/ttyUSB0` or `/dev/ttyACM0`.
  2. Click **`Auto-Find`** in the top bar of OBD Workbench to detect the port and baud rate automatically.
* **Bluetooth Adapters:**
  1. Pair and trust the adapter in your desktop Bluetooth manager or via `bluetoothctl` (`scan on` → `pair <MAC>` → `trust <MAC>`).
  2. Bind the paired adapter to `/dev/rfcomm0` (replace `00:1D:A5:00:12:34` with your adapter's MAC address):
     ```bash
     sudo rfcomm bind 0 00:1D:A5:00:12:34 1
     ```
  3. Select `/dev/rfcomm0` (or click **`Auto-Find`**) in OBD Workbench and click **`Connect OBD`**.
  4. *(Optional)* Release the binding when finished: `sudo rfcomm release 0`.

### 5. Launch OBD Workbench
```bash
python3 obd_workbench.py
```
*(If you created a `venv` on Ubuntu/Debian/Mint, run `source venv/bin/activate` first.)*

---

## Compatible OBD Adapters

OBD Workbench communicates over standard ELM327 / STN AT serial commands. Using an **STN-based adapter** provides much higher polling rates (`Hz`), reliable multi-PID CAN batching, Mode 06 misfire reads, and enhanced brand PID pack support.

| Adapter | Connection | Notes |
|---|---|---|
| **Vgate vLinker MC / MC+** | Bluetooth | Fast STN chipset; works reliably with standard OBD-II, Mode 06, and enhanced brand PID packs. |
| **Vgate vLinker FS** | USB | Wired USB STN adapter; avoids Bluetooth COM/RFCOMM pairing entirely and maintains high polling rates. |
| **OBDLink EX** | USB | High-speed wired USB STN adapter designed for third-party diagnostic software. |
| **OBDLink MX+** | Bluetooth | Fast wireless STN adapter with broad vehicle protocol support. |

### What to Avoid
* **Cheap generic ELM327 v2.1 clones (often translucent blue or mini black adapters):** Many use incomplete firmware clones that drop packets under multi-PID polling and fail Mode 06 or enhanced `21xx` / `22xxxx` commands.
* **Windows Bluetooth "Incoming" COM ports:** Windows creates two COM ports when pairing a Bluetooth OBD adapter—always choose the **Outgoing** port (or click **`Auto-Find`**).

---

## Downloading PID Packs & DTC Libraries
Third-party data files are not bundled in this repository so you can pull only what you need directly from upstream sources:
* **Enhanced Vehicle PIDs (OBDb):** Browse [pelican.clutch.engineering/cars](https://pelican.clutch.engineering/cars) or [github.com/OBDb](https://github.com/OBDb) → import via **File → Import OBDb JSON...**
* **Generic DTCs (9,500+ codes, CC0):** Download [generic.min.json](https://foerbsnavi.github.io/OBDex/generic.min.json) from [OBDex](https://foerbsnavi.github.io/OBDex/) → import via **DTC Reader → Import DTC Library**.
* **Brand-Specific DTCs:** Download your make's JSON from [github.com/Automotive-9/dtc-codes](https://github.com/Automotive-9/dtc-codes) → import via **DTC Reader → Import DTC Library**.

---

## License & Credit
Licensed under the **GNU General Public License v3.0 (`GPL-3.0`)** — see [`LICENSE`](LICENSE) for full terms. Anyone is free to use, modify, or build on this software as a base; please credit this repository (`https://github.com/Banditbutter628/OBD-Workshop`).
