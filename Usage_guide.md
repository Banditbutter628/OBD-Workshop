---

### 2. Rewritten `Usage_guide.md`

```markdown
# OBD Workbench — Usage Guide

> **Safety & Vibe-Coded Notice:** OBD Workbench is AI-assisted (vibe-coded) software provided **as-is with no warranty**. It is built for read-only telemetry, 2D heatmaps, and standard diagnostics (plus confirmation-gated trouble-code resets). It cannot flash or tune ECUs. **Never operate this app while driving.**

Repository: `https://github.com/Banditbutter628/OBD-Workshop`

---

## 1. First-Time Setup & Connecting

1. **Plug in your adapter and turn the key on:** Connect an ELM327 / STN / vLinker / OBDLink adapter to the vehicle's OBD-II port and turn the ignition to **RUN** (or start the engine).
2. **Pick or create your Brand preset:**
   * Choose a built-in preset from the **Brand** dropdown in the top bar.
   * To add a preset for a specific vehicle or make, click **`+`** next to the dropdown (or open **`File` → `Manage Brand Presets...`**), set its CAN protocol (`ATSP0` auto-detect or `ATSP6`–`ATSP9`) and module headers (`7E0`/`7E8`, optional `7E1`/`7E9`), and click **Save & Switch to Preset**. Each preset gets its own folder under `pid_packs/`.
3. **Find your serial port:**
   * Click **`Auto-Find`** in the top bar to scan available ports at `115200` and `38400` baud automatically.
   * If selecting manually on Windows Bluetooth, choose the **Outgoing** COM port. On Linux, choose `/dev/ttyUSB*`, `/dev/ttyACM*`, or `/dev/rfcomm*`.
4. **Connect:** Click **`Connect OBD`**. The status bar updates once initialized, and the live sample rate (**`Hz`**) appears in the top-right corner as channels are polled.
   * *Testing without a car:* Enable **Developer Tools** in **`⚙` → `Settings`**, then launch **`⚙` → `Developer` → `Demo Simulation`**.

---

## 2. Importing Vehicle PID Packs & DTC Libraries

Standard OBD-II Mode `01` channels work immediately. To unlock manufacturer-specific sensors and full fault descriptions:

* **Enhanced Vehicle PIDs (OBDb JSON):**
  1. Download your vehicle's JSON from [pelican.clutch.engineering/cars](https://pelican.clutch.engineering/cars) or [github.com/OBDb](https://github.com/OBDb) (`signalsets/v3/default.json` → **Raw** → `Ctrl+S`).
  2. Select your **Brand** preset in OBD Workbench, then click **`File` → `Import OBDb JSON...`** (or **`Load Custom PIDs CSV...`**). Imported packs save into `pid_packs/<brand>/` and load automatically on future launches.
* **Offline DTC Code Libraries (JSON / CSV):**
  1. Download [generic.min.json](https://foerbsnavi.github.io/OBDex/generic.min.json) from [OBDex](https://foerbsnavi.github.io/OBDex/) and/or your manufacturer's JSON from [github.com/Automotive-9/dtc-codes](https://github.com/Automotive-9/dtc-codes).
  2. Open the **DTC Reader** tab, click **`Import DTC Library`**, and select the file(s). They save into `dtc_libraries/` automatically.

---

## 3. Live Graphing Workflow

### Finding & Adding Channels
* **Search & Filters (`Filters ▾`):** Filter the sidebar by keyword, toggle **`✓ Working Only`** to show confirmed responsive PIDs, or filter by **Source** (`Standard OBD-II`, `Enhanced / Brand`, `Math Functions`, `CSV Log`) and **Module** (`7DF`, `7E0`, `7E1`, `MATH`, etc.).
* **Grouped Variant Dropdowns:** With **`Group Duplicates`** checked, sensors that exist in multiple units or module variants (such as `psi` vs. `kPa` or multiple transmission/oil temperature PIDs) collapse into one row with a dropdown selector. Confirmed working (`✓`) variants sort to the top—pick the variant you want, then drag or double-click the row to add it to a graph.
* **Custom Math & Hardware PIDs (`+ Math/PID`):**
  * **Math Function:** Combine up to three channels (`X`, `Y`, `Z`) with formulas like `X - Y`, `X + Y`, or `(X + Y) / 2` (saved in `custom_math.json`). Math channels compute live from their underlying sensors without adding extra OBD bus traffic.
  * **Hardware PID:** Add a custom TX/RX header, hex command, byte formula (`A`, `B`, `C`, `D`, `signed(x)`), and unit (saved into the active brand's `custom_pids.csv`).

### Arranging, Naming & Controlling Graphs
* **Multiple Panes:** Click **`+ Graph`** to add charts, **`▲` / `▼`** to reorder panes, **`✎`** to rename a graph title, and **`✕`** to close a pane.
* **Dual Y-Axes (`L` / `R`):** Click **`L`** or **`R`** on any plotted channel chip to assign it to the left or right vertical axis when comparing signals with different scales.
* **Scale Lock & Touchpad Zoom Protection:** **`🔒 Scale Locked`** blocks accidental wheel scrolling, dragging, and touchpad pinch-to-zoom gestures. Hold **`Shift`** while dragging or scrolling to pan/zoom temporarily, or click **`🔒 Scale Locked`** to toggle full pan/zoom (`🔓 Pan/Zoom Active`).
* **Rolling Time Window (`Window:`):** Switch between **`All`**, **`30s`**, **`60s`**, and **`5m`** for smooth live scrolling while keeping the full drive in memory.
* **Event Markers (`Space` / `Ctrl+M` / `⚑ Mark`):** Drop numbered markers (`M1`, `M2`, ...) across all charts to flag pulls, shifts, or symptoms, and step between them with **`◀`** and **`▶`**.
* **Threshold Alerts:** Right-click any channel chip (or open **`Tools` → `Configure Threshold Alerts...`**) to set Min/Max limits that highlight the chip with `⚠` if exceeded.
* **Saved Layouts (`Layouts`):** Save and reload multi-pane setups—including custom graph names, `L`/`R` axis choices, and pinned readouts—or use **`Add / Reset Starter Layouts`** to load the 6 built-in presets.
* **Pop-Out Windows (`↗`):** Detach any individual graph pane or tab into its own window for multi-monitor setups; close the floating window to re-dock it.

---

## 4. Recording & Replaying CSV Logs

* **Record Live Drives:** Click **`● Record CSV`** before or during a drive. Samples and `Event_Marker` tags flush continuously to disk so long logs stay safe.
* **Pause vs. Clear:** Use **`⏸ Pause`** to freeze polling temporarily without disconnecting, or **`↺ Clear Data`** to wipe the current session's curves, markers, and heatmap back to `0.0 s`.
* **Replay Offline:** Click **`File` → `Open Recorded CSV...`** to reload any saved log into both **Live Graphs** (including saved event markers) and **2D Map / Heatmap**.

---

## 5. 2D Map / Heatmap

1. Open the **2D Map / Heatmap** tab during a live session or after loading a CSV log.
2. Choose your **X-Axis** (for example `Engine RPM`), **Y-Axis** (for example `Intake Manifold Pressure` or `Throttle Position`), and **Value / Color** channel (for example `Timing Advance` or `Total Fuel Trim`).
3. Cells populate and color-code automatically as samples fall into each bin, making it easy to spot timing retard or fuel-trim trends across load and RPM ranges.

---

## 6. DTC Reader & Misfires / Monitors

### `DTC Reader`
* **`Read DTCs`:** Fetches Stored, Pending, and Permanent fault codes. Double-click any code (or click **`View Details`**) to read its full description, or use **`Lookup`** to search a code manually.
* **`Readiness` & `Freeze Frame`:** Check MIL status, emissions monitor completion (`Ready` / `Incomplete`), and the PCM sensor snapshot saved when a fault occurred.
* **`Clear DTCs`:** Clears trouble codes after confirmation (also resets readiness monitors, freeze frame data, and misfire counters).

### `Misfires / Monitors`
* **`Read Monitors`:** Scans Mode 06 test results, including per-cylinder misfire counts, rolling 10-cycle misfire counts, and sensor/catalyst test limits (`PASS`, `WARN`, `FAIL`).
* **Filtering & Export:** Toggle **`Misfires Only`** or **`Warnings / Fails Only`** to narrow the list, or click **`Export CSV`** to save a report.
* **`Reset Misfires` vs. `Clear View`:** Standard OBD-II clears misfire counters only as part of a full diagnostic reset—**`Reset Misfires`** warns you and triggers that reset, while **`Clear View`** clears only the on-screen table.

---

## 7. Settings & Shortcuts Reference

* **Imperial / Metric Units:** Switch between `°F / mph / psi` and `°C / km/h / kPa` anytime in **`⚙` → `Settings`** (existing session data converts automatically).
* **Data Folder (`File` → `Open Data Folder...`):** Opens the directory containing `settings.json`, `layouts.json`, `brands.json`, `custom_math.json`, `pid_packs/`, and `dtc_libraries/`.
* **Keyboard Shortcuts:**
  * **`Space` / `Ctrl+M`:** Drop event marker
  * **`Shift + Drag / Scroll`:** Temporary pan/zoom while Scale Locked
  * **`Ctrl+B`:** Show/hide PID sidebar
  * **`F11` / `Shift+F11` / `Esc`:** Fullscreen / Borderless Windowed / Normal window
