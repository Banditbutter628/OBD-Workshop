# OBD-Workshop
# OBD Workbench

A lightweight, cross-platform (Windows & Linux) OBD-II live graphing, 2D heatmap, and diagnostics desktop app built with Python, PySide6, PyQtGraph, and PySerial.

> **Disclaimer (Vibe-Coded / AI-Assisted Software):** This project was vibe-coded and is provided **as-is with no warranty**—use at your own risk. It is designed for read-only telemetry, 2D heatmaps, and standard OBD-II diagnostics (plus confirmation-gated trouble-code resets). It cannot reflash or tune ECUs. **Never operate this app while driving.**

## Features
- **Live Multi-Pane Graphing:** Drag-and-drop PIDs, dual Y-axes (`L`/`R`), inline graph naming (`✎`), pane reordering (`▲`/`▼`), rolling time windows (`All`/`30s`/`60s`/`5m`), touchpad scale lock (`Shift` to pan/zoom), Spacebar event markers, and saved dashboard layouts.
- **Duplicate PID Grouping & Custom Math:** Automatically collapses duplicate PID units/variants into inline dropdowns, with a custom Math Function and Hardware PID builder.
- **2D Map / Heatmap:** Live and CSV-replay RPM × MAP (or custom axis) tables for Timing Advance, Fuel Trims, and more.
- **DTC Reader & Misfires / Monitors:** Reads Confirmed/Pending/Permanent codes, Emissions Readiness, Freeze Frame snapshots, and Mode 06 per-cylinder misfire counts.
- **Multi-Brand Presets & Cross-Platform:** Built-in and custom brand presets, Auto-Find adapter probe (`115200` / `38400`), Imperial/Metric units, Light/Dark themes, and optional pop-out windows.

## Quick Start

### Windows (Standalone `.exe`)
1. Download `OBD_Workbench.exe` from the **Releases** page.
2. Because the `.exe` is unsigned, Windows SmartScreen may show a warning—click **More info → Run anyway** (or run from Python source below).

### Run from Source (Windows / Linux / Arch)
**Windows / Debian / Ubuntu / Mint:**
```bash
pip install -r requirements.txt
python obd_workbench.py
