# OBD Workbench — Usage Guide

> **Safety & Vibe-Coded Notice:** OBD Workbench is AI-assisted (vibe-coded) diagnostic software provided **as-is with no warranty**. Use it for read-only telemetry logging, 2D heatmaps, and standard diagnostics (plus confirmation-gated code resets). It cannot flash or tune ECUs. **Never operate this software while driving.**

Repository: `https://github.com/Banditbutter628/OBD-Workshop`

---

## 1. Connecting to an Adapter or Running Demo Mode

### Top Bar Controls
* **Brand + `+` Button:** Select a built-in brand/vehicle preset or click **`+`** (also under **`File` → `Manage Brand Presets...`**) to create a custom preset with its own CAN protocol (`ATSP0` / `ATSP6`–`ATSP9`), primary/secondary module headers (`TX` / `RX`), and dedicated `pid_packs/<slug>/` folder.
* **Port + `↻` + `Auto-Find`:**
  * On Windows Bluetooth, choose the **Outgoing** COM port rather than the Incoming port.
  * On Linux (including Arch Linux, Ubuntu, Debian, and Mint), USB adapters typically appear under `/dev/ttyUSB*` or `/dev/ttyACM*`, and bound Bluetooth serial devices appear under `/dev/rfcomm*`.
  * Click **`Auto-Find`** to probe available serial ports at `115200` and `38400` baud for an adapter identification response (`ATI` / `ATZ`) and automatically select the matching port and baud rate.
* **`Connect OBD`:** Opens the serial connection, initializes the adapter for the active brand preset, runs initial capability detection, and starts live polling.
* **`● Record CSV`:** Prompts for a `.csv` save path and streams timestamped samples plus any event markers to disk, flushing periodically during long sessions so data is preserved if a session ends unexpectedly.

### Menus & Status Indicators
* **`File`:** Open a previously recorded CSV log, export a cleaned CSV, import an OBDb JSON pack, load a custom PIDs CSV, manage brand presets, or open the app data folder (**`Open Data Folder...`**).
* **`Tools`:** Run **`Auto-Find OBD Adapter`**, **`Scan Loaded PIDs`**, **`Discover 21xx (Auto-Sweep)`**, open **`Adapter Debug Log...`**, configure **`Configure Threshold Alerts...`**, open **`Add Custom PID / Math Channel...`**, adjust **`Baud Rate`**, or toggle **`Multi-PID CAN Fast Polling`**.
* **`View`:** Toggle the PID sidebar (`Ctrl+B`), pinned readout bar, scale lock, graphing pause/resume, data clear, event marker clear, graph/tab pop-out buttons, and display modes (`Normal`, `Borderless Windowed` via `Shift+F11`, `Fullscreen` via `F11`, `Esc` to exit).
* **`⚙` Menu:** Open **`Settings`**, open **`README & Setup Guide...`**, and (when enabled in Settings) open **`Developer`** (**`Demo Simulation`** and **`⟳ Update from Clipboard`**).
* **Live Sample Rate (`Hz`) & Status Label:** Shows rolling sample throughput in Hz while actively polling and displays current connection, pause, marker, or scan status.

---

## 2. Live Graphs Tab: Sidebar, Filters, Math Channels & Panes

The PID sidebar lives exclusively inside the **Live Graphs** tab so **2D Map / Heatmap**, **DTC Reader**, and **Misfires / Monitors** use the full width of the window.

### Searching, Filtering & Duplicate Grouping
* **Search Box:** Filters channels by name, unit, module header, or command.
* **`Filters ▾` Panel:** Collapses or expands filter controls:
  * **`✓ Working Only`:** Shows channels confirmed responsive on the connected vehicle (or math channels whose underlying dependencies are available).
  * **`Group Duplicates`:** Collapses matching variants (such as pressure channels in `psi` vs. `kPa` or multiple transmission/oil temperature entries) into a single row with a variant dropdown. Confirmed working variants sort first, and dragging or double-clicking the row adds whichever variant is currently selected in the dropdown.
  * **`Source` Filter:** Filter by `All`, `Standard OBD-II`, `Enhanced / Brand`, `Math Functions`, or `CSV Log`.
  * **`Module` Filter:** Filter dynamically by loaded module headers (`7DF`, `7E0`, `7E1`, `MATH`, custom headers, or `CSV`).
  * **`Reset`:** Clears search text and resets filters back to defaults.

### Custom Math Functions & Custom Hardware PIDs (`+ Math/PID`)
* **Math Function Tab:** Combine up to three channels (`X`, optional `Y`, optional `Z`) using expressions such as `X - Y`, `X + Y`, `(X + Y) / 2`, or `abs(X - Y)` (with math helpers like `abs`, `min`, `max`, `round`, and `sqrt`). Saved definitions persist in `custom_math.json` and automatically poll only their underlying physical sensors without adding extra CAN requests for the derived value itself.
* **Hardware PID Tab:** Define a custom sensor with Name, TX Header, optional RX Header, Hex Command, Byte Formula (`A`, `B`, `C`, `D`, `signed(x)`), and Unit. Saved to `custom_pids.csv` inside the active brand preset's folder under `pid_packs/`.

### Graph Panes, Axes, Reordering, Naming & Pop-Outs
* **Add / Remove / Reorder / Rename Panes:**
  * Click **`+ Graph`** to add a pane; click **`✕`** on a pane to close it (at least one pane remains).
  * Click **`▲`** or **`▼`** on a docked pane to move it up or down while keeping time-axis linking intact.
  * Click **`✎`** next to a pane's title to give it a custom name (such as *Temperatures*, *Fuel Trims*, or *Boost & Timing*).
* **Dual Y-Axes (`L` / `R`):** Each plotted PID gets a channel chip showing its color, short name, live reading, axis button (`L` or `R`), and remove button (`✕`). Click **`L` / `R`** to move a trace between the left and right Y-axes when plotting signals with different scales or units.
* **Scale Lock & Touchpad Zoom Protection:** When **`🔒 Scale Locked`** is active, accidental mouse wheel scrolling, dragging, and touchpad pinch-to-zoom gestures are blocked so charts do not jump around while you drive or inspect data. Hold **`Shift`** while dragging or scrolling to temporarily pan/zoom, or click **`🔒 Scale Locked`** to toggle full pan/zoom (`🔓 Pan/Zoom Active`).
* **Pause / Resume & Clear Data:**
  * **`⏸ Pause` / `▶ Resume`:** Freezes live plotting and polling updates without dropping the adapter connection.
  * **`↺ Clear Data`:** Clears plotted points, resets live/pinned readouts and heatmaps, clears event markers, and resets time back to `0.0 s` while keeping your panes and selected PIDs.
* **Event Markers (`Space`, `Ctrl+M`, or `⚑ Mark`) & Jump Controls (`◀` / `▶`):** Drops a vertical marker (`M1`, `M2`, ...) across graphs, records it in the `Event_Marker` column of CSV logs (and reloads markers when opening a saved CSV), and lets you jump between markers with **`◀`** and **`▶`**.
* **Rolling Time Window (`Window:`):** Switch between **`All`**, **`30s`**, **`60s`**, and **`5m`** for real-time scrolling while retaining full history in memory.
* **Threshold Alerts:** Right-click any channel chip (or open **`Tools` → `Configure Threshold Alerts...`**) to set Min/Max warning limits. When enabled, out-of-range values flag with `⚠` and highlight the chip.
* **Saved Layouts (`Layouts` Button):** Save or load named arrangements of panes, custom pane titles, PIDs, `L`/`R` axis assignments, and pinned readouts in `layouts.json`, or use **`Add / Reset Starter Layouts`** to load the built-in starter layouts without wiping custom ones.
* **Pop-Out Windows (`↗` / `↙` & `↗ Pop Out Tab`):** Detach an individual graph pane or the active tab into its own floating window (useful across multiple monitors), and close the floating window—or use **`Re-Dock All Popped Windows`**—to snap it back. Disable pop-out buttons anytime in **`View`** or **`⚙ Settings`** to prevent accidental clicks.

---

## 3. 2D Map / Heatmap Tab

* Plots a 2D matrix comparing two X/Y channels (for example, RPM vs. MAP or Throttle/Load) and coloring cells by a chosen Z value (such as Timing Advance, Fuel Trim, or a custom channel).
* Works both live during polling/simulation and offline when you open a recorded `.csv` file.
* Includes axis/color channel selectors, sample counts, and a clear/reset control.

---

## 4. DTC Reader & Misfires / Monitors Tabs

### `DTC Reader`
* **`Read DTCs`:** Queries stored, pending, and permanent diagnostic trouble codes, displaying code, status, scope, subsystem, and description. Double-click a row (or click **`View Details`**) for an expanded detail view, or use **`Lookup`** to inspect a code manually.
* **`Readiness`:** Reads MIL (Check Engine Light) status, fault count, ignition type, and emissions monitor completion (`Ready` vs. `Incomplete`).
* **`Freeze Frame`:** Reads the sensor snapshot captured by the PCM at the time a fault code was triggered.
* **`Clear DTCs`:** Sends a diagnostic clear command after a confirmation prompt (note that clearing codes also resets emissions readiness, freeze frame, and monitor counters).
* **`Import DTC Library`:** Imports JSON or CSV code libraries into `dtc_libraries/` so they load automatically on future startups.

### `Misfires / Monitors`
* **`Read Monitors`:** Scans supported test monitors—including per-cylinder misfire counts and 10-cycle rolling counts alongside sensor/catalyst/O2 test values, min/max bounds, and `PASS` / `WARN` / `FAIL` status.
* **`Misfires Only` & `Warnings / Fails Only`:** Filter the table quickly to focus on cylinder misfires or non-passing tests, and **`Export CSV`** saves the monitor table to disk.
* **`Reset Misfires` & `Clear View`:** Standard OBD-II does not offer a command to clear *only* misfire counters without a full diagnostic reset—**`Reset Misfires`** warns you and triggers a diagnostic reset (which also clears DTCs, freeze frame, and readiness), whereas **`Clear View`** clears only the on-screen table locally.

---

## 5. Importing Community PID & DTC JSON Files

OBD Workbench does not bundle copyrighted or bulky third-party databases so you can download only what you need:
* **Enhanced PIDs (OBDb):** Download vehicle JSONs from [OBDb Cars](https://pelican.clutch.engineering/cars) or [OBDb on GitHub](https://github.com/OBDb), then import via **`File` → `Import OBDb JSON...`** (stored in `pid_packs/<brand>/`).
* **Generic DTCs (OBDex):** Download `generic.min.json` from [OBDex](https://foerbsnavi.github.io/OBDex/) and import via **`DTC Reader` → `Import DTC Library`** (stored in `dtc_libraries/`).
* **Manufacturer DTCs (Automotive-9):** Download make-specific JSON files from [Automotive-9 DTC Codes](https://github.com/Automotive-9/dtc-codes) and import via **`DTC Reader` → `Import DTC Library`**.
