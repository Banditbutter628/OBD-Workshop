# OBD Workbench — Architecture, Patcher & Build Guide

Repository: `https://github.com/Banditbutter628/OBD-Workshop`

---

## 1. How OBD Workbench Is Built

`obd_workbench.py` is structured as a single self-contained PySide6 desktop application with clear separation between serial/OBD communication, data modeling/math, and Qt/PyQtGraph UI components:

* **Stack:**
  * **Python 3** runtime
  * **PySide6 (Qt)** for main window, menus, dialogs, tabs, splitters, tables, lists, and floating dock windows
  * **PyQtGraph** for high-frequency multi-pane time-series plots, dual Y-axes (`ViewBox` overlay), crosshairs (`InfiniteLine` + `SignalProxy`), event markers, and 2D heatmaps
  * **PySerial (`serial` + `serial.tools.list_ports`)** for COM/TTY port enumeration, probing, and serial I/O
* **Background Serial & Probe Threads (`QThread`):**
  * `AdapterProbeThread` scans ports at `115200` and `38400` baud looking for ELM327/STN/vLinker/OBD responses (`ATI` / `ATZ`) without freezing the GUI.
  * `OBDWorker` handles adapter initialization, brand protocol/header setup (`ATSP*`, `ATSH*`, `ATCRA*`), live sensor polling (including optional multi-PID Mode `01` batching with automatic fallback to single-PID polling), `21xx` discovery sweeps, DTC reads/clears, emissions readiness, freeze frame, Mode 06 monitor reads, and simulated demo data.
* **UI & Data Layer (`QMainWindow` + Widgets):**
  * `GraphPane` and `LockablePlotWidget` manage curves, `L`/`R` axis routing, channel chips, threshold alert styling, cursor/window stats, custom titles, reordering, and floating window docking.
  * `HeatmapTab`, `DTCTab`, and `Mode06Tab` provide dedicated diagnostic views.
  * Local JSON/CSV files alongside the script/executable store `settings.json`, `layouts.json`, `brands.json`, `custom_math.json`, `pid_packs/`, and `dtc_libraries/`.

---

## 2. How the Clipboard JSON Patch System Works

OBD Workbench includes a built-in clipboard patcher (**`⟳ Update from Clipboard`**, located under **`⚙` → `Developer`** once **Enable Developer Tools** is turned on in **`⚙ Settings`**).

### Patch JSON Format
A clipboard patch is a JSON object with:
* `"obd_patch": 1`
* `"version"`: target version string (for example `"2.18"`)
* `"summary"`: short human-readable description shown in the confirmation prompt
* `"ops"`: ordered list of edit operations applied to `obd_workbench.py`:
  * `{"action": "replace", "find": "<exact existing text>", "replace": "<new text>"}`
  * `{"action": "replace_between", "start": "<start marker>", "end": "<end marker>", "replace": "<replacement block>"}`
  * `{"action": "insert_after", "anchor": "<exact anchor text>", "text": "<text to insert after anchor>"}`
  * `{"action": "insert_before", "anchor": "<exact anchor text>", "text": "<text to insert before anchor>"}`

### How Applying a Patch Runs Safely
1. Copies text from the system clipboard and verifies `"obd_patch" == 1` and a non-empty `"ops"` list.
2. Shows a confirmation prompt with the target version, summary, and operation count.
3. Creates a backup copy (`obd_workbench.py.bak`) before writing changes.
4. Applies each operation in order (verifying exact matches for `find` / `anchor` / `start`–`end` markers).
5. Runs a Python syntax check (`py_compile` / `ast.parse`) on the patched script—if a syntax error occurs, it automatically restores `obd_workbench.py.bak` instead of leaving a broken file.
6. Launches a fresh instance of the updated script and exits the old process.

*(Tip: Keep `obd_workbench.py.bak` out of Git via `.gitignore`, and delete local `.bak` files before packaging a clean release.)*

---

## 3. Running from Source & Building an `.exe`

### Install Dependencies & Run Source
```bash
pip install -r requirements.txt
python obd_workbench.py
