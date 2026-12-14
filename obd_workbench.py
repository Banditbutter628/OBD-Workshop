import ast
import bisect
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime

import pyqtgraph as pg
import serial
import serial.tools.list_ports
from PySide6.QtCore import QEvent, QMimeData, QPoint, QRect, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QDrag, QFont, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_VERSION = "2.19"
IS_FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable) if IS_FROZEN else os.path.dirname(os.path.abspath(__file__))
PID_PACKS_DIR = os.path.join(APP_DIR, "pid_packs")
DTC_LIBS_DIR = os.path.join(APP_DIR, "dtc_libraries")
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
LAYOUTS_PATH = os.path.join(APP_DIR, "layouts.json")
CUSTOM_MATH_PATH = os.path.join(APP_DIR, "custom_math.json")
CUSTOM_BRANDS_PATH = os.path.join(APP_DIR, "brands.json")

# Before publishing, replace this placeholder with your public project page URL
# (host any Amazon Associates / retailer affiliate links + disclosures on that web page).
PROJECT_POST_URL = "https://github.com/Banditbutter628/OBD-Workshop"

CATEGORIES = ["All", "Engine", "Temps", "Fuel/Air", "Ignition", "Trans", "Electrical", "Other"]
COLORS = ["#0ea5e9", "#f97316", "#16a34a", "#c026d3", "#eab308", "#e11d48", "#14b8a6", "#7c3aed"]

BRAND_PRESETS = {
    "Dodge / Chrysler": {
        "slug": "dodge_chrysler",
        "protocol": "ATSP6",
        "fallback": "ATSP0",
        "modules": [("7E0", "7E8", "PCM"), ("7E1", "7E9", "TCM")],
        "discover_service": "21",
        "include_root_packs": True,  # Preserves previously imported Charger files in pid_packs/
        "note": "CAN 11-bit 500k (ATSP6), 7E0 PCM + 7E1 TCM, Service 21 discovery.",
    },
    "BMW": {
        "slug": "bmw",
        "protocol": "ATSP6",
        "fallback": "ATSP0",
        "modules": [("7E0", "7E8", "DME"), ("7E1", "7E9", "EGS")],
        "discover_service": "21",
        "include_root_packs": False,
        "note": "CAN 11-bit 500k (ATSP6) with 7E0 DME + 7E1 EGS. Import OBDb BMW JSON for enhanced PIDs.",
    },
    "Mercedes-Benz": {
        "slug": "mercedes",
        "protocol": "ATSP6",
        "fallback": "ATSP0",
        "modules": [("7E0", "7E8", "ECU"), ("7E1", "7E9", "TCU")],
        "discover_service": "21",
        "include_root_packs": False,
        "note": "CAN 11-bit 500k (ATSP6) with 7E0 ECU + 7E1 TCU. Import OBDb Mercedes JSON for enhanced PIDs.",
    },
    "Ford": {
        "slug": "ford",
        "protocol": "ATSP6",
        "fallback": "ATSP0",
        "modules": [("7E0", "7E8", "PCM"), ("7E1", "7E9", "TCM")],
        "discover_service": "21",
        "include_root_packs": False,
        "note": "HS-CAN 11-bit 500k (ATSP6) with 7E0 PCM + 7E1 TCM. Import OBDb Ford JSON for Mode 22 PIDs.",
    },
    "GM": {
        "slug": "gm",
        "protocol": "ATSP6",
        "fallback": "ATSP0",
        "modules": [("7E0", "7E8", "ECM"), ("7E2", "7EA", "TCM")],
        "discover_service": "21",
        "include_root_packs": False,
        "note": "CAN 11-bit 500k (ATSP6) with 7E0 ECM + 7E2 TCM. Import OBDb GM JSON for Mode 22 PIDs.",
    },
    "Universal OBD-II": {
        "slug": "universal",
        "protocol": "ATSP0",
        "fallback": "ATSP6",
        "modules": [("7E0", "7E8", "ECM"), ("7E1", "7E9", "TCM")],
        "discover_service": "21",
        "include_root_packs": False,
        "note": "Auto protocol detect (ATSP0) for any 1996+ OBD-II vehicle.",
    },
}

DEFAULT_SETTINGS = {
    "theme": "dark",
    "unit_system": "imperial",
    "display_mode": "normal",
    "show_readout_bar": False,
    "default_port": "AUTO",
    "auto_select_port": True,
    "brand_preset": "Universal OBD-II",
    "sidebar_visible": True,
    "baud_rate": 115200,
    "time_window_s": 0,
    "crosshair_enabled": True,
    "crosshair_sync": True,
    "crosshair_h_line": False,
    "crosshair_readout": True,
    "show_pane_stats": False,
    "alerts_enabled": True,
    "fast_multi_pid": True,
    "popout_enabled": True,
    "show_welcome_on_startup": True,
    "group_duplicate_pids": True,
    "developer_tools": False,
    "alerts": {
        "COOLANT": {"max": 220.0},
        "OIL_TEMP": {"max": 250.0},
        "VOLTS": {"min": 13.0, "max": 15.2},
    },
}

THEMES = {
    "dark": {
        "bg": "#020617",
        "panel": "#0f172a",
        "surface": "#1e293b",
        "hover": "#334155",
        "border": "#334155",
        "border_btn": "#475569",
        "text": "#f8fafc",
        "muted": "#94a3b8",
        "accent": "#0284c7",
        "accent_border": "#38bdf8",
        "plot_bg": "#0f172a",
        "axis": "#cbd5e1",
        "ok_text": "#4ade80",
        "chip_bg": "#1e293b",
        "readout_text": "#38bdf8",
    },
    "light": {
        "bg": "#f1f5f9",
        "panel": "#ffffff",
        "surface": "#e2e8f0",
        "hover": "#cbd5e1",
        "border": "#cbd5e1",
        "border_btn": "#94a3b8",
        "text": "#0f172a",
        "muted": "#475569",
        "accent": "#0284c7",
        "accent_border": "#0369a1",
        "plot_bg": "#ffffff",
        "axis": "#1e293b",
        "ok_text": "#15803d",
        "chip_bg": "#f8fafc",
        "readout_text": "#0369a1",
    },
}

PIDS = {
    "RPM": {"cat": "Engine", "hdr": "7DF", "rax": "", "cmd": "010C", "name": "Engine RPM", "unit": "rpm", "fn": lambda b: ((b[0] * 256) + b[1]) / 4.0},
    "SPEED": {"cat": "Engine", "hdr": "7DF", "rax": "", "cmd": "010D", "name": "Vehicle Speed", "unit": "mph", "fn": lambda b: b[0] * 0.621371},
    "LOAD": {"cat": "Engine", "hdr": "7DF", "rax": "", "cmd": "0104", "name": "Calculated Engine Load", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "ABS_LOAD": {"cat": "Engine", "hdr": "7DF", "rax": "", "cmd": "0143", "name": "Absolute Load Value", "unit": "%", "fn": lambda b: ((b[0] * 256) + b[1]) * 100.0 / 255.0},
    "RUN_TIME": {"cat": "Engine", "hdr": "7DF", "rax": "", "cmd": "011F", "name": "Time Since Engine Start", "unit": "s", "fn": lambda b: float((b[0] * 256) + b[1])},
    "COOLANT": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "0105", "name": "Coolant Temp", "unit": "°F", "fn": lambda b: (b[0] - 40) * 9 / 5 + 32},
    "OIL_TEMP": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "015C", "name": "Engine Oil Temp (Mode 01)", "unit": "°F", "fn": lambda b: (b[0] - 40) * 9 / 5 + 32},
    "IAT": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "010F", "name": "Intake Air Temp", "unit": "°F", "fn": lambda b: (b[0] - 40) * 9 / 5 + 32},
    "AMBIENT": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "0146", "name": "Ambient Air Temp", "unit": "°F", "fn": lambda b: (b[0] - 40) * 9 / 5 + 32},
    "CAT_B1S1": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "013C", "name": "Catalyst Temp B1S1", "unit": "°F", "fn": lambda b: (((b[0] * 256) + b[1]) / 10.0 - 40.0) * 9 / 5 + 32},
    "CAT_B2S1": {"cat": "Temps", "hdr": "7DF", "rax": "", "cmd": "013D", "name": "Catalyst Temp B2S1", "unit": "°F", "fn": lambda b: (((b[0] * 256) + b[1]) / 10.0 - 40.0) * 9 / 5 + 32},
    "THROTTLE": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0111", "name": "Throttle Position", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "REL_THROT": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0145", "name": "Relative Throttle Pos", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "CMD_THROT": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "014C", "name": "Commanded Throttle Actuator", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "PEDAL_D": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0149", "name": "Accelerator Pedal D", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "PEDAL_E": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "014A", "name": "Accelerator Pedal E", "unit": "%", "fn": lambda b: b[0] * 100.0 / 255.0},
    "MAP": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "010B", "name": "Intake Manifold Pressure", "unit": "kPa", "fn": lambda b: float(b[0])},
    "BARO": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0133", "name": "Barometric Pressure", "unit": "kPa", "fn": lambda b: float(b[0])},
    "STFT1": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0106", "name": "Short Term Fuel Trim B1", "unit": "%", "fn": lambda b: (b[0] - 128) * 100.0 / 128.0},
    "LTFT1": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0107", "name": "Long Term Fuel Trim B1", "unit": "%", "fn": lambda b: (b[0] - 128) * 100.0 / 128.0},
    "STFT2": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0108", "name": "Short Term Fuel Trim B2", "unit": "%", "fn": lambda b: (b[0] - 128) * 100.0 / 128.0},
    "LTFT2": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0109", "name": "Long Term Fuel Trim B2", "unit": "%", "fn": lambda b: (b[0] - 128) * 100.0 / 128.0},
    "CMD_EQ": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0144", "name": "Commanded Equivalence Ratio", "unit": "λ", "fn": lambda b: ((b[0] * 256) + b[1]) * 2.0 / 65536.0},
    "O2_B1S1": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0114", "name": "O2 Sensor B1S1 Voltage", "unit": "V", "fn": lambda b: b[0] / 200.0},
    "O2_B1S2": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0115", "name": "O2 Sensor B1S2 Voltage", "unit": "V", "fn": lambda b: b[0] / 200.0},
    "O2_B2S1": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0118", "name": "O2 Sensor B2S1 Voltage", "unit": "V", "fn": lambda b: b[0] / 200.0},
    "O2_B2S2": {"cat": "Fuel/Air", "hdr": "7DF", "rax": "", "cmd": "0119", "name": "O2 Sensor B2S2 Voltage", "unit": "V", "fn": lambda b: b[0] / 200.0},
    "TIMING": {"cat": "Ignition", "hdr": "7DF", "rax": "", "cmd": "010E", "name": "Timing Advance", "unit": "°", "fn": lambda b: (b[0] / 2.0) - 64.0},
    "VOLTS": {"cat": "Electrical", "hdr": "7DF", "rax": "", "cmd": "0142", "name": "Control Module Voltage", "unit": "V", "fn": lambda b: ((b[0] * 256) + b[1]) / 1000.0},
}

MATH_PIDS = {
    "MATH_TOT_FT1": {
        "cat": "Fuel/Air",
        "hdr": "MATH",
        "rax": "",
        "cmd": "MATH",
        "math": True,
        "deps": ["STFT1", "LTFT1"],
        "name": "Total Fuel Trim B1",
        "unit": "%",
        "calc": lambda vals: vals["STFT1"] + vals["LTFT1"],
    },
    "MATH_TOT_FT2": {
        "cat": "Fuel/Air",
        "hdr": "MATH",
        "rax": "",
        "cmd": "MATH",
        "math": True,
        "deps": ["STFT2", "LTFT2"],
        "name": "Total Fuel Trim B2",
        "unit": "%",
        "calc": lambda vals: vals["STFT2"] + vals["LTFT2"],
    },
    "MATH_BANK_DELTA": {
        "cat": "Fuel/Air",
        "hdr": "MATH",
        "rax": "",
        "cmd": "MATH",
        "math": True,
        "deps": ["STFT1", "LTFT1", "STFT2", "LTFT2"],
        "name": "Bank 1-2 Trim Delta",
        "unit": "%",
        "calc": lambda vals: (vals["STFT1"] + vals["LTFT1"]) - (vals["STFT2"] + vals["LTFT2"]),
    },
    "MATH_OIL_COOL_DELTA": {
        "cat": "Temps",
        "hdr": "MATH",
        "rax": "",
        "cmd": "MATH",
        "math": True,
        "deps": ["OIL_TEMP", "COOLANT"],
        "name": "Oil - Coolant Delta",
        "unit": "°F",
        "calc": lambda vals: vals["OIL_TEMP"] - vals["COOLANT"],
    },
    "MATH_VAC_BOOST": {
        "cat": "Fuel/Air",
        "hdr": "MATH",
        "rax": "",
        "cmd": "MATH",
        "math": True,
        "deps": ["MAP", "BARO"],
        "name": "Manifold Boost/Vac",
        "unit": "psi",
        "calc": lambda vals: (vals["MAP"] - vals["BARO"]) * 0.145038,
    },
}

MODE01_BYTES = {
    "04": 1, "05": 1, "06": 1, "07": 1, "08": 1, "09": 1, "0B": 1, "0C": 2,
    "0D": 1, "0E": 1, "0F": 1, "11": 1, "14": 2, "15": 2, "18": 2, "19": 2,
    "1F": 2, "33": 1, "3C": 2, "3D": 2, "42": 2, "43": 2, "44": 2, "45": 1,
    "46": 1, "49": 1, "4A": 1, "4C": 1, "5C": 1,
}

MODE06_MIDS = {
    0x01: "O2 Sensor B1S1", 0x02: "O2 Sensor B1S2", 0x03: "O2 Sensor B1S3", 0x04: "O2 Sensor B1S4",
    0x05: "O2 Sensor B2S1", 0x06: "O2 Sensor B2S2", 0x07: "O2 Sensor B2S3", 0x08: "O2 Sensor B2S4",
    0x21: "Catalyst Bank 1", 0x22: "Catalyst Bank 2",
    0x31: "EGR Bank 1", 0x32: "EGR Bank 2", 0x35: "VVT Bank 1", 0x36: "VVT Bank 2",
    0x3A: "EVAP (Cap Off)", 0x3B: "EVAP (0.090 in)", 0x3C: "EVAP (0.040 in)", 0x3D: "EVAP (0.020 in)",
    0x41: "O2 Heater B1S1", 0x42: "O2 Heater B1S2", 0x45: "O2 Heater B2S1", 0x46: "O2 Heater B2S2",
    0xA1: "Misfire General", 0xA2: "Misfire Cylinder 1", 0xA3: "Misfire Cylinder 2",
    0xA4: "Misfire Cylinder 3", 0xA5: "Misfire Cylinder 4", 0xA6: "Misfire Cylinder 5",
    0xA7: "Misfire Cylinder 6", 0xA8: "Misfire Cylinder 7", 0xA9: "Misfire Cylinder 8",
    0xAA: "Misfire Cylinder 9", 0xAB: "Misfire Cylinder 10", 0xAC: "Misfire Cylinder 11", 0xAD: "Misfire Cylinder 12",
}

MODE06_TIDS = {
    0x01: "Rich-to-Lean Threshold", 0x02: "Lean-to-Rich Threshold",
    0x03: "Low Sensor Voltage (Switch)", 0x04: "High Sensor Voltage (Switch)",
    0x05: "Rich-to-Lean Switch Time", 0x06: "Lean-to-Rich Switch Time",
    0x07: "Min Sensor Voltage", 0x08: "Max Sensor Voltage",
    0x09: "Time Between Transitions", 0x0A: "Sensor Period",
    0x0B: "EWMA Misfire Count (10 Cycles)", 0x0C: "Misfire Count (Current Cycle)",
}

MODE06_UASID = {
    0x01: (1.0, 0.0, ""), 0x02: (0.1, 0.0, ""), 0x03: (0.01, 0.0, ""), 0x04: (0.001, 0.0, ""),
    0x05: (0.0000305, 0.0, ""), 0x06: (0.000305, 0.0, ""), 0x07: (0.25, 0.0, "rpm"),
    0x0A: (0.122, 0.0, "mV"), 0x0B: (0.001, 0.0, "V"), 0x0C: (0.01, 0.0, "V"),
    0x0D: (0.00390625, 0.0, "mA"), 0x0E: (0.001, 0.0, "A"),
    0x10: (1.0, 0.0, "ms"), 0x11: (100.0, 0.0, "ms"), 0x12: (1.0, 0.0, "s"),
    0x14: (1.0, 0.0, "Ω"), 0x15: (0.01, 0.0, "Ω"), 0x16: (0.1, -40.0, "°C"),
    0x24: (1.0, 0.0, "counts"), 0x25: (1.0, 0.0, "ms"), 0x26: (0.1, 0.0, "ms"),
    0x27: (0.01, 0.0, "g/s"), 0x2F: (0.01, 0.0, "%"), 0x30: (0.001, 0.0, "ms"),
}


def decode_mode06_value(uasid, raw_u16):
    signed = uasid >= 0x80
    val = raw_u16 - 65536 if (signed and raw_u16 >= 32768) else raw_u16
    base_id = uasid - 0x80 if signed else uasid
    if uasid == 0xFC:
        return round(val * 0.01, 4), "kPa"
    if uasid == 0xFD:
        return round(val * 0.001, 4), "kPa"
    scale, offset, unit = MODE06_UASID.get(base_id, (1.0, 0.0, f"u{uasid:02X}"))
    scaled = val * scale + offset
    if unit == "°C":
        scaled = scaled * 9.0 / 5.0 + 32.0
        unit = "°F"
    return round(scaled, 4), unit

# Compact original plain-English starter dictionary (expand offline via Import DTC Library)
BUILTIN_DTCS = {
    "P0016": "Crankshaft and camshaft bank 1 position mismatch",
    "P0101": "Mass airflow sensor reading out of expected range",
    "P0106": "Manifold pressure (MAP) sensor reading out of range",
    "P0107": "Manifold pressure (MAP) sensor voltage too low",
    "P0108": "Manifold pressure (MAP) sensor voltage too high",
    "P0113": "Intake air temperature sensor signal high (open circuit)",
    "P0117": "Engine coolant temperature sensor voltage too low",
    "P0118": "Engine coolant temperature sensor voltage too high",
    "P0121": "Throttle position sensor reading out of expected range",
    "P0128": "Coolant warming up too slowly (thermostat or ECT sensor)",
    "P0131": "Upstream O2 sensor bank 1 voltage stuck low",
    "P0133": "Upstream O2 sensor bank 1 responding slowly",
    "P0151": "Upstream O2 sensor bank 2 voltage stuck low",
    "P0153": "Upstream O2 sensor bank 2 responding slowly",
    "P0171": "Bank 1 air-fuel mixture running too lean",
    "P0172": "Bank 1 air-fuel mixture running too rich",
    "P0174": "Bank 2 air-fuel mixture running too lean",
    "P0175": "Bank 2 air-fuel mixture running too rich",
    "P0201": "Cylinder 1 fuel injector circuit fault",
    "P0202": "Cylinder 2 fuel injector circuit fault",
    "P0203": "Cylinder 3 fuel injector circuit fault",
    "P0204": "Cylinder 4 fuel injector circuit fault",
    "P0205": "Cylinder 5 fuel injector circuit fault",
    "P0206": "Cylinder 6 fuel injector circuit fault",
    "P0207": "Cylinder 7 fuel injector circuit fault",
    "P0208": "Cylinder 8 fuel injector circuit fault",
    "P0300": "Multiple or random cylinder misfires detected",
    "P0301": "Cylinder 1 misfire detected",
    "P0302": "Cylinder 2 misfire detected",
    "P0303": "Cylinder 3 misfire detected",
    "P0304": "Cylinder 4 misfire detected",
    "P0305": "Cylinder 5 misfire detected",
    "P0306": "Cylinder 6 misfire detected",
    "P0307": "Cylinder 7 misfire detected",
    "P0308": "Cylinder 8 misfire detected",
    "P0325": "Knock sensor 1 circuit fault",
    "P0330": "Knock sensor 2 circuit fault",
    "P0335": "Crankshaft position sensor signal fault",
    "P0339": "Crankshaft position sensor intermittent signal",
    "P0340": "Camshaft position sensor circuit fault",
    "P0344": "Camshaft position sensor intermittent signal",
    "P0404": "EGR valve position out of expected range",
    "P0420": "Bank 1 catalytic converter efficiency below threshold",
    "P0430": "Bank 2 catalytic converter efficiency below threshold",
    "P0440": "Evaporative emissions system general fault",
    "P0442": "Small evaporative emissions vapor leak",
    "P0455": "Large evaporative emissions vapor leak (check gas cap)",
    "P0456": "Very small evaporative emissions vapor leak",
    "P0507": "Idle speed higher than target RPM",
    "P0520": "Engine oil pressure sensor circuit fault",
    "P0562": "System battery voltage below normal",
    "P0563": "System battery voltage above normal",
    "P0700": "Transmission control module requested check-engine light",
    "P0715": "Transmission input/turbine speed sensor fault",
    "P0720": "Transmission output shaft speed sensor fault",
    "P0730": "Incorrect transmission gear ratio detected",
    "P0740": "Torque converter clutch circuit fault",
    "U0001": "High-speed CAN bus communication fault",
    "U0100": "Lost CAN communication with engine control module",
    "U0101": "Lost CAN communication with transmission control module",
    "U0121": "Lost CAN communication with ABS control module",
}


def describe_dtc_structure(code):
    """Return (scope, subsystem) based on standard 5-character OBD-II code layout."""
    code = (code or "").strip().upper()
    if len(code) != 5 or code[0] not in ("P", "C", "B", "U"):
        return "Unknown", "Unknown"

    sys_map = {"P": "Powertrain", "C": "Chassis", "B": "Body", "U": "Network"}
    scope = "Generic (Standard)" if code[1] in ("0", "2") else "Manufacturer-Specific"

    if code[0] == "P":
        sub_map = {
            "0": "Fuel/Air & Emissions",
            "1": "Fuel & Air Metering",
            "2": "Fuel/Injector Circuit",
            "3": "Ignition / Misfire / Sensors",
            "4": "Emissions / Catalyst / EVAP",
            "5": "Speed / Idle / Oil / Voltage",
            "6": "Computer & Output Circuits",
            "7": "Transmission",
            "8": "Transmission",
            "9": "Transmission",
            "A": "Hybrid / Electric Drive",
        }
        sub = sub_map.get(code[2], "Powertrain Subsystem")
    else:
        sub = sys_map[code[0]]
    return scope, sub


def classify_category(name, hdr="", path=""):
    text = f"{path} {name}".lower()
    hdr_u = (hdr or "").upper().strip()
    if hdr_u in ("7E1", "7E2") or any(w in text for w in ("trans", "tcm", "gear", "atf", "tcc", "torque conv", "clutch", "shift", "solenoid")):
        return "Trans"
    if any(w in text for w in ("temp", "coolant", "iat", "catalyst", "ambient", "ect", "eot")):
        return "Temps"
    if any(w in text for w in ("knock", "timing", "spark", "ignit", "misfire", "dwell", "retard", "advance")):
        return "Ignition"
    if any(w in text for w in ("fuel", "stft", "ltft", "trim", "o2", "oxygen", "throttle", "pedal", "map", "maf", "baro", "air", "lambda", "afr", "evap", "inject")):
        return "Fuel/Air"
    if any(w in text for w in ("volt", "batt", "alternator", "charge", "amp", "electrical")):
        return "Electrical"
    if hdr_u in ("7DF", "7E0") or any(w in text for w in ("rpm", "speed", "load", "engine", "oil", "cam", "crank", "torque", "pressure")):
        return "Engine"
    return "Other"


def make_formula_fn(expr):
    def _fn(b):
        env = {
            "A": b[0] if len(b) > 0 else 0,
            "B": b[1] if len(b) > 1 else 0,
            "C": b[2] if len(b) > 2 else 0,
            "D": b[3] if len(b) > 3 else 0,
            "signed": lambda x: x - 256 if x > 127 else x,
        }
        return float(eval(expr, {"__builtins__": {}}, env))
    return _fn


def make_custom_math_fn(expr):
    def _calc(vals):
        env = {"abs": abs, "min": min, "max": max, "round": round, "sqrt": math.sqrt}
        env.update(vals)
        return float(eval(expr, {"__builtins__": {}}, env))
    return _calc


def normalize_pid_group(name):
    """Return (group_key, display_name) so duplicate units and numbered variants collapse cleanly."""
    raw = (name or "").strip()
    clean = raw
    clean = re.sub(r",\s*variant\s*\d+", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bvariant\s*\d+\b", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\(\s*mode\s*\d+\s*\)", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\(\s*(psi|kpa|bar|°f|°c|f|c|mph|km/h|v|mv|%|raw)\s*\)", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r",\s*(1000'?s\s*)?(psi|kpa|bar|raw)\b", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s+in\s+(psi|kpa|bar|°f|°c|mph|km/h)\b", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s+", " ", clean).strip(" ,-")

    key = clean.lower()
    key = key.replace("a/c", "ac")
    key = re.sub(r"\btemp\b", "temperature", key)
    key = re.sub(r"\bpos\b", "position", key)
    key = re.sub(r"^automatic\s+", "", key)
    key = re.sub(r"[^a-z0-9\s]", " ", key)
    key = re.sub(r"\s+", " ", key).strip()

    if key in ("transmission temperature", "transmission fluid temperature", "transmission sump temperature", "atf temperature"):
        return "transmission fluid temperature", "Transmission Fluid Temp"
    if key in ("engine oil temperature", "oil temperature"):
        return "engine oil temperature", "Engine Oil Temp"
    return key or raw.lower(), clean or raw


def pid_source_type(meta):
    if meta.get("math"):
        return "Math"
    if meta.get("hdr", "7DF").upper() == "7DF" and meta.get("cmd", "").upper().startswith("01"):
        return "Standard"
    return "Enhanced"


def make_obdb_fn(fmt):
    bix = int(fmt.get("bix", 0) or 0)
    length = int(fmt.get("len", 8) or 8)
    mul = float(fmt["mul"]) if fmt.get("mul") is not None else 1.0
    div = float(fmt["div"]) if fmt.get("div") not in (None, 0) else 1.0
    add = float(fmt["add"]) if fmt.get("add") is not None else 0.0
    signed = bool(fmt.get("sign", False))
    to_f = str(fmt.get("unit", "")).lower() == "celsius"

    def _fn(b):
        needed_bytes = (bix + length + 7) // 8
        if len(b) < needed_bytes:
            return None
        val = 0
        for byte in b[:needed_bytes]:
            val = (val << 8) | byte
        shift = (needed_bytes * 8) - (bix + length)
        raw = (val >> shift) & ((1 << length) - 1)
        if signed and (raw & (1 << (length - 1))):
            raw -= 1 << length
        scaled = (raw * mul / div) + add
        if to_f:
            scaled = scaled * 9.0 / 5.0 + 32.0
        return float(scaled)

    return _fn


def convert_unit_label(raw_unit, unit_system="imperial"):
    if unit_system != "metric":
        return raw_unit
    mapping = {"°F": "°C", "mph": "km/h", "psi": "kPa"}
    return mapping.get(raw_unit, raw_unit)


def convert_value_between_systems(meta, val, from_sys, to_sys):
    if from_sys == to_sys or meta is None or val is None:
        return val
    if isinstance(val, float) and math.isnan(val):
        return val
    base_u = meta.get("unit", "")
    is_delta = "delta" in meta.get("name", "").lower()
    if from_sys == "imperial" and to_sys == "metric":
        if base_u == "°F":
            return round(val * 5.0 / 9.0, 3) if is_delta else round((val - 32.0) * 5.0 / 9.0, 3)
        if base_u == "mph":
            return round(val * 1.60934, 3)
        if base_u == "psi":
            return round(val * 6.89476, 3)
    elif from_sys == "metric" and to_sys == "imperial":
        if base_u == "°F":
            return round(val * 9.0 / 5.0, 3) if is_delta else round((val * 9.0 / 5.0) + 32.0, 3)
        if base_u == "mph":
            return round(val / 1.60934, 3)
        if base_u == "psi":
            return round(val / 6.89476, 3)
    return val


def normalize_port_name(port_txt):
    p = (port_txt or "").strip()
    if not p or p.upper() == "AUTO":
        return "AUTO"
    if p.isdigit() and sys.platform.startswith("win"):
        return f"COM{p}"
    if sys.platform.startswith("win") or p.upper().startswith("COM"):
        return p.upper()
    return p


def score_com_port(port_info, preferred_port="AUTO"):
    dev_raw = (port_info.device or "").strip()
    dev = dev_raw.upper()
    desc = (port_info.description or "").upper()
    hwid = (port_info.hwid or "").upper()
    pref = (preferred_port or "").strip()

    tag = ""
    score = 0
    if pref and pref.upper() != "AUTO" and dev_raw.lower() == pref.lower():
        score += 100
        tag = "[Default]"
    if any(k in desc for k in ("VLINK", "OBD", "STN")):
        score += 60
        tag = tag or "[OBD]"
    elif "/DEV/RFCOMM" in dev:
        score += 50
        tag = tag or "[BT RFCOMM]"
    elif "BTHENUM" in hwid or "BLUETOOTH" in desc:
        if "000000000000" in hwid or "LOCALMFG&0000" in hwid:
            score -= 20
            tag = tag or "[BT Incoming?]"
        else:
            score += 40
            tag = tag or "[BT Outgoing?]"
    elif "/DEV/TTYUSB" in dev or "/DEV/TTYACM" in dev or "/DEV/CU.USB" in dev or any(k in desc for k in ("USB", "FTDI", "CH340", "CP210")):
        score += 35
        tag = tag or "[USB]"
    elif re.match(r"^/DEV/TTYS\d+$", dev):
        score -= 40
        tag = tag or "[System]"

    return score, tag


# ---------------------------------------------------------------------------
# Wrapping Flow Layout
# ---------------------------------------------------------------------------
class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, spacing=5):
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect, test_only):
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_h = 0

        for item in self._items:
            sz = item.sizeHint()
            next_x = x + sz.width() + self._spacing
            if next_x - self._spacing > eff.right() and line_h > 0:
                x = eff.x()
                y += line_h + self._spacing
                next_x = x + sz.width() + self._spacing
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), sz))
            x = next_x
            line_h = max(line_h, sz.height())
        return y + line_h - rect.y() + m.bottom()


# ---------------------------------------------------------------------------
# Lockable PlotWidget
# ---------------------------------------------------------------------------
class LockablePlotWidget(pg.PlotWidget):
    def __init__(self, is_unlocked_fn):
        super().__init__()
        self._is_unlocked_fn = is_unlocked_fn
        self.apply_lock_state()

    def _can_interact(self, event):
        return self._is_unlocked_fn() or bool(event.modifiers() & Qt.ShiftModifier)

    def apply_lock_state(self):
        unlocked = self._is_unlocked_fn()
        self.setMouseEnabled(x=unlocked, y=unlocked)
        pi = self.getPlotItem()
        pi.vb.setMouseEnabled(x=unlocked, y=unlocked)
        pi.setMenuEnabled(unlocked)

    def viewportEvent(self, event):
        if event.type() in (QEvent.NativeGesture, QEvent.Gesture) and not self._is_unlocked_fn():
            event.accept()
            return True
        return super().viewportEvent(event)

    def wheelEvent(self, event):
        if self._can_interact(event):
            self.setMouseEnabled(x=True, y=True)
            self.getPlotItem().vb.setMouseEnabled(x=True, y=True)
            super().wheelEvent(event)
            self.apply_lock_state()
        elif event.modifiers() & Qt.ControlModifier:
            # Swallow synthetic Ctrl+Wheel events from Windows touchpad pinch-to-zoom
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event):
        if self._can_interact(event):
            self.setMouseEnabled(x=True, y=True)
            self.getPlotItem().vb.setMouseEnabled(x=True, y=True)
            self.getPlotItem().setMenuEnabled(True)
            super().mousePressEvent(event)
        else:
            event.ignore()

    def mouseMoveEvent(self, event):
        if self._can_interact(event) or event.buttons() == Qt.NoButton:
            super().mouseMoveEvent(event)
        else:
            event.ignore()

    def mouseDoubleClickEvent(self, event):
        if self._can_interact(event):
            super().mouseDoubleClickEvent(event)
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.apply_lock_state()


# ---------------------------------------------------------------------------
# Background OBD Polling, Auto-Discovery & DTC Reader Thread
# ---------------------------------------------------------------------------
class AdapterProbeThread(QThread):
    progress = Signal(str)
    found = Signal(str, int, str)
    not_found = Signal(str)

    def __init__(self, preferred_port="AUTO"):
        super().__init__()
        self.preferred_port = preferred_port
        self._running = True

    def stop(self):
        self._running = False

    def _probe_port(self, device, baud):
        ser = None
        try:
            ser = serial.Serial(device, baud, timeout=0.2, write_timeout=0.7)
            time.sleep(0.15)
            for cmd in ("ATI", "ATZ"):
                if not self._running:
                    return ""
                ser.reset_input_buffer()
                ser.write((cmd + "\r").encode("ascii"))
                buf = b""
                deadline = time.time() + (0.9 if cmd == "ATI" else 1.4)
                while time.time() < deadline and self._running:
                    chunk = ser.read(ser.in_waiting or 1)
                    if chunk:
                        buf += chunk
                        if b">" in buf:
                            break
                txt = buf.decode("ascii", errors="ignore").replace("\r", " ").replace("\n", " ").strip()
                if any(tag in txt.upper() for tag in ("ELM", "STN", "VLINK", "OBD")):
                    return txt.replace(">", "").strip()
        except Exception:
            return ""
        finally:
            if ser and ser.is_open:
                try:
                    ser.close()
                except Exception:
                    pass
        return ""

    def run(self):
        ports = list(serial.tools.list_ports.comports())
        if not ports:
            self.not_found.emit("No COM ports detected. Pair your Bluetooth adapter or plug in your USB adapter first.")
            return
        scored = sorted(
            [(score_com_port(p, self.preferred_port)[0], p) for p in ports],
            key=lambda item: (-item[0], item[1].device),
        )
        for _, p in scored:
            for baud in (115200, 38400):
                if not self._running:
                    return
                self.progress.emit(f"Probing {p.device} @ {baud}...")
                banner = self._probe_port(p.device, baud)
                if banner:
                    self.found.emit(p.device, baud, banner)
                    return
        self.not_found.emit(
            "Checked all COM ports at 115200 and 38400 baud, but no ELM327/STN/vLinker adapter replied.\n"
            "Make sure the adapter is plugged into the car (or powered), paired, and closed in other OBD apps."
        )


class OBDWorker(QThread):
    data_ready = Signal(float, dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    supported_found = Signal(set)
    debug_line = Signal(str)
    connected_ok = Signal(str)
    discovery_finished = Signal(list)
    diff_finished = Signal(list)
    dtcs_ready = Signal(list)
    dtcs_cleared = Signal(bool, str)
    readiness_ready = Signal(dict)
    freeze_frame_ready = Signal(dict)
    mode06_ready = Signal(list)

    def __init__(self, pid_registry, brand_cfg, port=None, baud=115200, sim_mode=False, fast_multi_pid=True, unit_system="imperial"):
        super().__init__()
        self.pid_registry = pid_registry
        self.brand_cfg = brand_cfg
        self.port = port
        self.baud = baud
        self.sim_mode = sim_mode
        self.fast_multi_pid = bool(fast_multi_pid)
        self.unit_system = unit_system
        self._multi_pid_failed = False
        self.active_pids = []
        self._running = True
        self._paused = False
        self._scan_requested = False
        self._discovery_requested = False
        self._cancel_discovery = False
        self._diff_targets = None
        self._dtc_read_requested = False
        self._dtc_clear_requested = False
        self._readiness_requested = False
        self._freeze_frame_requested = False
        self._mode06_requested = False
        self._sim_cleared = False
        self.ser = None
        self.current_header = None
        self.current_rax = None
        self._miss_counts = {}

    def set_active_pids(self, pid_keys):
        self.active_pids = list(pid_keys)

    def set_paused(self, paused):
        self._paused = bool(paused)

    def request_full_scan(self):
        self._scan_requested = True

    def request_discovery(self):
        self._cancel_discovery = False
        self._discovery_requested = True

    def cancel_discovery(self):
        self._cancel_discovery = True

    def request_diff(self, entries):
        self._diff_targets = list(entries)

    def request_dtc_read(self):
        self._dtc_read_requested = True

    def request_dtc_clear(self):
        self._dtc_clear_requested = True

    def set_fast_multi_pid(self, enabled):
        self.fast_multi_pid = bool(enabled)
        if self.fast_multi_pid:
            self._multi_pid_failed = False

    def set_unit_system(self, unit_system):
        self.unit_system = unit_system

    def request_readiness(self):
        self._readiness_requested = True

    def request_freeze_frame(self):
        self._freeze_frame_requested = True

    def request_mode06(self):
        self._mode06_requested = True

    def stop(self):
        self._cancel_discovery = True
        self._running = False

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.debug_line.emit(f"[{ts}] {msg}")

    def _send_cmd(self, cmd, timeout_s=1.2, log_io=False):
        self.ser.reset_input_buffer()
        self.ser.write((cmd + "\r").encode("ascii"))
        buf = b""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            chunk = self.ser.read(self.ser.in_waiting or 1)
            if chunk:
                buf += chunk
                if b">" in buf:
                    break
        text = buf.decode("ascii", errors="ignore").replace("\r", "\n").strip()
        if log_io:
            flat = " | ".join(ln.strip() for ln in text.splitlines() if ln.strip()) or "(no reply / timeout)"
            self._log(f"TX {cmd}  ->  RX {flat}")
        return text

    def _set_target(self, hdr, rax="", log_io=False):
        hdr = (hdr or "7DF").upper().strip()
        rax = (rax or "").upper().strip()

        if not rax:
            if hdr == "7E0":
                rax = "7E8"
            elif hdr == "7E1":
                rax = "7E9"
            elif hdr == "7E2":
                rax = "7EA"

        if hdr == self.current_header and rax == self.current_rax:
            return

        if rax:
            self._send_cmd(f"ATSH {hdr}", timeout_s=1.0, log_io=log_io)
            self._send_cmd(f"ATCRA {rax}", timeout_s=1.0, log_io=log_io)
        else:
            self._send_cmd("ATCRA", timeout_s=1.0, log_io=log_io)
            self._send_cmd("ATAR", timeout_s=1.0, log_io=log_io)
            self._send_cmd(f"ATSH {hdr}", timeout_s=1.0, log_io=log_io)

        self.current_header = hdr
        self.current_rax = rax

    def _is_valid_11bit_header(self, hdr):
        return bool(re.fullmatch(r"[0-9A-F]{3}", (hdr or "").upper().strip()))

    def _parse_response(self, raw, cmd):
        if not raw:
            return None
        up = raw.upper()
        if any(err in up for err in ("NO DATA", "ERROR", "UNABLE", "STOPPED", "BUS INIT")):
            return None

        lines = [ln.strip() for ln in up.splitlines() if ln.strip()]
        hex_chunks = []
        for ln in lines:
            if ln == ">" or "SEARCHING" in ln:
                continue
            ln = ln.replace(">", "").strip()
            if ":" in ln:
                ln = ln.split(":", 1)[1].strip()
            cleaned = re.sub(r"[^0-9A-F]", "", ln)
            if not cleaned:
                continue
            if len(cleaned) == 3 and not hex_chunks:
                continue
            hex_chunks.append(cleaned)

        hex_only = "".join(hex_chunks)
        if not hex_only or hex_only.startswith("7F"):
            return None

        cmd_u = cmd.replace(" ", "").upper()
        if cmd_u.startswith("01"):
            target = "41" + cmd_u[2:4]
        elif cmd_u.startswith("22"):
            target = "62" + cmd_u[2:]
        elif cmd_u.startswith("21"):
            target = "61" + cmd_u[2:4]
        else:
            try:
                target = f"{int(cmd_u[:2], 16) + 0x40:02X}" + cmd_u[2:]
            except ValueError:
                return None

        idx = hex_only.find(target)
        if idx == -1:
            return None
        payload = hex_only[idx + len(target) :]
        if len(payload) < 2:
            return None
        return [int(payload[i : i + 2], 16) for i in range(0, len(payload) - 1, 2)]

    def _decode_dtc_pair(self, b1, b2):
        if b1 == 0 and b2 == 0:
            return None
        prefix = ("P", "C", "B", "U")[(b1 >> 6) & 0x03]
        d1 = (b1 >> 4) & 0x03
        d2 = b1 & 0x0F
        d3 = (b2 >> 4) & 0x0F
        d4 = b2 & 0x0F
        return f"{prefix}{d1}{d2:X}{d3:X}{d4:X}"

    def _parse_dtc_response(self, raw, mode_hex):
        """Parse OBD-II Mode 03 (43), 07 (47), or 0A (4A) single-frame, multi-ECU, or ISO-TP multi-frame replies."""
        if not raw:
            return []
        up = raw.upper()
        if any(err in up for err in ("NO DATA", "ERROR", "UNABLE", "STOPPED")):
            return []

        resp_sid = f"{int(mode_hex, 16) + 0x40:02X}"
        lines = [ln.replace(">", "").strip() for ln in up.splitlines() if ln.strip() and ln.strip() != ">"]

        # Reassemble ISO-TP chunks (lines with "0:", "1:", etc.) separately from single-frame ECU lines
        segments = []
        iso_buf = []
        for ln in lines:
            if "SEARCHING" in ln:
                continue
            if ":" in ln:
                part = re.sub(r"[^0-9A-F]", "", ln.split(":", 1)[1])
                if part:
                    iso_buf.append(part)
            else:
                if iso_buf:
                    segments.append("".join(iso_buf))
                    iso_buf = []
                cleaned = re.sub(r"[^0-9A-F]", "", ln)
                if len(cleaned) == 3:
                    continue  # ISO-TP total byte-length header line
                if cleaned:
                    segments.append(cleaned)
        if iso_buf:
            segments.append("".join(iso_buf))

        codes = []
        for seg in segments:
            if seg.startswith("7F"):
                continue
            idx = seg.find(resp_sid)
            if idx == -1:
                continue
            payload_hex = seg[idx + 2 :]
            byte_vals = [int(payload_hex[i : i + 2], 16) for i in range(0, len(payload_hex) - 1, 2)]
            if not byte_vals:
                continue
            # On CAN (ISO 15765-4), byte 0 after 43/47/4A is the DTC count byte
            if len(byte_vals) % 2 == 1:
                byte_vals = byte_vals[1:]
            for i in range(0, len(byte_vals) - 1, 2):
                code = self._decode_dtc_pair(byte_vals[i], byte_vals[i + 1])
                if code and code not in codes:
                    codes.append(code)
        return codes

    def _run_dtc_read(self):
        if self.sim_mode:
            time.sleep(0.25)
            if self._sim_cleared:
                self.dtcs_ready.emit([])
            else:
                self.dtcs_ready.emit([
                    {"code": "P0300", "status": "Confirmed"},
                    {"code": "P0128", "status": "Pending"},
                    {"code": "P0420", "status": "Permanent"},
                ])
            return

        self.status_changed.emit("Reading DTCs...")
        self._set_target("7DF", "", log_io=True)
        found = []
        for mode_hex, label in (("03", "Confirmed"), ("07", "Pending"), ("0A", "Permanent")):
            raw = self._send_cmd(mode_hex, timeout_s=2.5, log_io=True)
            for code in self._parse_dtc_response(raw, mode_hex):
                found.append({"code": code, "status": label})
        self.status_changed.emit(f"Connected ({self.port}) — Found {len(found)} DTC(s)")
        self.dtcs_ready.emit(found)

    def _run_dtc_clear(self):
        if self.sim_mode:
            time.sleep(0.2)
            self._sim_cleared = True
            self.dtcs_cleared.emit(True, "Demo Sim: Cleared simulated DTCs and misfire counters.")
            return

        self.status_changed.emit("Resetting PCM diagnostics & misfire monitors...")
        self._set_target("7DF", "", log_io=True)
        raw = self._send_cmd("04", timeout_s=3.0, log_io=True)
        ok = "44" in re.sub(r"[^0-9A-F]", "", raw.upper()) or "OK" in raw.upper()
        if ok:
            self.status_changed.emit(f"Connected ({self.port}) — Diagnostics & monitors reset")
            self.dtcs_cleared.emit(True, "Reset accepted by PCM. Re-read DTCs or Monitors to verify.")
        else:
            self.status_changed.emit(f"Connected ({self.port}) — Reset reply unclear")
            self.dtcs_cleared.emit(False, f"Adapter returned: {raw or '(no reply)'}")

    def _clean_iso_tp_hex(self, raw):
        if not raw:
            return ""
        up = raw.upper()
        if any(err in up for err in ("NO DATA", "ERROR", "UNABLE", "STOPPED", "BUS INIT")):
            return ""
        chunks = []
        for ln in up.splitlines():
            ln = ln.replace(">", "").strip()
            if not ln or "SEARCHING" in ln:
                continue
            if ":" in ln:
                ln = ln.split(":", 1)[1].strip()
            cleaned = re.sub(r"[^0-9A-F]", "", ln)
            if not cleaned:
                continue
            if len(cleaned) == 3 and not chunks:
                continue
            chunks.append(cleaned)
        return "".join(chunks)

    def _run_readiness_read(self):
        if self.sim_mode:
            time.sleep(0.2)
            self.readiness_ready.emit({
                "mil": False,
                "dtc_count": 0,
                "ignition": "Spark (Gasoline)",
                "monitors": [
                    ("Misfire", "Ready"), ("Fuel System", "Ready"), ("Components", "Ready"),
                    ("Catalyst", "Ready"), ("EVAP System", "Incomplete"),
                    ("Oxygen Sensor", "Ready"), ("O2 Sensor Heater", "Ready"), ("EGR / VVT", "Ready"),
                ],
            })
            return

        self.status_changed.emit("Reading Emissions Readiness (0101)...")
        self._set_target("7E0", "7E8", log_io=True)
        raw = self._send_cmd("0101", timeout_s=2.0, log_io=True)
        b = self._parse_response(raw, "0101")
        if not b or len(b) < 4:
            self._set_target("7DF", "", log_io=True)
            raw = self._send_cmd("0101", timeout_s=2.0, log_io=True)
            b = self._parse_response(raw, "0101")
        self._set_target("7DF", "", log_io=False)

        if not b or len(b) < 4:
            self.readiness_ready.emit({"error": f"No valid 0101 response ({raw or 'timeout'})"})
            return

        a, bb, c, d = b[0], b[1], b[2], b[3]
        is_diesel = bool(bb & 0x08)
        monitors = []
        for name, sup_bit, inc_bit in (("Misfire", 0x01, 0x10), ("Fuel System", 0x02, 0x20), ("Components", 0x04, 0x40)):
            if bb & sup_bit:
                monitors.append((name, "Incomplete" if (bb & inc_bit) else "Ready"))

        spec = (
            [("NMHC Catalyst", 0), ("NOx / SCR", 1), ("Boost Pressure", 3), ("Exhaust Gas Sensor", 5), ("PM Filter", 6), ("EGR / VVT", 7)]
            if is_diesel else
            [("Catalyst", 0), ("Heated Catalyst", 1), ("EVAP System", 2), ("Secondary Air", 3), ("A/C Refrigerant", 4), ("Oxygen Sensor", 5), ("O2 Sensor Heater", 6), ("EGR / VVT", 7)]
        )
        for name, bit in spec:
            if c & (1 << bit):
                monitors.append((name, "Incomplete" if (d & (1 << bit)) else "Ready"))

        self.status_changed.emit(f"Connected ({self.port}) — Readiness loaded")
        self.readiness_ready.emit({
            "mil": bool(a & 0x80),
            "dtc_count": a & 0x7F,
            "ignition": "Compression (Diesel)" if is_diesel else "Spark (Gasoline)",
            "monitors": monitors,
        })

    def _parse_mode02_response(self, raw, pid_hex):
        hex_only = self._clean_iso_tp_hex(raw)
        if not hex_only or hex_only.startswith("7F"):
            return None
        target = f"42{pid_hex.upper()}00"
        idx = hex_only.find(target)
        if idx == -1:
            target = f"42{pid_hex.upper()}"
            idx = hex_only.find(target)
            if idx == -1:
                return None
        payload = hex_only[idx + len(target):]
        if len(payload) < 2:
            return None
        return [int(payload[i : i + 2], 16) for i in range(0, len(payload) - 1, 2)]

    def _run_freeze_frame_read(self):
        if self.sim_mode:
            time.sleep(0.25)
            is_m = (self.unit_system == "metric")
            self.freeze_frame_ready.emit({
                "dtc": "P0300",
                "items": [
                    ("Engine RPM", "2950.0 rpm"), ("Calculated Engine Load", "68.2 %"),
                    ("Vehicle Speed", "68.1 km/h" if is_m else "42.3 mph"),
                    ("Coolant Temp", "91.0 °C" if is_m else "195.8 °F"),
                    ("Intake Air Temp", "32.0 °C" if is_m else "89.6 °F"),
                    ("Intake Manifold Pressure", "78.0 kPa"),
                    ("Timing Advance", "18.5 °"), ("Throttle Position", "38.4 %"),
                    ("Short Term Fuel Trim B1", "7.8 %"), ("Long Term Fuel Trim B1", "4.7 %"),
                    ("Control Module Voltage", "14.2 V"),
                ],
            })
            return

        self.status_changed.emit("Reading Mode 02 Freeze Frame...")
        self._set_target("7E0", "7E8", log_io=True)
        raw_dtc = self._send_cmd("020200", timeout_s=2.0, log_io=True)
        b_dtc = self._parse_mode02_response(raw_dtc, "02")
        if not b_dtc:
            self._set_target("7DF", "", log_io=True)
            raw_dtc = self._send_cmd("020200", timeout_s=2.0, log_io=True)
            b_dtc = self._parse_mode02_response(raw_dtc, "02")

        ff_dtc = self._decode_dtc_pair(b_dtc[0], b_dtc[1]) if (b_dtc and len(b_dtc) >= 2) else None
        if not ff_dtc:
            self._set_target("7DF", "", log_io=False)
            self.status_changed.emit(f"Connected ({self.port}) — No Freeze Frame stored")
            self.freeze_frame_ready.emit({"dtc": None, "items": []})
            return

        items = []
        for key in ("RPM", "LOAD", "SPEED", "COOLANT", "IAT", "MAP", "TIMING", "THROTTLE", "STFT1", "LTFT1", "STFT2", "LTFT2", "VOLTS"):
            meta = PIDS.get(key)
            if not meta:
                continue
            pid_hex = meta["cmd"][2:4]
            raw = self._send_cmd(f"02{pid_hex}00", timeout_s=0.7, log_io=False)
            b = self._parse_mode02_response(raw, pid_hex)
            if b:
                try:
                    val = convert_value_between_systems(meta, meta["fn"](b), "imperial", self.unit_system)
                    disp_u = convert_unit_label(meta["unit"], self.unit_system)
                    items.append((meta["name"], f"{val:.1f} {disp_u}".strip()))
                except Exception:
                    pass
        self._set_target("7DF", "", log_io=False)
        self.status_changed.emit(f"Connected ({self.port}) — Freeze Frame loaded ({ff_dtc})")
        self.freeze_frame_ready.emit({"dtc": ff_dtc, "items": items})

    def _parse_mode06_records(self, raw, expected_mid):
        hex_only = self._clean_iso_tp_hex(raw)
        if not hex_only or hex_only.startswith("7F"):
            return []
        idx = hex_only.find("46")
        if idx == -1:
            return []
        payload = hex_only[idx + 2:]
        b = [int(payload[i : i + 2], 16) for i in range(0, len(payload) - 1, 2)]
        rows = []
        pos = 0
        while pos + 9 <= len(b):
            mid = b[pos]
            if mid != expected_mid:
                break
            tid = b[pos + 1]
            uasid = b[pos + 2]
            raw_val = (b[pos + 3] << 8) | b[pos + 4]
            raw_min = (b[pos + 5] << 8) | b[pos + 6]
            raw_max = (b[pos + 7] << 8) | b[pos + 8]
            pos += 9

            val, unit = decode_mode06_value(uasid, raw_val)
            min_v, _ = decode_mode06_value(uasid, raw_min)
            max_v, _ = decode_mode06_value(uasid, raw_max)
            is_misfire = (0xA1 <= mid <= 0xAD)
            if min_v <= val <= max_v:
                status = "WARN (Misfire > 0)" if (is_misfire and val > 0) else "PASS"
            else:
                status = "FAIL"
            rows.append({
                "mid": f"{mid:02X}",
                "monitor": MODE06_MIDS.get(mid, f"Monitor 0x{mid:02X}"),
                "tid": f"{tid:02X}",
                "test": MODE06_TIDS.get(tid, f"Test ID 0x{tid:02X}"),
                "val": val,
                "min": min_v,
                "max": max_v,
                "unit": unit,
                "status": status,
                "is_misfire": is_misfire,
            })
        return rows

    def _run_mode06_read(self):
        if self.sim_mode:
            time.sleep(0.3)
            gen_v = 0 if self._sim_cleared else 2
            cyl3_v = 0 if self._sim_cleared else 3
            sim_rows = [
                {"mid": "A1", "monitor": "Misfire General", "tid": "0B", "test": "EWMA Misfire Count (10 Cycles)", "val": gen_v, "min": 0, "max": 65535, "unit": "counts", "status": "PASS" if gen_v == 0 else "WARN (Misfire > 0)", "is_misfire": True},
                {"mid": "A2", "monitor": "Misfire Cylinder 1", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A3", "monitor": "Misfire Cylinder 2", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A4", "monitor": "Misfire Cylinder 3", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": cyl3_v, "min": 0, "max": 65535, "unit": "counts", "status": "PASS" if cyl3_v == 0 else "WARN (Misfire > 0)", "is_misfire": True},
                {"mid": "A5", "monitor": "Misfire Cylinder 4", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A6", "monitor": "Misfire Cylinder 5", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A7", "monitor": "Misfire Cylinder 6", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A8", "monitor": "Misfire Cylinder 7", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "A9", "monitor": "Misfire Cylinder 8", "tid": "0C", "test": "Misfire Count (Current Cycle)", "val": 0, "min": 0, "max": 65535, "unit": "counts", "status": "PASS", "is_misfire": True},
                {"mid": "21", "monitor": "Catalyst Bank 1", "tid": "80", "test": "Test ID 0x80", "val": 0.42, "min": 0.0, "max": 0.85, "unit": "", "status": "PASS", "is_misfire": False},
                {"mid": "22", "monitor": "Catalyst Bank 2", "tid": "80", "test": "Test ID 0x80", "val": 0.48, "min": 0.0, "max": 0.85, "unit": "", "status": "PASS", "is_misfire": False},
                {"mid": "01", "monitor": "O2 Sensor B1S1", "tid": "05", "test": "Rich-to-Lean Switch Time", "val": 68.0, "min": 0.0, "max": 250.0, "unit": "ms", "status": "PASS", "is_misfire": False},
            ]
            self.mode06_ready.emit(sim_rows)
            return

        self.status_changed.emit("Scanning Supported Monitors...")
        self._set_target("7E0", "7E8", log_io=True)
        supported_mids = []
        probed_a0 = False
        for base in (0x00, 0x20, 0x40, 0x60, 0x80, 0xA0):
            if base == 0xA0:
                probed_a0 = True
            cmd = f"06{base:02X}"
            raw = self._send_cmd(cmd, timeout_s=1.2, log_io=True)
            hex_only = self._clean_iso_tp_hex(raw)
            target = f"46{base:02X}"
            idx = hex_only.find(target)
            if idx == -1 or len(hex_only) < idx + 12:
                break
            mask = int(hex_only[idx + 4 : idx + 12], 16)
            for bit in range(32):
                if mask & (1 << (31 - bit)):
                    mid_num = base + bit + 1
                    if mid_num not in (0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0, 0xE0):
                        supported_mids.append(mid_num)
            if not (mask & 1):
                break

        if not probed_a0:
            raw = self._send_cmd("06A0", timeout_s=1.0, log_io=True)
            hex_only = self._clean_iso_tp_hex(raw)
            idx = hex_only.find("46A0")
            if idx != -1 and len(hex_only) >= idx + 12:
                mask = int(hex_only[idx + 4 : idx + 12], 16)
                for bit in range(32):
                    if mask & (1 << (31 - bit)):
                        mid_num = 0xA0 + bit + 1
                        if mid_num not in supported_mids:
                            supported_mids.append(mid_num)

        if not supported_mids:
            supported_mids = [0x01, 0x02, 0x05, 0x06, 0x21, 0x22, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9]

        all_rows = []
        for i, mid in enumerate(supported_mids, start=1):
            if not self._running:
                break
            self.status_changed.emit(f"Reading Monitor 0x{mid:02X} ({i}/{len(supported_mids)})...")
            raw = self._send_cmd(f"06{mid:02X}", timeout_s=1.2, log_io=False)
            recs = self._parse_mode06_records(raw, mid)
            all_rows.extend(recs)

        self._set_target("7DF", "", log_io=False)
        self._log(f"Mode 06 scan complete: {len(all_rows)} test record(s) from {len(supported_mids)} MIDs.")
        self.status_changed.emit(f"Connected ({self.port}) — Monitors loaded ({len(all_rows)} tests)")
        self.mode06_ready.emit(all_rows)

    def _poll_mode01_fast_batch(self, pid_hexes):
        cmd = "01" + "".join(pid_hexes)
        self._set_target("7E0", "7E8", log_io=False)
        raw = self._send_cmd(cmd, timeout_s=0.7, log_io=False)
        hex_only = self._clean_iso_tp_hex(raw)
        if not hex_only or hex_only.startswith("7F"):
            return None
        idx = hex_only.find("41")
        if idx == -1:
            return None
        pos = idx + 2
        remaining = set(pid_hexes)
        out = {}
        while remaining and pos + 2 <= len(hex_only):
            pid = hex_only[pos : pos + 2]
            if pid not in remaining:
                break
            nbytes = MODE01_BYTES.get(pid, 0)
            if nbytes <= 0 or pos + 2 + (nbytes * 2) > len(hex_only):
                break
            chunk_hex = hex_only[pos + 2 : pos + 2 + (nbytes * 2)]
            out[pid] = [int(chunk_hex[i : i + 2], 16) for i in range(0, len(chunk_hex), 2)]
            remaining.remove(pid)
            pos += 2 + (nbytes * 2)
        return out if not remaining else None

    def _parse_mode01_bitmask(self, raw, base):
        if not raw:
            return 0
        up = raw.upper()
        if any(err in up for err in ("NO DATA", "ERROR", "UNABLE", "STOPPED")):
            return 0
        target = f"41{base:02X}"
        combined = 0
        for ln in up.splitlines():
            cleaned = re.sub(r"[^0-9A-F]", "", ln)
            idx = cleaned.find(target)
            if idx != -1 and len(cleaned) >= idx + len(target) + 8:
                mask_hex = cleaned[idx + len(target) : idx + len(target) + 8]
                combined |= int(mask_hex, 16)
        if combined == 0:
            b = self._parse_response(raw, f"01{base:02X}")
            if b and len(b) >= 4:
                combined = (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]
        return combined

    def _negotiate_protocol(self):
        p1 = self.brand_cfg.get("protocol", "ATSP6")
        p2 = self.brand_cfg.get("fallback", "ATSP0")
        for proto, wait_s in ((p1, 3.5), (p2, 6.0)):
            self.status_changed.emit(f"Connecting to car bus ({proto})...")
            self._send_cmd(proto, timeout_s=1.0, log_io=True)
            self.current_header = None
            self.current_rax = None
            self._set_target("7DF", "", log_io=True)
            raw = self._send_cmd("0100", timeout_s=wait_s, log_io=True)
            if self._parse_mode01_bitmask(raw, 0x00):
                self._send_cmd("ATDP", timeout_s=1.0, log_io=True)
                return raw
        return ""

    def _scan_all_loaded_pids(self, cached_0100_raw=""):
        matched = set()
        self._set_target("7DF", "", log_io=True)
        supported_m01 = set()

        for base in (0x00, 0x20, 0x40, 0x60):
            cmd = f"01{base:02X}"
            raw = cached_0100_raw if (base == 0x00 and cached_0100_raw) else self._send_cmd(cmd, timeout_s=2.5, log_io=True)
            mask = self._parse_mode01_bitmask(raw, base)
            if not mask:
                break
            for bit in range(32):
                if mask & (1 << (31 - bit)):
                    supported_m01.add(f"01{base + bit + 1:02X}")
            if not (mask & 1):
                break

        for k, v in self.pid_registry.items():
            if v["cmd"].upper() in supported_m01:
                matched.add(k)

        groups = {}
        for k, v in self.pid_registry.items():
            hdr = v.get("hdr", "7DF").upper().strip()
            if not v["cmd"].upper().startswith("01") and self._is_valid_11bit_header(hdr):
                sig = (hdr, v.get("rax", ""), v["cmd"].upper())
                groups.setdefault(sig, []).append(k)

        total = len(groups)
        for i, ((hdr, rax, cmd), keys) in enumerate(groups.items(), start=1):
            if not self._running:
                break
            self.status_changed.emit(f"Scanning PIDs ({i}/{total})...")
            try:
                self._set_target(hdr, rax, log_io=False)
                raw = self._send_cmd(cmd, timeout_s=0.65, log_io=False)
                b = self._parse_response(raw, cmd)
                names_preview = ", ".join(self.pid_registry[k]["name"] for k in keys[:2])
                if b:
                    hit = False
                    for k in keys:
                        if self.pid_registry[k]["fn"](b) is not None:
                            matched.add(k)
                            hit = True
                    if hit:
                        self._log(f"[OK] {hdr} {cmd} ({names_preview}) -> {' '.join(f'{x:02X}' for x in b[:8])}")
                else:
                    if any(w in names_preview.lower() for w in ("knock", "trans", "gear", "oil")):
                        flat = raw.replace("\n", " ").strip() or "timeout"
                        self._log(f"[NO REPLY] {hdr} {cmd} ({names_preview}) -> {flat}")
            except Exception:
                pass

        self._set_target("7DF", "", log_io=True)
        self.supported_found.emit(matched)
        self._log(f"Scan complete: {len(matched)} working PIDs found.")
        if matched:
            self.status_changed.emit(f"Connected ({self.port}) — {len(matched)} working PIDs [✓]")
        else:
            self.status_changed.emit(
                f"Connected ({self.port}) — 0 PIDs replied (verify key is in RUN / engine idling, click Debug Log)"
            )

    def _lookup_known_names(self, hdr, cmd):
        return [
            v["name"]
            for v in self.pid_registry.values()
            if v.get("hdr", "").upper() == hdr and v.get("cmd", "").upper() == cmd
        ]

    def _run_service21_discovery(self):
        found = []
        modules = self.brand_cfg.get("modules", [("7E0", "7E8", "PCM"), ("7E1", "7E9", "TCM")])
        if self.sim_mode:
            self.status_changed.emit("Simulating Service 21 discovery...")
            time.sleep(0.35)
            found = [
                {"hdr": "7E0", "rax": "7E8", "mod": "PCM", "cmd": "212D", "bytes": [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x9A], "known": self._lookup_known_names("7E0", "212D")},
                {"hdr": "7E0", "rax": "7E8", "mod": "PCM", "cmd": "2142", "bytes": [0x00, 0x04, 0x18, 0x00], "known": []},
                {"hdr": "7E1", "rax": "7E9", "mod": "TCM", "cmd": "2130", "bytes": [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x08], "known": self._lookup_known_names("7E1", "2130")},
                {"hdr": "7E1", "rax": "7E9", "mod": "TCM", "cmd": "215C", "bytes": [0x0D, 0xD0, 0x00, 0x50, 0x85], "known": self._lookup_known_names("7E1", "215C")},
            ]
            self.status_changed.emit("Connected (Demo Simulation)")
            self.discovery_finished.emit(found)
            return

        self._log(f"Starting read-only Service 21 discovery on {[m[0] for m in modules]}...")
        for hdr, rax, mod in modules:
            if not self._running or self._cancel_discovery:
                break
            self._set_target(hdr, rax, log_io=True)
            for pid in range(0x00, 0x100):
                if not self._running or self._cancel_discovery:
                    break
                if pid % 8 == 0:
                    self.status_changed.emit(f"Discovering {mod} ({hdr}) 21{pid:02X} ({pid}/256) — {len(found)} found...")
                cmd = f"21{pid:02X}"
                try:
                    raw = self._send_cmd(cmd, timeout_s=0.35, log_io=False)
                    b = self._parse_response(raw, cmd)
                    if b:
                        known = self._lookup_known_names(hdr, cmd)
                        found.append({"hdr": hdr, "rax": rax, "mod": mod, "cmd": cmd, "bytes": b, "known": known})
                        tag = f" ({', '.join(known[:2])})" if known else " [NEW]"
                        self._log(f"[DISCOVERED] {hdr} {cmd}{tag} -> {' '.join(f'{x:02X}' for x in b)}")
                except Exception:
                    pass

        self._set_target("7DF", "", log_io=True)
        self._log(f"Service 21 discovery finished: {len(found)} responding blocks.")
        self.status_changed.emit(f"Connected ({self.port}) — Discovery found {len(found)} blocks")
        self.discovery_finished.emit(found)

    def _run_discovery_diff(self, baseline_entries):
        results = []
        if self.sim_mode:
            time.sleep(0.3)
            for e in baseline_entries:
                nb = list(e["bytes"])
                if e["cmd"] == "2142":
                    nb[1] = (nb[1] + 5) & 0xFF
                if e["cmd"] == "2130":
                    nb[7] = 0x01 if nb[7] == 0x08 else 0x08
                changed = [i for i in range(min(len(nb), len(e["bytes"]))) if nb[i] != e["bytes"][i]]
                results.append({**e, "new_bytes": nb, "changed": changed})
            self.diff_finished.emit(results)
            return

        self.status_changed.emit(f"Comparing {len(baseline_entries)} discovered blocks...")
        for e in baseline_entries:
            if not self._running:
                break
            try:
                self._set_target(e["hdr"], e["rax"], log_io=False)
                raw = self._send_cmd(e["cmd"], timeout_s=0.45, log_io=False)
                nb = self._parse_response(raw, e["cmd"]) or []
            except Exception:
                nb = []
            ob = e["bytes"]
            changed = [i for i in range(min(len(ob), len(nb))) if ob[i] != nb[i]]
            results.append({**e, "new_bytes": nb, "changed": changed})

        self._set_target("7DF", "", log_io=False)
        self.status_changed.emit(f"Connected ({self.port}) — Diff snapshot complete")
        self.diff_finished.emit(results)

    def _handle_one_shot_tasks(self):
        if self._scan_requested:
            self._scan_requested = False
            if not self.sim_mode:
                first_0100 = self._negotiate_protocol()
                self._scan_all_loaded_pids(cached_0100_raw=first_0100)
        if self._discovery_requested:
            self._discovery_requested = False
            self._run_service21_discovery()
        if self._diff_targets is not None:
            targets = self._diff_targets
            self._diff_targets = None
            self._run_discovery_diff(targets)
        if self._dtc_read_requested:
            self._dtc_read_requested = False
            self._run_dtc_read()
        if self._dtc_clear_requested:
            self._dtc_clear_requested = False
            self._run_dtc_clear()
        if self._readiness_requested:
            self._readiness_requested = False
            self._run_readiness_read()
        if self._freeze_frame_requested:
            self._freeze_frame_requested = False
            self._run_freeze_frame_read()
        if self._mode06_requested:
            self._mode06_requested = False
            self._run_mode06_read()

    def run(self):
        t0 = time.time()
        if self.sim_mode:
            self.status_changed.emit("Connected (Demo Simulation)")
            self.supported_found.emit(set(self.pid_registry.keys()))
            while self._running:
                self._handle_one_shot_tasks()
                if self._paused:
                    time.sleep(0.1)
                    continue
                t = time.time() - t0
                sample = {}
                rpm_val = 2600 + 1800 * math.sin(t * 0.55) + 400 * math.sin(t * 1.9)
                map_val = max(25.0, min(102.0, 58 + 34 * math.sin(t * 0.42 + 0.6)))
                timing_val = max(8.0, min(42.0, 38.0 - 0.22 * map_val + 0.0025 * rpm_val + 1.5 * math.sin(t * 2.1)))
                for k in self.active_pids:
                    meta = self.pid_registry.get(k) or {}
                    if meta.get("math"):
                        continue
                    name_l = meta.get("name", "").lower()
                    if k == "RPM":
                        sample[k] = round(rpm_val, 1)
                    elif k == "MAP":
                        sample[k] = round(map_val, 1)
                    elif k == "LOAD":
                        sample[k] = round(min(100.0, max(12.0, map_val * 0.95)), 1)
                    elif k == "TIMING":
                        sample[k] = round(timing_val, 2)
                    elif k == "SPEED":
                        sample[k] = round(max(0.0, 42 + 25 * math.sin(t * 0.35)), 1)
                    elif k == "COOLANT":
                        sample[k] = round(192 + 4 * math.sin(t * 0.1), 1)
                    elif k == "OIL_TEMP" or "oil temp" in name_l:
                        sample[k] = round(212 + 3 * math.sin(t * 0.08), 1)
                    elif k == "IAT" or "intake air" in name_l:
                        sample[k] = round(88 + 3 * math.sin(t * 0.15), 1)
                    elif "trans" in name_l and "temp" in name_l:
                        sample[k] = round(168 + 4 * math.sin(t * 0.06), 1)
                    elif k == "THROTTLE":
                        sample[k] = round(max(12.0, 35 + 30 * math.sin(t * 0.55)), 1)
                    elif k in ("STFT1", "STFT2", "LTFT1", "LTFT2"):
                        sample[k] = round(4.5 * math.sin(t * 0.4 + (map_val / 30.0)), 2)
                    elif k == "VOLTS":
                        sample[k] = round(14.1 + 0.12 * math.sin(t * 1.4), 2)
                    elif k == "BARO":
                        sample[k] = 100.8
                    else:
                        sample[k] = round(5 * math.sin(t * 0.6) + 10, 2)
                if sample:
                    self.data_ready.emit(t, sample)
                time.sleep(0.1)
            self.status_changed.emit("Disconnected")
            return

        try:
            self._log(f"Opening {self.port} @ {self.baud}...")
            self.status_changed.emit(f"Connecting to {self.port} @ {self.baud}...")
            self.ser = serial.Serial(self.port, self.baud, timeout=0.25, write_timeout=1.5)
            time.sleep(0.4)

            self._send_cmd("ATZ", timeout_s=2.0, log_io=True)
            time.sleep(0.6)
            for init_cmd in ("ATE0", "ATL0", "ATS0", "ATH0", "ATAT1"):
                self._send_cmd(init_cmd, timeout_s=1.0, log_io=True)

            ati = self._send_cmd("ATI", timeout_s=1.5, log_io=True)
            if not any(tag in ati.upper() for tag in ("ELM", "STN", "VLINK", "OBD")):
                self.ser.close()
                self.error_occurred.emit(
                    f"{self.port} opened, but the OBD adapter did not respond to ATI.\n\n"
                    "Most likely cause: this is the Incoming Bluetooth COM port instead of the Outgoing port.\n"
                    "Try the other COM port in the dropdown, or check Windows Bluetooth -> More Bluetooth options -> COM Ports."
                )
                self.status_changed.emit("Disconnected (Wrong COM port / no adapter reply)")
                return

            self.connected_ok.emit(self.port)
            self._send_cmd("ATRV", timeout_s=1.0, log_io=True)
            first_0100 = self._negotiate_protocol()
            self._scan_all_loaded_pids(cached_0100_raw=first_0100)
        except Exception as e:
            self._log(f"ERROR: {e}")
            hint = ""
            if not sys.platform.startswith("win") and ("permission" in str(e).lower() or isinstance(e, PermissionError)):
                hint = "\n\nLinux permission fix: run 'sudo usermod -aG uucp $USER' (Arch) or 'sudo usermod -aG dialout $USER' (Ubuntu/Debian/Mint), then log out and back in."
            self.error_occurred.emit(f"Could not open {self.port}: {e}{hint}")
            self.status_changed.emit("Disconnected")
            return

        while self._running:
            self._handle_one_shot_tasks()

            if self._paused:
                time.sleep(0.1)
                continue

            pids_to_poll = list(self.active_pids)
            if not pids_to_poll:
                time.sleep(0.1)
                continue

            grouped = {}
            for k in pids_to_poll:
                meta = self.pid_registry.get(k)
                if not meta:
                    continue
                hdr = meta.get("hdr", "7DF").upper().strip()
                if not self._is_valid_11bit_header(hdr):
                    continue
                sig = (hdr, meta.get("rax", "").upper().strip(), meta["cmd"].replace(" ", "").upper())
                grouped.setdefault(sig, []).append((k, meta))

            t = time.time() - t0
            sample = {}
            remaining_sigs = sorted(grouped.keys())

            # Optional Multi-PID CAN Fast Polling (batches up to 6 Mode 01 PIDs per request)
            if self.fast_multi_pid and not self._multi_pid_failed:
                m01_sigs = [
                    sig for sig in remaining_sigs
                    if sig[0] == "7DF" and sig[1] == "" and len(sig[2]) == 4 and sig[2].startswith("01") and sig[2][2:4] in MODE01_BYTES
                ]
                if len(m01_sigs) >= 2:
                    done_sigs = set()
                    for i in range(0, len(m01_sigs), 6):
                        if not self._running or self._discovery_requested or self._diff_targets is not None or self._dtc_read_requested or self._dtc_clear_requested or self._readiness_requested or self._freeze_frame_requested or self._mode06_requested:
                            break
                        chunk = m01_sigs[i : i + 6]
                        if len(chunk) < 2:
                            break
                        pid_hexes = [s[2][2:4] for s in chunk]
                        try:
                            batch_res = self._poll_mode01_fast_batch(pid_hexes)
                        except Exception:
                            batch_res = None
                        if batch_res:
                            for sig in chunk:
                                b = batch_res.get(sig[2][2:4])
                                if b:
                                    for k, meta in grouped[sig]:
                                        val = meta["fn"](b)
                                        if val is not None:
                                            sample[k] = round(val, 3)
                                    done_sigs.add(sig)
                        else:
                            self._multi_pid_failed = True
                            self._log(f"[FAST POLL] Multi-PID batch (01{''.join(pid_hexes)}) unsupported by ECU — switching to single-PID polling.")
                            break
                    remaining_sigs = [s for s in remaining_sigs if s not in done_sigs]

            for (hdr, rax, cmd_str) in remaining_sigs:
                if not self._running or self._discovery_requested or self._diff_targets is not None or self._dtc_read_requested or self._dtc_clear_requested or self._readiness_requested or self._freeze_frame_requested or self._mode06_requested:
                    break
                entries = grouped[(hdr, rax, cmd_str)]
                try:
                    self._set_target(hdr, rax, log_io=False)
                    raw = self._send_cmd(cmd_str, timeout_s=0.65, log_io=False)
                    b = self._parse_response(raw, cmd_str)
                    if b:
                        self._miss_counts[(hdr, cmd_str)] = 0
                        for k, meta in entries:
                            val = meta["fn"](b)
                            if val is not None:
                                sample[k] = round(val, 3)
                    else:
                        cnt = self._miss_counts.get((hdr, cmd_str), 0) + 1
                        self._miss_counts[(hdr, cmd_str)] = cnt
                        if cnt == 5:
                            flat = raw.replace("\n", " ").strip() or "timeout"
                            self._log(f"[POLL MISS] {hdr} {cmd_str} -> {flat}")
                except Exception as exc:
                    self._log(f"[POLL ERR] {hdr} {cmd_str}: {exc}")

            if sample:
                self.data_ready.emit(t, sample)

        if self.ser and self.ser.is_open:
            self.ser.close()
        self.status_changed.emit("Disconnected")


# ---------------------------------------------------------------------------
# 2D Map / Heatmap Tab (e.g., RPM x MAP -> Timing Advance / Fuel Trim / Knock)
# ---------------------------------------------------------------------------
class HeatmapTab(QWidget):
    poll_needs_changed = Signal()

    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.x_edges = []
        self.y_edges = []
        self.cells = {}  # (row, col) -> [count, sum_v, min_v, max_v]
        self._last_render = 0.0
        self._building_combos = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Row 1: Presets & Axes
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Preset:"))
        self.preset_combo = QComboBox()
        self.preset_combo.addItems([
            "RPM × MAP → Timing Advance",
            "RPM × MAP → STFT Bank 1",
            "RPM × MAP → LTFT Bank 1",
            "RPM × Load → Timing Advance",
            "Custom Axes",
        ])
        self.preset_combo.currentIndexChanged.connect(self.apply_preset)
        r1.addWidget(self.preset_combo)

        r1.addWidget(QLabel("X (Cols):"))
        self.x_combo = QComboBox()
        self.x_combo.setMinimumWidth(155)
        self.x_combo.currentIndexChanged.connect(self._on_axis_changed)
        r1.addWidget(self.x_combo)

        r1.addWidget(QLabel("Y (Rows):"))
        self.y_combo = QComboBox()
        self.y_combo.setMinimumWidth(155)
        self.y_combo.currentIndexChanged.connect(self._on_axis_changed)
        r1.addWidget(self.y_combo)

        r1.addWidget(QLabel("Z (Cell):"))
        self.z_combo = QComboBox()
        self.z_combo.setMinimumWidth(165)
        self.z_combo.currentIndexChanged.connect(self._on_axis_changed)
        r1.addWidget(self.z_combo)
        r1.addStretch()
        layout.addLayout(r1)

        # Row 2: Aggregation, Poll Toggle, Actions
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Show:"))
        self.agg_combo = QComboBox()
        self.agg_combo.addItems(["Average", "Min", "Max", "Hit Count"])
        self.agg_combo.currentIndexChanged.connect(self.render_table)
        r2.addWidget(self.agg_combo)

        self.poll_cb = QCheckBox("Auto-poll X/Y/Z channels while connected")
        self.poll_cb.setChecked(True)
        self.poll_cb.stateChanged.connect(lambda: self.poll_needs_changed.emit())
        r2.addWidget(self.poll_cb)

        rebuild_btn = QPushButton("Rebuild from Log")
        rebuild_btn.setToolTip("Populate heatmap from all samples currently in memory or loaded CSV")
        rebuild_btn.clicked.connect(self.rebuild_from_history)
        r2.addWidget(rebuild_btn)

        reset_btn = QPushButton("Clear Map")
        reset_btn.clicked.connect(self.clear_map)
        r2.addWidget(reset_btn)

        export_btn = QPushButton("Export Map CSV")
        export_btn.clicked.connect(self.export_map_csv)
        r2.addWidget(export_btn)

        r2.addStretch()
        self.info_lbl = QLabel("0 hits mapped")
        r2.addWidget(self.info_lbl)
        layout.addLayout(r2)

        # Heatmap Grid
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setFont(QFont("Consolas", 9))
        layout.addWidget(self.table, 1)

        self.refresh_channel_lists()
        self.apply_preset(0)

    def refresh_channel_lists(self):
        self._building_combos = True
        prev = (self.x_combo.currentData(), self.y_combo.currentData(), self.z_combo.currentData())

        channels = []
        for k in sorted(self.parent_window.pid_registry.keys(), key=lambda x: self.parent_window.pid_registry[x]["name"].lower()):
            channels.append((k, self.parent_window.get_channel_label(k)))
        for k, lbl in sorted(self.parent_window.log_labels.items()):
            channels.append((k, f"[CSV] {lbl}"))

        for combo, old_key in zip((self.x_combo, self.y_combo, self.z_combo), prev):
            combo.clear()
            for k, lbl in channels:
                combo.addItem(lbl, k)
            if old_key:
                idx = combo.findData(old_key)
                if idx >= 0:
                    combo.setCurrentIndex(idx)

        self._building_combos = False

    def _select_key(self, combo, key):
        idx = combo.findData(key)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def apply_preset(self, idx):
        presets = {
            0: ("RPM", "MAP", "TIMING"),
            1: ("RPM", "MAP", "STFT1"),
            2: ("RPM", "MAP", "LTFT1"),
            3: ("RPM", "LOAD", "TIMING"),
        }
        if idx in presets:
            self._building_combos = True
            xk, yk, zk = presets[idx]
            self._select_key(self.x_combo, xk)
            self._select_key(self.y_combo, yk)
            self._select_key(self.z_combo, zk)
            self._building_combos = False
            self._setup_bins()
            self.rebuild_from_history()
            self.poll_needs_changed.emit()

    def _on_axis_changed(self):
        if self._building_combos:
            return
        self._setup_bins()
        self.rebuild_from_history()
        self.poll_needs_changed.emit()

    def required_pids(self, tab_is_visible):
        if not (tab_is_visible or self.poll_cb.isChecked()):
            return []
        keys = [self.x_combo.currentData(), self.y_combo.currentData(), self.z_combo.currentData()]
        return [k for k in keys if k and k in self.parent_window.pid_registry]

    def _default_bins_for_channel(self, key, is_y=False):
        unit = self.parent_window.get_channel_unit(key).lower()
        name = self.parent_window.get_channel_short_name(key).lower()
        if "rpm" in unit or "rpm" in name:
            return [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 5500, 6000, 6500]
        if "kpa" in unit or "map" in name:
            return [20, 30, 40, 50, 60, 70, 80, 90, 100, 110]
        if "%" in unit or "load" in name or "throttle" in name:
            return [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        if "km/h" in unit:
            return [0, 20, 40, 60, 80, 100, 120, 140, 160]
        if "mph" in unit:
            return [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        if "°c" in unit:
            return [20, 40, 60, 75, 85, 95, 105, 115, 125]
        if "°f" in unit or "temp" in name:
            return [60, 90, 120, 150, 180, 200, 215, 230, 250]

        # Auto-range from recorded data if available
        if key in self.parent_window.series and self.parent_window.series[key][1]:
            vs = self.parent_window.series[key][1]
            lo, hi = min(vs), max(vs)
            if hi > lo:
                steps = 8 if is_y else 10
                span = (hi - lo) / steps
                return [round(lo + i * span, 1) for i in range(steps + 1)]
        return [0, 20, 40, 60, 80, 100]

    def _setup_bins(self):
        xk = self.x_combo.currentData()
        yk = self.y_combo.currentData()
        self.x_edges = self._default_bins_for_channel(xk, is_y=False)
        self.y_edges = self._default_bins_for_channel(yk, is_y=True)
        self.cells.clear()

        ncols = max(1, len(self.x_edges) - 1)
        nrows = max(1, len(self.y_edges) - 1)
        self.table.setRowCount(nrows)
        self.table.setColumnCount(ncols)

        x_unit = self.parent_window.get_channel_unit(xk)
        y_unit = self.parent_window.get_channel_unit(yk)
        self.table.setHorizontalHeaderLabels([f"{self.x_edges[c]}" for c in range(ncols)])
        # Top row = highest MAP/Load (like standard engine tuning tables)
        self.table.setVerticalHeaderLabels(
            [f"{self.y_edges[nrows - 1 - r]} {y_unit}".strip() for r in range(nrows)]
        )
        self.table.setToolTip(f"Columns: {self.parent_window.get_channel_short_name(xk)} ({x_unit}) | Rows: {self.parent_window.get_channel_short_name(yk)} ({y_unit})")
        self.render_table()

    def _find_bin(self, val, edges):
        n = len(edges) - 1
        if n <= 0:
            return 0
        if val <= edges[0]:
            return 0
        if val >= edges[-1]:
            return n - 1
        for i in range(n):
            if edges[i] <= val < edges[i + 1]:
                return i
        return n - 1

    def ingest_sample(self, sample):
        xk = self.x_combo.currentData()
        yk = self.y_combo.currentData()
        zk = self.z_combo.currentData()
        if not (xk in sample and yk in sample and zk in sample):
            return
        xv, yv, zv = sample[xk], sample[yk], sample[zk]
        if any(isinstance(v, float) and math.isnan(v) for v in (xv, yv, zv)):
            return

        col = self._find_bin(xv, self.x_edges)
        raw_row = self._find_bin(yv, self.y_edges)
        row = (len(self.y_edges) - 2) - raw_row  # Invert Y so higher load/MAP is at top

        acc = self.cells.get((row, col))
        if acc is None:
            self.cells[(row, col)] = [1, zv, zv, zv]
        else:
            acc[0] += 1
            acc[1] += zv
            if zv < acc[2]:
                acc[2] = zv
            if zv > acc[3]:
                acc[3] = zv

        now = time.time()
        if now - self._last_render >= 0.25:
            self._last_render = now
            self.render_table()

    def rebuild_from_history(self):
        self.cells.clear()
        for _, sample in self.parent_window.sample_rows:
            xk = self.x_combo.currentData()
            yk = self.y_combo.currentData()
            zk = self.z_combo.currentData()
            if xk in sample and yk in sample and zk in sample:
                xv, yv, zv = sample[xk], sample[yk], sample[zk]
                if any(isinstance(v, float) and math.isnan(v) for v in (xv, yv, zv)):
                    continue
                col = self._find_bin(xv, self.x_edges)
                row = (len(self.y_edges) - 2) - self._find_bin(yv, self.y_edges)
                acc = self.cells.get((row, col))
                if acc is None:
                    self.cells[(row, col)] = [1, zv, zv, zv]
                else:
                    acc[0] += 1
                    acc[1] += zv
                    acc[2] = min(acc[2], zv)
                    acc[3] = max(acc[3], zv)
        self.render_table()

    def clear_map(self):
        self.cells.clear()
        self.render_table()

    def _cell_value(self, acc):
        mode = self.agg_combo.currentText()
        if mode == "Average":
            return acc[1] / acc[0]
        if mode == "Min":
            return acc[2]
        if mode == "Max":
            return acc[3]
        return float(acc[0])

    def _heat_color(self, norm):
        # Smooth blue -> teal -> green -> amber -> red ramp
        norm = max(0.0, min(1.0, norm))
        if norm < 0.5:
            t = norm * 2.0
            r = int(20 + 20 * t)
            g = int(105 + 85 * t)
            b = int(195 - 115 * t)
        else:
            t = (norm - 0.5) * 2.0
            r = int(40 + 185 * t)
            g = int(190 - 135 * t)
            b = int(80 - 45 * t)
        return QColor(r, g, b)

    def render_table(self):
        t = self.parent_window.current_theme()
        vals = [self._cell_value(acc) for acc in self.cells.values()]
        vmin = min(vals) if vals else 0.0
        vmax = max(vals) if vals else 1.0
        span = (vmax - vmin) if vmax > vmin else 1.0
        total_hits = sum(acc[0] for acc in self.cells.values())
        self.info_lbl.setText(f"{total_hits} samples across {len(self.cells)} cells")

        nrows = self.table.rowCount()
        ncols = self.table.columnCount()
        mode = self.agg_combo.currentText()
        for r in range(nrows):
            for c in range(ncols):
                acc = self.cells.get((r, c))
                item = self.table.item(r, c)
                if item is None:
                    item = QTableWidgetItem()
                    item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(r, c, item)
                if acc:
                    v = self._cell_value(acc)
                    txt = f"{int(v)}" if mode == "Hit Count" else f"{v:.1f}\n({acc[0]})"
                    item.setText(txt)
                    bg = self._heat_color((v - vmin) / span)
                    item.setBackground(QBrush(bg))
                    item.setForeground(QBrush(QColor("#ffffff")))
                else:
                    item.setText("")
                    item.setBackground(QBrush(QColor(t["panel"])))
                    item.setForeground(QBrush(QColor(t["muted"])))

    def export_map_csv(self):
        if not self.cells:
            QMessageBox.information(self, "Empty Map", "Collect some live data (or rebuild from a CSV log) before exporting.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export 2D Map CSV", "obd_2d_map.csv", "CSV Files (*.csv)")
        if not path:
            return
        nrows = self.table.rowCount()
        ncols = self.table.columnCount()
        xk = self.parent_window.get_channel_label(self.x_combo.currentData())
        yk = self.parent_window.get_channel_label(self.y_combo.currentData())
        zk = self.parent_window.get_channel_label(self.z_combo.currentData())
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([f"Y={yk} \\ X={xk} (Z={zk}, {self.agg_combo.currentText()})"] + [self.table.horizontalHeaderItem(c).text() for c in range(ncols)])
            for r in range(nrows):
                row_lbl = self.table.verticalHeaderItem(r).text()
                vals = []
                for c in range(ncols):
                    acc = self.cells.get((r, c))
                    vals.append(round(self._cell_value(acc), 2) if acc else "")
                w.writerow([row_lbl] + vals)
        QMessageBox.information(self, "Map Exported", f"Saved 2D heatmap table to:\n{path}")

    def apply_theme(self, t):
        self.table.setStyleSheet(
            f"QTableWidget {{ background: {t['panel']}; color: {t['text']}; gridline-color: {t['border']}; border: 1px solid {t['border']}; }}"
            f"QHeaderView::section {{ background: {t['surface']}; color: {t['text']}; padding: 4px; border: 1px solid {t['border']}; font-weight: bold; }}"
        )
        self.info_lbl.setStyleSheet(f"color: {t['muted']}; font-weight: bold;")
        self.render_table()


# ---------------------------------------------------------------------------
# DTC Reader & Offline Code Library Tab
# ---------------------------------------------------------------------------
class DTCDetailDialog(QDialog):
    def __init__(self, parent_window, code, status, scope, sub, desc, meta=None):
        super().__init__(parent_window)
        self.setWindowTitle(f"DTC Details — {code}")
        self.resize(660, 440)
        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {t['hover']}; }}"
        )

        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        hdr = QFrame()
        hdr.setStyleSheet(f"QFrame {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 6px; }}")
        h_lay = QHBoxLayout(hdr)
        code_lbl = QLabel(code)
        code_lbl.setFont(QFont("Consolas", 18, QFont.Bold))
        code_lbl.setStyleSheet(f"color: {t['readout_text']}; border: none;")
        meta_lbl = QLabel(f"Status: {status} | Scope: {scope} | Subsystem: {sub}")
        meta_lbl.setWordWrap(True)
        meta_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 12px; border: none;")
        h_lay.addWidget(code_lbl)
        h_lay.addSpacing(12)
        h_lay.addWidget(meta_lbl, 1)
        lay.addWidget(hdr)

        sections = [f"DESCRIPTION\n{desc}"]
        if isinstance(meta, dict):
            for label, key in (
                ("EXTENDED DETAILS", "details"),
                ("POSSIBLE CAUSES", "causes"),
                ("SYMPTOMS", "symptoms"),
                ("SYSTEM / NOTES", "notes"),
            ):
                val = (meta.get(key) or "").strip()
                if val and val.lower() != desc.strip().lower():
                    sections.append(f"{label}\n{val}")

        self.txt = QTextEdit()
        self.txt.setReadOnly(True)
        self.txt.setFont(QFont("Segoe UI", 11))
        self.txt.setStyleSheet(
            f"QTextEdit {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 8px; }}"
        )
        self.txt.setPlainText("\n\n".join(sections))
        lay.addWidget(self.txt, 1)

        row = QHBoxLayout()
        copy_btn = QPushButton("Copy Full Details")
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(f"{code} ({status} | {scope} | {sub})\n\n" + self.txt.toPlainText())
        )
        row.addWidget(copy_btn)
        row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        lay.addLayout(row)


class DTCTab(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.dtc_dict = dict(BUILTIN_DTCS)
        self.dtc_meta = {}
        self.last_dtcs = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        self.read_btn = QPushButton("Read DTCs")
        self.read_btn.setObjectName("PrimaryBtn")
        self.read_btn.clicked.connect(self.trigger_read)
        bar.addWidget(self.read_btn)

        self.readiness_btn = QPushButton("Readiness")
        self.readiness_btn.setToolTip("Read MIL status and emissions monitor completion")
        self.readiness_btn.clicked.connect(self.trigger_readiness)
        bar.addWidget(self.readiness_btn)

        self.ff_btn = QPushButton("Freeze Frame")
        self.ff_btn.setToolTip("Read PCM sensor snapshot captured when a fault code triggered")
        self.ff_btn.clicked.connect(self.trigger_freeze_frame)
        bar.addWidget(self.ff_btn)

        self.details_btn = QPushButton("View Details")
        self.details_btn.setToolTip("Open a larger popup with the full description for the selected code")
        self.details_btn.clicked.connect(self.open_selected_dtc_popup)
        bar.addWidget(self.details_btn)

        self.clear_btn = QPushButton("Clear DTCs")
        self.clear_btn.setObjectName("RecordBtn")
        self.clear_btn.clicked.connect(self.trigger_clear)
        bar.addWidget(self.clear_btn)

        import_btn = QPushButton("Import DTC Library")
        import_btn.clicked.connect(self.import_dtc_library)
        bar.addWidget(import_btn)

        bar.addStretch()
        bar.addWidget(QLabel("Lookup:"))
        self.lookup_edit = QLineEdit()
        self.lookup_edit.setPlaceholderText("e.g. P0300")
        self.lookup_edit.setFixedWidth(120)
        self.lookup_edit.returnPressed.connect(self.lookup_code)
        bar.addWidget(self.lookup_edit)

        lookup_btn = QPushButton("Go")
        lookup_btn.clicked.connect(self.lookup_code)
        bar.addWidget(lookup_btn)
        layout.addLayout(bar)

        self.lib_status_lbl = QLabel()
        layout.addWidget(self.lib_status_lbl)

        vsplit = QSplitter(Qt.Vertical)
        layout.addWidget(vsplit, 1)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Code", "Status", "Scope", "Subsystem", "Description"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setWordWrap(True)
        self.table.cellDoubleClicked.connect(lambda r, c: self.open_selected_dtc_popup())
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        vsplit.addWidget(self.table)

        # Bottom sub-tabs: Emissions Readiness & Mode 02 Freeze Frame
        self.sub_tabs = QTabWidget()

        r_widget = QWidget()
        r_lay = QVBoxLayout(r_widget)
        r_lay.setContentsMargins(4, 4, 4, 4)
        self.readiness_summary_lbl = QLabel("Click 'Readiness' while connected to check emissions monitor status.")
        r_lay.addWidget(self.readiness_summary_lbl)
        self.readiness_table = QTableWidget(0, 2)
        self.readiness_table.setHorizontalHeaderLabels(["Emissions Monitor", "Status"])
        self.readiness_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.readiness_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.readiness_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        r_lay.addWidget(self.readiness_table, 1)
        self.sub_tabs.addTab(r_widget, "Emissions Readiness")

        ff_widget = QWidget()
        ff_lay = QVBoxLayout(ff_widget)
        ff_lay.setContentsMargins(4, 4, 4, 4)
        self.ff_summary_lbl = QLabel("Click 'Freeze Frame' while connected to read the snapshot saved when a DTC set.")
        ff_lay.addWidget(self.ff_summary_lbl)
        self.ff_table = QTableWidget(0, 2)
        self.ff_table.setHorizontalHeaderLabels(["Sensor / Parameter", "Recorded Value"])
        self.ff_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.ff_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.ff_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        ff_lay.addWidget(self.ff_table, 1)
        self.sub_tabs.addTab(ff_widget, "Freeze Frame")

        vsplit.addWidget(self.sub_tabs)
        vsplit.setSizes([380, 260])

        self._autoload_libraries()

    def _autoload_libraries(self):
        if os.path.isdir(DTC_LIBS_DIR):
            for fname in sorted(os.listdir(DTC_LIBS_DIR)):
                fpath = os.path.join(DTC_LIBS_DIR, fname)
                try:
                    if fname.lower().endswith(".json"):
                        self._load_dtc_json(fpath)
                    elif fname.lower().endswith(".csv"):
                        self._load_dtc_csv(fpath)
                except Exception:
                    pass
        self._update_lib_label()

    def _update_lib_label(self):
        self.lib_status_lbl.setText(
            f"Loaded DTC definitions: {len(self.dtc_dict):,} codes | "
            "Double-click any row (or click 'View Details') to pop up the full description."
        )

    def _to_text(self, val):
        if isinstance(val, str):
            return val.strip()
        if isinstance(val, dict):
            if "en" in val:
                return self._to_text(val["en"])
            parts = [self._to_text(v) for v in val.values()]
            return "\n".join(p for p in parts if p)
        if isinstance(val, list):
            parts = [f"- {self._to_text(x)}" for x in val if self._to_text(x)]
            return "\n".join(parts)
        return ""

    def _store_dtc_entry(self, code, item):
        code = str(code or "").strip().upper()
        if not re.fullmatch(r"[PCBU][0-9A-F]{4}", code):
            return False
        if isinstance(item, str):
            desc = item.strip()
            if not desc:
                return False
            self.dtc_dict[code] = desc
            return True
        if isinstance(item, dict):
            title = ""
            for k in ("title", "name", "meaning", "desc", "description", "en"):
                if k in item:
                    title = self._to_text(item[k])
                    if title:
                        break
            if not title:
                return False
            self.dtc_dict[code] = title
            meta = {
                "details": self._to_text(item.get("description") or item.get("details") or ""),
                "causes": self._to_text(item.get("causes") or item.get("possible_causes") or ""),
                "symptoms": self._to_text(item.get("symptoms") or ""),
                "notes": self._to_text(item.get("notes") or item.get("system") or ""),
            }
            if any(meta.values()):
                self.dtc_meta[code] = meta
            return True
        return False

    def _load_dtc_json(self, path):
        added = 0
        with open(path, "r", encoding="utf-8-sig") as f:
            doc = json.load(f)
        entries = doc.get("codes", doc) if isinstance(doc, dict) and isinstance(doc.get("codes"), (dict, list)) else doc
        if isinstance(entries, dict):
            for k, v in entries.items():
                if self._store_dtc_entry(k, v):
                    added += 1
        elif isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict):
                    code = item.get("code") or item.get("dtc") or item.get("id")
                    if self._store_dtc_entry(code, item):
                        added += 1
        return added

    def _load_dtc_csv(self, path):
        added = 0
        with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
            for row in csv.reader(f):
                if len(row) >= 2 and self._store_dtc_entry(row[0], row[1]):
                    added += 1
        return added

    def import_dtc_library(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Import DTC Code Library", "", "DTC Libraries (*.json *.csv);;All Files (*)"
        )
        if not paths:
            return
        total = 0
        try:
            os.makedirs(DTC_LIBS_DIR, exist_ok=True)
            for path in paths:
                total += self._load_dtc_json(path) if path.lower().endswith(".json") else self._load_dtc_csv(path)
                dst = os.path.join(DTC_LIBS_DIR, os.path.basename(path))
                if os.path.abspath(path) != os.path.abspath(dst):
                    shutil.copy2(path, dst)
            self._update_lib_label()
            self.display_dtcs(self.last_dtcs)
            QMessageBox.information(self, "DTC Library Imported", f"Imported & saved {total:,} code definitions.")
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"Failed to load DTC library:\n{e}")

    def lookup_code(self):
        code = self.lookup_edit.text().strip().upper()
        if not code:
            return
        self.display_dtcs([{"code": code, "status": "Manual Lookup"}])
        self.table.selectRow(0)
        self.open_selected_dtc_popup()

    def open_selected_dtc_popup(self):
        row = self.table.currentRow()
        if row < 0 and self.table.rowCount() > 0:
            row = 0
        if row < 0:
            QMessageBox.information(self, "No Code Selected", "Read DTCs or look up a code first, then select a row.")
            return
        code_item = self.table.item(row, 0)
        if not code_item or not code_item.text().strip():
            return
        code = code_item.text().strip().upper()
        status = self.table.item(row, 1).text() if self.table.item(row, 1) else ""
        scope = self.table.item(row, 2).text() if self.table.item(row, 2) else ""
        sub = self.table.item(row, 3).text() if self.table.item(row, 3) else ""
        desc = self.table.item(row, 4).text() if self.table.item(row, 4) else ""
        dlg = DTCDetailDialog(self.parent_window, code, status, scope, sub, desc, meta=self.dtc_meta.get(code))
        dlg.exec()

    def trigger_read(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before reading DTCs.")
            return
        self.read_btn.setEnabled(False)
        self.read_btn.setText("Reading...")
        worker.request_dtc_read()

    def trigger_readiness(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before reading Readiness.")
            return
        self.readiness_btn.setEnabled(False)
        self.readiness_btn.setText("Reading...")
        self.sub_tabs.setCurrentIndex(0)
        worker.request_readiness()

    def trigger_freeze_frame(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before reading Freeze Frame.")
            return
        self.ff_btn.setEnabled(False)
        self.ff_btn.setText("Reading...")
        self.sub_tabs.setCurrentIndex(1)
        worker.request_freeze_frame()

    def trigger_clear(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before clearing DTCs.")
            return
        reply = QMessageBox.warning(
            self,
            "Clear Trouble Codes?",
            "This erases stored/pending trouble codes and turns off the Check Engine Light.\n\n"
            "Note: Clearing codes also resets emissions readiness monitors, misfire counters, and freeze-frame data. Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            worker.request_dtc_clear()

    def display_dtcs(self, items):
        self.read_btn.setEnabled(True)
        self.read_btn.setText("Read DTCs")
        self.last_dtcs = list(items)
        self.table.setRowCount(0)

        if not items:
            self.table.setRowCount(1)
            self.table.setItem(0, 4, QTableWidgetItem("No trouble codes found."))
            return

        for idx, entry in enumerate(items):
            code = entry["code"]
            status = entry["status"]
            scope, sub = describe_dtc_structure(code)
            desc = self.dtc_dict.get(
                code,
                f"No exact text in built-in starter set ({scope} — {sub}). Import OBDex or brand JSON for full text.",
            )
            self.table.insertRow(idx)
            for col, val in enumerate((code, status, scope, sub, desc)):
                cell = QTableWidgetItem(val)
                if col == 0:
                    cell.setFont(QFont("Consolas", 10, QFont.Bold))
                self.table.setItem(idx, col, cell)
        self.table.resizeRowsToContents()

    def display_readiness(self, info):
        self.readiness_btn.setEnabled(True)
        self.readiness_btn.setText("Readiness")
        self.readiness_table.setRowCount(0)
        if info.get("error"):
            self.readiness_summary_lbl.setText(info["error"])
            return
        mil_txt = "ON" if info.get("mil") else "OFF"
        self.readiness_summary_lbl.setText(
            f"Check Engine Light (MIL): {mil_txt} | Stored DTC Count: {info.get('dtc_count', 0)} | Type: {info.get('ignition', '')}"
        )
        t = self.parent_window.current_theme()
        for idx, (name, st) in enumerate(info.get("monitors", [])):
            self.readiness_table.insertRow(idx)
            self.readiness_table.setItem(idx, 0, QTableWidgetItem(name))
            c1 = QTableWidgetItem(st)
            c1.setForeground(QBrush(QColor(t["ok_text"] if st == "Ready" else "#f59e0b")))
            c1.setFont(QFont("Consolas", 10, QFont.Bold))
            self.readiness_table.setItem(idx, 1, c1)

    def display_freeze_frame(self, info):
        self.ff_btn.setEnabled(True)
        self.ff_btn.setText("Freeze Frame")
        self.ff_table.setRowCount(0)
        dtc = info.get("dtc")
        if not dtc:
            self.ff_summary_lbl.setText("No Freeze Frame is currently stored in the PCM.")
            return
        desc = self.dtc_dict.get(dtc, "")
        self.ff_summary_lbl.setText(f"Triggering Fault: {dtc}{(' — ' + desc) if desc else ''}")
        for idx, (name, val) in enumerate(info.get("items", [])):
            self.ff_table.insertRow(idx)
            self.ff_table.setItem(idx, 0, QTableWidgetItem(name))
            c1 = QTableWidgetItem(val)
            c1.setFont(QFont("Consolas", 10, QFont.Bold))
            self.ff_table.setItem(idx, 1, c1)

    def apply_theme(self, t):
        self.lib_status_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px;")
        self.readiness_summary_lbl.setStyleSheet(f"color: {t['text']}; font-weight: bold; padding: 2px;")
        self.ff_summary_lbl.setStyleSheet(f"color: {t['text']}; font-weight: bold; padding: 2px;")
        tbl_css = (
            f"QTableWidget {{ background: {t['panel']}; color: {t['text']}; gridline-color: {t['border']}; border: 1px solid {t['border']}; }}"
            f"QHeaderView::section {{ background: {t['surface']}; color: {t['text']}; padding: 5px; border: 1px solid {t['border']}; font-weight: bold; }}"
        )
        self.table.setStyleSheet(tbl_css)
        self.readiness_table.setStyleSheet(tbl_css)
        self.ff_table.setStyleSheet(tbl_css)


class Mode06Tab(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.all_rows = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        bar = QHBoxLayout()
        self.read_btn = QPushButton("Read Monitors")
        self.read_btn.setObjectName("PrimaryBtn")
        self.read_btn.clicked.connect(self.trigger_read)
        bar.addWidget(self.read_btn)

        self.reset_btn = QPushButton("Reset Misfires")
        self.reset_btn.setObjectName("RecordBtn")
        self.reset_btn.setToolTip("Send PCM diagnostic reset to clear stored misfire & monitor counters (also resets DTCs and readiness)")
        self.reset_btn.clicked.connect(self.trigger_reset)
        bar.addWidget(self.reset_btn)

        clear_view_btn = QPushButton("Clear View")
        clear_view_btn.setToolTip("Clear this table locally without resetting the car's PCM")
        clear_view_btn.clicked.connect(lambda: self.clear_results("Table cleared — click 'Read Monitors' for a fresh scan."))
        bar.addWidget(clear_view_btn)

        self.misfire_only_cb = QCheckBox("Misfires Only")
        self.misfire_only_cb.stateChanged.connect(self.render_table)
        bar.addWidget(self.misfire_only_cb)

        self.hide_pass_cb = QCheckBox("Warnings / Fails Only")
        self.hide_pass_cb.stateChanged.connect(self.render_table)
        bar.addWidget(self.hide_pass_cb)

        export_btn = QPushButton("Export CSV")
        export_btn.clicked.connect(self.export_csv)
        bar.addWidget(export_btn)

        bar.addStretch()
        self.summary_lbl = QLabel("Click 'Read Monitors' while connected to check cylinder misfire counts and sensor margins.")
        bar.addWidget(self.summary_lbl)
        lay.addLayout(bar)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["MID", "Monitor", "TID", "Test", "Value", "Min", "Max", "Status"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for col in (0, 2, 4, 5, 6, 7):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)

    def trigger_read(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before reading monitors.")
            return
        self.read_btn.setEnabled(False)
        self.read_btn.setText("Scanning...")
        worker.request_mode06()

    def trigger_reset(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter before resetting monitors.")
            return
        reply = QMessageBox.warning(
            self,
            "Reset Misfires / Monitors?",
            "Standard OBD-II has no command to clear only misfire counters.\n\n"
            "Resetting will send a PCM diagnostic clear, which resets stored misfire/monitor counts along with DTCs, freeze frame, and emissions readiness monitors.\n\n"
            "Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            worker.request_dtc_clear()

    def clear_results(self, msg="Monitor data cleared."):
        self.all_rows.clear()
        self.table.setRowCount(0)
        self.summary_lbl.setText(msg)

    def display_results(self, rows):
        self.read_btn.setEnabled(True)
        self.read_btn.setText("Read Monitors")
        self.all_rows = list(rows)
        fails = sum(1 for r in self.all_rows if r["status"] == "FAIL")
        warns = sum(1 for r in self.all_rows if r["status"].startswith("WARN"))
        self.summary_lbl.setText(f"{len(self.all_rows)} tests | {fails} FAIL | {warns} Misfire Count > 0")
        self.render_table()

    def render_table(self, *_):
        self.table.setRowCount(0)
        misfire_only = self.misfire_only_cb.isChecked()
        hide_pass = self.hide_pass_cb.isChecked()
        t = self.parent_window.current_theme()
        is_dark = self.parent_window.settings.get("theme", "dark") == "dark"

        shown = [
            r for r in self.all_rows
            if (not misfire_only or r["is_misfire"]) and (not hide_pass or r["status"] != "PASS")
        ]
        for idx, r in enumerate(shown):
            self.table.insertRow(idx)
            u = f" {r['unit']}" if r["unit"] else ""
            vals = (r["mid"], r["monitor"], r["tid"], r["test"], f"{r['val']}{u}", f"{r['min']}{u}", f"{r['max']}{u}", r["status"])
            for col, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if col in (0, 2, 4, 5, 6):
                    cell.setFont(QFont("Consolas", 10))
                if r["status"] == "FAIL":
                    cell.setBackground(QBrush(QColor("#450a0a" if is_dark else "#fee2e2")))
                    cell.setForeground(QBrush(QColor("#f87171" if is_dark else "#b91c1c")))
                elif r["status"].startswith("WARN"):
                    cell.setBackground(QBrush(QColor("#451a03" if is_dark else "#fef3c7")))
                    cell.setForeground(QBrush(QColor("#fbbf24" if is_dark else "#b45309")))
                elif col == 7:
                    cell.setForeground(QBrush(QColor(t["ok_text"])))
                    cell.setFont(QFont("Consolas", 10, QFont.Bold))
                self.table.setItem(idx, col, cell)

    def export_csv(self):
        if not self.all_rows:
            QMessageBox.information(self, "No Monitor Data", "Click 'Read Monitors' first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Monitor Results CSV", "misfires_monitors.csv", "CSV Files (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["MID", "Monitor", "TID", "Test", "Value", "Min", "Max", "Unit", "Status"])
            for r in self.all_rows:
                w.writerow([r["mid"], r["monitor"], r["tid"], r["test"], r["val"], r["min"], r["max"], r["unit"], r["status"]])
        QMessageBox.information(self, "Exported", f"Saved monitor results to:\n{path}")

    def apply_theme(self, t):
        self.summary_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px; font-weight: bold;")
        self.table.setStyleSheet(
            f"QTableWidget {{ background: {t['panel']}; color: {t['text']}; gridline-color: {t['border']}; border: 1px solid {t['border']}; }}"
            f"QHeaderView::section {{ background: {t['surface']}; color: {t['text']}; padding: 5px; border: 1px solid {t['border']}; font-weight: bold; }}"
        )
        self.render_table()


# ---------------------------------------------------------------------------
# Discovery Results & Live Byte Diff Dialog
# ---------------------------------------------------------------------------
class DiscoveryDialog(QDialog):
    def __init__(self, parent_window, entries):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.entries = entries
        self.diff_sections = []
        self.setWindowTitle(f"Service 21 Discovery — {len(entries)} Responding Blocks Found")
        self.resize(820, 540)

        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {t['hover']}; }}"
        )

        lay = QVBoxLayout(self)
        self.report_filename = f"{parent_window.current_brand_cfg()['slug']}_discovery.txt"
        tip = QLabel(
            f"All responding Service 21 blocks were saved to {self.report_filename}.\n"
            "Tip: Keep foot firmly on brake while parked, shift Park -> Drive/Reverse (or hold ~2000 RPM), then click 'Compare Live Changes' to pinpoint exact bytes."
        )
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color: {t['muted']}; font-size: 12px;")
        lay.addWidget(tip)

        self.txt = QTextEdit()
        self.txt.setReadOnly(True)
        self.txt.setFont(QFont("Consolas", 10))
        self.txt.setStyleSheet(f"background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']};")
        lay.addWidget(self.txt, 1)

        row = QHBoxLayout()
        self.diff_btn = QPushButton("Compare Live Changes (Diff)")
        self.diff_btn.setStyleSheet("background: #0284c7; color: #ffffff; font-weight: bold;")
        self.diff_btn.clicked.connect(self.trigger_diff)
        row.addWidget(self.diff_btn)

        copy_btn = QPushButton("Copy Full Report")
        copy_btn.clicked.connect(self.copy_report)
        row.addWidget(copy_btn)

        row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        lay.addLayout(row)

        self._render_report()
        self._save_report()

    def _format_report(self):
        lines = [
            f"=== OBD Workbench v{APP_VERSION} Service 21 Discovery ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')}) ===",
            f"Found {len(self.entries)} responding blocks:",
            "",
        ]
        for e in self.entries:
            hex_str = " ".join(f"{x:02X}" for x in e["bytes"])
            tag = f"Mapped: {', '.join(e['known'][:2])}" if e["known"] else "[NEW]"
            lines.append(f"{e['hdr']} ({e['mod']}) | {e['cmd']} | {len(e['bytes']):2d}B | {hex_str:<36} | {tag}")

        for sec in self.diff_sections:
            lines.append("")
            lines.extend(sec)
        return "\n".join(lines)

    def _render_report(self):
        self.txt.setPlainText(self._format_report())
        sb = self.txt.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _save_report(self):
        try:
            out_path = os.path.join(APP_DIR, self.report_filename)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(self._format_report() + "\n")
        except Exception:
            pass

    def trigger_diff(self):
        worker = self.parent_window.worker
        if not worker or not worker.isRunning():
            QMessageBox.warning(self, "Disconnected", "Reconnect to your OBD adapter before running a live diff.")
            return
        self.diff_btn.setEnabled(False)
        self.diff_btn.setText("Reading Snapshot...")
        worker.request_diff(self.entries)

    def apply_diff_results(self, diff_entries):
        self.diff_btn.setEnabled(True)
        self.diff_btn.setText("Compare Live Changes (Diff)")
        ts = datetime.now().strftime("%H:%M:%S")
        sec = [f"--- Live Diff Snapshot @ {ts} (Only Changed Bytes Shown) ---"]
        any_change = False
        for d in diff_entries:
            if d["changed"]:
                any_change = True
                diffs = ", ".join(f"B[{i}]: {d['bytes'][i]:02X}->{d['new_bytes'][i]:02X}" for i in d["changed"])
                tag = f" ({', '.join(d['known'][:1])})" if d["known"] else " [NEW]"
                sec.append(f"{d['hdr']} ({d['mod']}) | {d['cmd']}{tag} | {diffs}")
        if not any_change:
            sec.append("(No bytes changed between baseline and this snapshot.)")
        self.diff_sections.append(sec)
        self._render_report()
        self._save_report()

    def copy_report(self):
        QApplication.clipboard().setText(self.txt.toPlainText())
        QMessageBox.information(self, "Copied", "Discovery report copied to clipboard.")


# ---------------------------------------------------------------------------
# Draggable PID List, Pinned Readouts, Graph Pane, Settings
# ---------------------------------------------------------------------------
class PidListWidget(QListWidget):
    def __init__(self):
        super().__init__()
        self.setDragEnabled(True)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item or not item.data(Qt.UserRole):
            return
        mime = QMimeData()
        mime.setText(item.data(Qt.UserRole))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class PidGroupRowWidget(QWidget):
    def __init__(self, display_name, variants, selected_key, list_widget, list_item, parent_window, group_key):
        super().__init__()
        self.base_name = display_name
        self.list_widget = list_widget
        self.list_item = list_item
        self.parent_window = parent_window
        self.group_key = group_key
        self._drag_start = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 4, 2)
        lay.setSpacing(6)

        self.name_lbl = QLabel(display_name)
        self.name_lbl.setToolTip(f"{display_name} ({len(variants)} variants — pick one from dropdown, then drag row to a graph)")
        lay.addWidget(self.name_lbl, 1)

        self.combo = QComboBox()
        self.combo.setMaximumWidth(138)
        self.combo.setMinimumWidth(105)
        self.combo.view().setMinimumWidth(270)
        for key, short_lbl, full_tip in variants:
            self.combo.addItem(short_lbl, key)
            idx = self.combo.count() - 1
            self.combo.setItemData(idx, full_tip, Qt.ToolTipRole)

        sel_idx = self.combo.findData(selected_key)
        if sel_idx >= 0:
            self.combo.setCurrentIndex(sel_idx)
        self.combo.currentIndexChanged.connect(self._on_variant_changed)
        lay.addWidget(self.combo)

        self._sync_item_state()

    def current_key(self):
        return self.combo.currentData()

    def _on_variant_changed(self, *_):
        key = self.current_key()
        if key:
            self.parent_window.selected_group_variants[self.group_key] = key
        self._sync_item_state()

    def _sync_item_state(self):
        key = self.current_key()
        self.list_item.setData(Qt.UserRole, key)
        is_ok = key in self.parent_window.supported_pids
        t = self.parent_window.current_theme()
        color = t["ok_text"] if is_ok else t["text"]
        self.name_lbl.setText(f"✓ {self.base_name}" if is_ok else self.base_name)
        self.name_lbl.setStyleSheet(f"color: {color}; font-size: 12px; background: transparent; border: none;")
        self.combo.setStyleSheet(
            f"QComboBox {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; "
            f"padding: 2px 5px; border-radius: 4px; font-size: 11px; }}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start = event.pos()
            self.list_widget.setCurrentItem(self.list_item)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and self._drag_start is not None:
            if (event.pos() - self._drag_start).manhattanLength() >= QApplication.startDragDistance():
                self._drag_start = None
                key = self.current_key()
                if key:
                    mime = QMimeData()
                    mime.setText(key)
                    drag = QDrag(self)
                    drag.setMimeData(mime)
                    drag.exec(Qt.CopyAction)
                return
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.parent_window.on_pid_double_click(self.list_item)


class CustomPidMathDialog(QDialog):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.setWindowTitle("Add Custom Math Function or PID")
        self.resize(520, 440)
        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QLabel {{ color: {t['text']}; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
            f"QListWidget {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; }}"
        )

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        m_tab = QWidget()
        m_lay = QVBoxLayout(m_tab)
        m_form = QFormLayout()

        self.m_name = QLineEdit()
        self.m_name.setPlaceholderText("e.g. Oil - Trans Temp Delta")
        m_form.addRow("Channel Name:", self.m_name)

        self.m_unit = QLineEdit()
        self.m_unit.setPlaceholderText("e.g. °F, %, psi")
        m_form.addRow("Unit:", self.m_unit)

        phys_channels = sorted(
            [(k, parent_window.get_channel_label(k)) for k, v in parent_window.pid_registry.items() if not v.get("math")],
            key=lambda x: x[1].lower(),
        )
        self.m_x = QComboBox()
        self.m_y = QComboBox()
        self.m_z = QComboBox()
        self.m_y.addItem("(None)", "")
        self.m_z.addItem("(None)", "")
        for k, lbl in phys_channels:
            self.m_x.addItem(lbl, k)
            self.m_y.addItem(lbl, k)
            self.m_z.addItem(lbl, k)
        m_form.addRow("Variable X:", self.m_x)
        m_form.addRow("Variable Y (opt):", self.m_y)
        m_form.addRow("Variable Z (opt):", self.m_z)

        self.m_expr = QLineEdit("X - Y")
        self.m_expr.setPlaceholderText("Uses X, Y, Z, abs(), min(), max(), sqrt()")
        m_form.addRow("Formula:", self.m_expr)
        m_lay.addLayout(m_form)

        m_btns = QHBoxLayout()
        for preset in ("X - Y", "X + Y", "(X + Y) / 2", "abs(X - Y)"):
            pb = QPushButton(preset)
            pb.clicked.connect(lambda _c=False, p=preset: self.m_expr.setText(p))
            m_btns.addWidget(pb)
        m_lay.addLayout(m_btns)

        add_m_btn = QPushButton("Save Math Function")
        add_m_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        add_m_btn.clicked.connect(self.save_math_channel)
        m_lay.addWidget(add_m_btn)

        m_lay.addWidget(QLabel("Saved Custom Math Functions:"))
        self.m_list = QListWidget()
        self._refresh_math_list()
        m_lay.addWidget(self.m_list, 1)

        del_m_btn = QPushButton("Delete Selected Math Function")
        del_m_btn.clicked.connect(self.delete_math_channel)
        m_lay.addWidget(del_m_btn)
        tabs.addTab(m_tab, "Math Function")

        p_tab = QWidget()
        p_lay = QVBoxLayout(p_tab)
        p_form = QFormLayout()

        self.p_name = QLineEdit()
        self.p_name.setPlaceholderText("e.g. Knock Retard")
        p_form.addRow("Name:", self.p_name)

        self.p_hdr = QLineEdit("7E0")
        p_form.addRow("Header (TX):", self.p_hdr)

        self.p_rax = QLineEdit()
        self.p_rax.setPlaceholderText("Optional, e.g. 7E8 or 7E9")
        p_form.addRow("Response ID (RX):", self.p_rax)

        self.p_cmd = QLineEdit()
        self.p_cmd.setPlaceholderText("e.g. 212D or 2201AE")
        p_form.addRow("Hex Command:", self.p_cmd)

        self.p_formula = QLineEdit("A")
        self.p_formula.setPlaceholderText("Uses A, B, C, D, signed(A)")
        p_form.addRow("Byte Formula:", self.p_formula)

        self.p_unit = QLineEdit()
        self.p_unit.setPlaceholderText("e.g. °, psi, °F")
        p_form.addRow("Unit:", self.p_unit)
        p_lay.addLayout(p_form)

        note = QLabel(f"Saved automatically into the '{parent_window.current_brand_name()}' brand pack.")
        note.setStyleSheet(f"color: {t['muted']}; font-size: 11px;")
        p_lay.addWidget(note)

        add_p_btn = QPushButton("Save Custom PID")
        add_p_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        add_p_btn.clicked.connect(self.save_custom_pid)
        p_lay.addWidget(add_p_btn)
        p_lay.addStretch()
        tabs.addTab(p_tab, "Hardware PID")

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Done")
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        root.addLayout(close_row)

    def _refresh_math_list(self):
        self.m_list.clear()
        for key, d in sorted(self.parent_window.custom_math_defs.items()):
            item = QListWidgetItem(f"{d['name']} ({d.get('unit', '')}) = {d['expr']}")
            item.setData(Qt.UserRole, key)
            self.m_list.addItem(item)

    def save_math_channel(self):
        name = self.m_name.text().strip()
        expr = self.m_expr.text().strip()
        if not name or not expr:
            QMessageBox.warning(self, "Missing Fields", "Enter a channel name and formula.")
            return
        deps_map = {"X": self.m_x.currentData()}
        if self.m_y.currentData():
            deps_map["Y"] = self.m_y.currentData()
        if self.m_z.currentData():
            deps_map["Z"] = self.m_z.currentData()
        try:
            test_vals = {k: 10.0 for k in deps_map}
            make_custom_math_fn(expr)(test_vals)
        except Exception as e:
            QMessageBox.critical(self, "Formula Error", f"Formula could not be evaluated:\n{e}")
            return

        slug = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_") or "CUSTOM"
        key = f"MATH_USR_{slug}"
        self.parent_window.custom_math_defs[key] = {
            "name": name,
            "unit": self.m_unit.text().strip(),
            "expr": expr,
            "deps_map": deps_map,
        }
        self.parent_window._save_custom_math_defs()
        self.parent_window._register_custom_math_pids()
        self.parent_window.populate_pid_list()
        self.parent_window.heatmap_tab.refresh_channel_lists()
        self._refresh_math_list()
        self.m_name.clear()
        QMessageBox.information(self, "Saved", f"Added math function '{name}'. Find it under Filters -> Source: Math Functions.")

    def delete_math_channel(self):
        item = self.m_list.currentItem()
        if not item:
            return
        key = item.data(Qt.UserRole)
        self.parent_window.custom_math_defs.pop(key, None)
        self.parent_window.pid_registry.pop(key, None)
        self.parent_window._save_custom_math_defs()
        self.parent_window.populate_pid_list()
        self.parent_window.heatmap_tab.refresh_channel_lists()
        self._refresh_math_list()

    def save_custom_pid(self):
        name = self.p_name.text().strip()
        cmd = self.p_cmd.text().strip().replace(" ", "").upper()
        hdr = (self.p_hdr.text().strip() or "7E0").upper()
        rax = self.p_rax.text().strip().upper()
        formula = self.p_formula.text().strip() or "A"
        unit = self.p_unit.text().strip()
        if not name or not cmd:
            QMessageBox.warning(self, "Missing Fields", "Enter at least a Name and Hex Command.")
            return
        try:
            make_formula_fn(formula)([10, 20, 30, 40])
        except Exception as e:
            QMessageBox.critical(self, "Formula Error", f"Byte formula failed test evaluation:\n{e}")
            return

        slug = re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_") or cmd
        key = f"CUST_{hdr}_{cmd}_{slug}"
        cat = classify_category(name, hdr)
        self.parent_window.pid_registry[key] = {
            "cat": cat,
            "hdr": hdr,
            "rax": rax,
            "cmd": cmd,
            "name": name,
            "unit": unit,
            "fn": make_formula_fn(formula),
        }
        try:
            bdir = self.parent_window.current_brand_pack_dir()
            os.makedirs(bdir, exist_ok=True)
            csv_path = os.path.join(bdir, "custom_pids.csv")
            exists = os.path.exists(csv_path)
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if not exists:
                    w.writerow(["Key", "Name", "Category", "Header", "Rax", "Command", "Unit", "Formula"])
                w.writerow([key, name, cat, hdr, rax, cmd, unit, formula])
        except Exception as e:
            QMessageBox.warning(self, "Save Warning", f"Added for this session, but could not write CSV:\n{e}")

        self.parent_window.populate_pid_list()
        self.parent_window.heatmap_tab.refresh_channel_lists()
        self.p_name.clear()
        self.p_cmd.clear()
        QMessageBox.information(self, "Saved", f"Added custom PID '{name}' ({hdr} {cmd}).")


class BrandManagerDialog(QDialog):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.setWindowTitle("Add / Manage Brand & Vehicle Presets")
        self.resize(500, 440)
        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QLabel {{ color: {t['text']}; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
            f"QListWidget {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; }}"
        )

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Honda / Acura, Subaru, 2009 Charger 5.7L")
        form.addRow("Preset Name:", self.name_edit)

        self.proto_combo = QComboBox()
        for lbl, cmd in (
            ("Auto Detect (ATSP0)", "ATSP0"),
            ("CAN 11-bit 500k (ATSP6)", "ATSP6"),
            ("CAN 29-bit 500k (ATSP7)", "ATSP7"),
            ("CAN 11-bit 250k (ATSP8)", "ATSP8"),
            ("CAN 29-bit 250k (ATSP9)", "ATSP9"),
        ):
            self.proto_combo.addItem(lbl, cmd)
        form.addRow("CAN Protocol:", self.proto_combo)

        p_row = QHBoxLayout()
        self.p_tx = QLineEdit("7E0")
        self.p_tx.setFixedWidth(70)
        self.p_rx = QLineEdit("7E8")
        self.p_rx.setFixedWidth(70)
        self.p_lbl = QLineEdit("ECM")
        p_row.addWidget(QLabel("TX:"))
        p_row.addWidget(self.p_tx)
        p_row.addWidget(QLabel("RX:"))
        p_row.addWidget(self.p_rx)
        p_row.addWidget(QLabel("Label:"))
        p_row.addWidget(self.p_lbl, 1)
        form.addRow("Primary Module:", p_row)

        s_row = QHBoxLayout()
        self.s_tx = QLineEdit("7E1")
        self.s_tx.setFixedWidth(70)
        self.s_tx.setPlaceholderText("opt")
        self.s_rx = QLineEdit("7E9")
        self.s_rx.setFixedWidth(70)
        self.s_rx.setPlaceholderText("opt")
        self.s_lbl = QLineEdit("TCM")
        s_row.addWidget(QLabel("TX:"))
        s_row.addWidget(self.s_tx)
        s_row.addWidget(QLabel("RX:"))
        s_row.addWidget(self.s_rx)
        s_row.addWidget(QLabel("Label:"))
        s_row.addWidget(self.s_lbl, 1)
        form.addRow("Secondary (opt):", s_row)

        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Optional notes (each preset gets its own pid_packs folder)")
        form.addRow("Notes:", self.note_edit)
        lay.addLayout(form)

        add_btn = QPushButton("Save & Switch to Preset")
        add_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        add_btn.clicked.connect(self.save_brand)
        lay.addWidget(add_btn)

        lay.addWidget(QLabel("Saved Custom Presets:"))
        self.list_w = QListWidget()
        self._refresh_list()
        lay.addWidget(self.list_w, 1)

        row = QHBoxLayout()
        del_btn = QPushButton("Delete Selected Custom Preset")
        del_btn.clicked.connect(self.delete_brand)
        row.addWidget(del_btn)
        row.addStretch()
        close_btn = QPushButton("Done")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        lay.addLayout(row)

    def _refresh_list(self):
        self.list_w.clear()
        for name, cfg in sorted(self.parent_window.custom_brands.items()):
            item = QListWidgetItem(f"{name} ({cfg.get('protocol', 'ATSP0')}) — pid_packs/{cfg.get('slug', '')}/")
            item.setData(Qt.UserRole, name)
            self.list_w.addItem(item)

    def save_brand(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Enter a brand or vehicle preset name.")
            return
        if name in BRAND_PRESETS:
            QMessageBox.warning(self, "Built-In Name", f"'{name}' is a built-in preset. Pick a distinct name (for example '{name} Custom').")
            return
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "custom_brand"
        proto = self.proto_combo.currentData()
        fallback = "ATSP6" if proto == "ATSP0" else "ATSP0"
        modules = []
        ptx = (self.p_tx.text().strip() or "7E0").upper()
        prx = (self.p_rx.text().strip() or "7E8").upper()
        plbl = self.p_lbl.text().strip() or "ECM"
        modules.append([ptx, prx, plbl])
        stx = self.s_tx.text().strip().upper()
        if stx:
            srx = self.s_rx.text().strip().upper()
            slbl = self.s_lbl.text().strip() or "TCM"
            modules.append([stx, srx, slbl])
        note = self.note_edit.text().strip() or f"Custom preset ({proto}). Import OBDb JSON or Custom PIDs CSV while selected."

        cfg = {
            "slug": slug,
            "protocol": proto,
            "fallback": fallback,
            "modules": modules,
            "discover_service": "21",
            "include_root_packs": False,
            "note": note,
        }
        self.parent_window.custom_brands[name] = cfg
        self.parent_window._save_custom_brands()
        self.parent_window.brand_presets[name] = cfg
        try:
            os.makedirs(os.path.join(PID_PACKS_DIR, slug), exist_ok=True)
        except Exception:
            pass
        self.parent_window.rebuild_brand_combo(select_name=name)
        self.parent_window.on_brand_changed(name)
        self._refresh_list()
        self.name_edit.clear()
        self.note_edit.clear()
        QMessageBox.information(self, "Preset Saved", f"Created and selected '{name}'.\nImported PID packs for this preset will be saved in pid_packs/{slug}/.")

    def delete_brand(self):
        item = self.list_w.currentItem()
        if not item:
            return
        name = item.data(Qt.UserRole)
        if name not in self.parent_window.custom_brands:
            return
        del self.parent_window.custom_brands[name]
        self.parent_window.brand_presets.pop(name, None)
        self.parent_window._save_custom_brands()
        next_brand = "Universal OBD-II" if self.parent_window.current_brand_name() == name else self.parent_window.current_brand_name()
        self.parent_window.rebuild_brand_combo(select_name=next_brand)
        self.parent_window.on_brand_changed(next_brand)
        self._refresh_list()


class PinnedReadoutBar(QFrame):
    pins_changed = Signal()

    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.setAcceptDrops(True)
        self.setObjectName("PinnedReadoutBar")
        self.tiles = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 6)
        outer.setSpacing(4)

        self.hint_lbl = QLabel("Pinned Readouts: Drag any PID here to pin a live number (hide anytime in Settings).")
        outer.addWidget(self.hint_lbl)

        self.tiles_host = QWidget()
        self.flow = FlowLayout(self.tiles_host, margin=0, spacing=6)
        outer.addWidget(self.tiles_host)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_pin(event.mimeData().text())
        event.acceptProposedAction()

    def add_pin(self, pid_key):
        if pid_key in self.tiles:
            return
        tile = QFrame()
        tile.setObjectName("ReadoutTile")
        row = QHBoxLayout(tile)
        row.setContentsMargins(8, 4, 6, 4)
        row.setSpacing(6)

        name = self.parent_window.get_channel_short_name(pid_key)
        unit = self.parent_window.get_channel_unit(pid_key)
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet("font-size: 11px; font-weight: bold;")

        val_lbl = QLabel(f"-- {unit}".strip())
        val_lbl.setFont(QFont("Consolas", 11, QFont.Bold))
        val_lbl.setObjectName("ReadoutVal")

        rm_btn = QPushButton("✕")
        rm_btn.setFixedSize(20, 20)
        rm_btn.setStyleSheet("padding: 0px; font-size: 11px; border: none; background: transparent;")
        rm_btn.clicked.connect(lambda: self.remove_pin(pid_key))

        row.addWidget(name_lbl)
        row.addWidget(val_lbl)
        row.addWidget(rm_btn)

        self.tiles[pid_key] = (tile, val_lbl)
        self.flow.addWidget(tile)
        self.hint_lbl.setVisible(False)
        self.apply_theme(self.parent_window.current_theme())
        self.pins_changed.emit()

    def remove_pin(self, pid_key):
        entry = self.tiles.pop(pid_key, None)
        if not entry:
            return
        tile, _ = entry
        tile.setParent(None)
        tile.deleteLater()
        self.hint_lbl.setVisible(len(self.tiles) == 0)
        self.pins_changed.emit()

    def update_values(self, sample):
        for k, (_, val_lbl) in self.tiles.items():
            if k in sample:
                unit = self.parent_window.get_channel_unit(k)
                val_lbl.setText(f"{sample[k]:.1f} {unit}".strip())

    def apply_theme(self, t):
        self.setStyleSheet(
            f"#PinnedReadoutBar {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 6px; }}"
        )
        self.hint_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px;")
        for tile, val_lbl in self.tiles.values():
            tile.setStyleSheet(
                f"#ReadoutTile {{ background: {t['chip_bg']}; border: 1px solid {t['border']}; border-radius: 5px; }}"
                f"QLabel {{ color: {t['text']}; }}"
            )
            val_lbl.setStyleSheet(f"color: {t['readout_text']};")


class GraphPane(QFrame):
    pid_changed = Signal()
    pane_closed = Signal(object)

    def __init__(self, title, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.setAcceptDrops(True)
        self.setObjectName("GraphPane")
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumHeight(240)

        self.pane_title = title
        self.floating_window = None
        self.curves = {}
        self.marker_lines = []
        self._color_idx = 0
        self._last_stats_ts = 0.0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        header = QHBoxLayout()
        self.title_lbl = QLabel(f"{title} — Drag PIDs here (right-click chip for alerts)")
        header.addWidget(self.title_lbl)

        rename_btn = QPushButton("✎")
        rename_btn.setFixedWidth(26)
        rename_btn.setToolTip("Rename this graph")
        rename_btn.clicked.connect(self.rename_pane)
        header.addWidget(rename_btn)
        header.addStretch()

        self.up_btn = QPushButton("▲")
        self.up_btn.setFixedWidth(28)
        self.up_btn.setToolTip("Move this graph up")
        self.up_btn.clicked.connect(lambda: self.parent_window.move_graph_pane(self, -1))
        header.addWidget(self.up_btn)

        self.down_btn = QPushButton("▼")
        self.down_btn.setFixedWidth(28)
        self.down_btn.setToolTip("Move this graph down")
        self.down_btn.clicked.connect(lambda: self.parent_window.move_graph_pane(self, 1))
        header.addWidget(self.down_btn)

        auto_btn = QPushButton("Auto")
        auto_btn.setFixedWidth(52)
        auto_btn.clicked.connect(self.auto_range)
        header.addWidget(auto_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.setFixedWidth(56)
        clear_btn.clicked.connect(self.clear_pids)
        header.addWidget(clear_btn)

        self.popout_btn = QPushButton("↗")
        self.popout_btn.setFixedWidth(30)
        self.popout_btn.setToolTip("Pop out this graph into its own window (close window to re-dock)")
        self.popout_btn.clicked.connect(lambda: self.parent_window.toggle_pane_popout(self))
        self.popout_btn.setVisible(bool(self.parent_window.settings.get("popout_enabled", True)))
        header.addWidget(self.popout_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedWidth(28)
        self.close_btn.clicked.connect(lambda: self.pane_closed.emit(self))
        header.addWidget(self.close_btn)
        layout.addLayout(header)

        self.chips_host = QWidget()
        self.chips_flow = FlowLayout(self.chips_host, margin=0, spacing=5)
        self.chips_host.setVisible(False)
        layout.addWidget(self.chips_host)

        self.plot = LockablePlotWidget(lambda: self.parent_window.graph_unlocked)
        self.pi = self.plot.getPlotItem()
        self.pi.showGrid(x=True, y=True, alpha=0.25)
        self.pi.setLabel("bottom", "Time (s)")

        self.vb2 = pg.ViewBox()
        self.pi.showAxis("right")
        self.pi.scene().addItem(self.vb2)
        self.pi.getAxis("right").linkToView(self.vb2)
        self.vb2.setXLink(self.pi)
        self.vb2.setAcceptedMouseButtons(Qt.NoButton)
        try:
            self.vb2.setAutoVisible(y=True)
            self.vb2.enableAutoRange(axis=pg.ViewBox.YAxis)
        except Exception:
            pass
        self.pi.getAxis("right").setVisible(False)
        self.pi.vb.sigResized.connect(self._update_views)

        # Customizable hover crosshair lines (ignored by auto-range bounds)
        self.crosshair_v = pg.InfiniteLine(angle=90, movable=False)
        self.crosshair_h = pg.InfiniteLine(angle=0, movable=False)
        self.crosshair_v.setVisible(False)
        self.crosshair_h.setVisible(False)
        self.pi.addItem(self.crosshair_v, ignoreBounds=True)
        self.pi.addItem(self.crosshair_h, ignoreBounds=True)

        self._mouse_proxy = pg.SignalProxy(self.plot.scene().sigMouseMoved, rateLimit=45, slot=self._on_mouse_moved)
        self.pi.sigXRangeChanged.connect(lambda *_: self.update_window_stats(force=False))

        layout.addWidget(self.plot, 1)

        self.cursor_lbl = QLabel("")
        self.cursor_lbl.setFont(QFont("Consolas", 9))
        self.cursor_lbl.setVisible(False)
        layout.addWidget(self.cursor_lbl)

        self.stats_lbl = QLabel("")
        self.stats_lbl.setFont(QFont("Consolas", 9))
        self.stats_lbl.setVisible(False)
        layout.addWidget(self.stats_lbl)

        self.apply_theme(self.parent_window.current_theme())

    def _update_views(self):
        self.vb2.setGeometry(self.pi.vb.sceneBoundingRect())
        self.vb2.linkedViewChanged(self.pi.vb, self.vb2.XAxis)

    def apply_lock_state(self):
        self.plot.apply_lock_state()
        self.vb2.setMouseEnabled(x=False, y=False)

    def set_popout_visible(self, enabled):
        self.popout_btn.setVisible(bool(enabled) or (self.floating_window is not None))

    def set_title(self, new_title):
        new_title = (new_title or "").strip() or self.pane_title
        self.pane_title = new_title
        self.title_lbl.setText(f"{new_title} — Drag PIDs here (right-click chip for alerts)")
        if self.floating_window is not None:
            self.floating_window.setWindowTitle(f"OBD Workbench — {new_title}")

    def rename_pane(self):
        name, ok = QInputDialog.getText(self, "Rename Graph", "Graph title:", text=self.pane_title)
        if ok and name.strip():
            self.set_title(name.strip())

    def leaveEvent(self, event):
        self.parent_window.hide_all_crosshairs()
        super().leaveEvent(event)

    def _on_mouse_moved(self, evt):
        if not self.parent_window.settings.get("crosshair_enabled", True):
            return
        pos = evt[0]
        if self.pi.vb.sceneBoundingRect().contains(pos):
            pt = self.pi.vb.mapSceneToView(pos)
            if self.parent_window.settings.get("crosshair_sync", True):
                self.parent_window.broadcast_crosshair(pt.x(), source_pane=self, y_val=pt.y())
            else:
                self.set_crosshair(pt.x(), y_val=pt.y(), is_source=True)
        else:
            self.parent_window.hide_all_crosshairs()

    def set_crosshair(self, x_val, y_val=None, is_source=False):
        s = self.parent_window.settings
        if not s.get("crosshair_enabled", True):
            self.hide_crosshair()
            return
        self.crosshair_v.setPos(x_val)
        self.crosshair_v.setVisible(True)
        show_h = is_source and y_val is not None and s.get("crosshair_h_line", False)
        if show_h:
            self.crosshair_h.setPos(y_val)
        self.crosshair_h.setVisible(show_h)

        if s.get("crosshair_readout", True) and self.curves:
            parts = [f"t={x_val:.2f}s"]
            for k in self.curves:
                ts, vs = self.parent_window.series.get(k, ([], []))
                if ts:
                    idx = bisect.bisect_left(ts, x_val)
                    if idx <= 0:
                        pick = 0
                    elif idx >= len(ts):
                        pick = len(ts) - 1
                    else:
                        pick = idx if abs(ts[idx] - x_val) < abs(x_val - ts[idx - 1]) else idx - 1
                    unit = self.parent_window.get_channel_unit(k)
                    name = self.parent_window.get_channel_short_name(k)
                    parts.append(f"{name}: {vs[pick]:.1f}{(' ' + unit) if unit else ''}")
            self.cursor_lbl.setText(" | ".join(parts))
            self.cursor_lbl.setVisible(True)
        else:
            self.cursor_lbl.setVisible(False)

    def hide_crosshair(self):
        self.crosshair_v.setVisible(False)
        self.crosshair_h.setVisible(False)
        self.cursor_lbl.setVisible(False)

    def update_window_stats(self, force=False):
        show = bool(self.parent_window.settings.get("show_pane_stats", False)) and bool(self.curves)
        if not show:
            self.stats_lbl.setVisible(False)
            return
        now = time.time()
        if not force and (now - self._last_stats_ts) < 0.3:
            return
        self._last_stats_ts = now
        x0, x1 = self.pi.viewRange()[0]
        parts = []
        for k in self.curves:
            ts, vs = self.parent_window.series.get(k, ([], []))
            if not ts:
                continue
            i0 = bisect.bisect_left(ts, x0)
            i1 = bisect.bisect_right(ts, x1)
            seg = [v for v in vs[i0:i1] if not (isinstance(v, float) and math.isnan(v))]
            if seg:
                name = self.parent_window.get_channel_short_name(k)
                parts.append(f"{name}: {min(seg):.1f} / {sum(seg) / len(seg):.1f} / {max(seg):.1f}")
        if parts:
            self.stats_lbl.setText("Window Min/Avg/Max: " + " | ".join(parts))
            self.stats_lbl.setVisible(True)
        else:
            self.stats_lbl.setVisible(False)

    def add_marker(self, t, label):
        line = pg.InfiniteLine(
            pos=t,
            angle=90,
            movable=False,
            pen=pg.mkPen("#f59e0b", width=1.5, style=Qt.DashLine),
            label=label,
            labelOpts={"position": 0.92, "color": "#f59e0b", "fill": (15, 23, 42, 190)},
        )
        self.pi.addItem(line, ignoreBounds=True)
        self.marker_lines.append(line)

    def clear_markers(self):
        for ln in self.marker_lines:
            self.pi.removeItem(ln)
        self.marker_lines.clear()

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_pid(event.mimeData().text())
        event.acceptProposedAction()

    def _pick_default_axis(self, pid_key):
        new_unit = self.parent_window.get_channel_unit(pid_key)
        left_units = {self.parent_window.get_channel_unit(k) for k, e in self.curves.items() if e["axis"] == "L"}
        right_units = {self.parent_window.get_channel_unit(k) for k, e in self.curves.items() if e["axis"] == "R"}

        if not left_units:
            return "L"
        if new_unit in left_units:
            return "L"
        if not right_units or new_unit in right_units:
            return "R"
        return "L"

    def add_pid(self, pid_key, axis=None):
        if pid_key in self.curves:
            return
        color = COLORS[self._color_idx % len(COLORS)]
        self._color_idx += 1
        axis = axis if axis in ("L", "R") else self._pick_default_axis(pid_key)

        curve = pg.PlotDataItem([], [], pen=pg.mkPen(color=color, width=2), connect="finite")
        if axis == "L":
            self.pi.addItem(curve)
        else:
            self.vb2.addItem(curve)

        chip, axis_btn, val_lbl = self._build_chip(pid_key, color, axis)
        self.curves[pid_key] = {
            "item": curve,
            "axis": axis,
            "color": color,
            "chip": chip,
            "axis_btn": axis_btn,
            "val_lbl": val_lbl,
            "alerting": False,
        }
        self.chips_flow.addWidget(chip)
        self.chips_host.setVisible(True)

        self._update_axes_labels()
        self.pid_changed.emit()
        self.parent_window.refresh_pane(self)
        self.update_window_stats(force=True)

    def _build_chip(self, pid_key, color, axis):
        t = self.parent_window.current_theme()
        chip = QFrame()
        chip.setObjectName("ChannelChip")
        chip.setContextMenuPolicy(Qt.CustomContextMenu)
        chip.setToolTip("Right-click to set a Min/Max warning alert for this channel")
        chip.customContextMenuRequested.connect(lambda _p, k=pid_key: self.parent_window.edit_single_alert(k))

        row = QHBoxLayout(chip)
        row.setContentsMargins(6, 2, 4, 2)
        row.setSpacing(5)

        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 12px; border: none;")

        lbl = QLabel(self.parent_window.get_channel_short_name(pid_key))
        lbl.setStyleSheet(f"color: {t['text']}; font-size: 11px; border: none;")

        val_lbl = QLabel("--")
        val_lbl.setFont(QFont("Consolas", 10, QFont.Bold))
        val_lbl.setStyleSheet(f"color: {color}; border: none;")

        axis_btn = QPushButton(axis)
        axis_btn.setFixedSize(22, 18)
        axis_btn.setToolTip("Switch between Left (L) and Right (R) Y-axis")
        axis_btn.clicked.connect(lambda: self.toggle_pid_axis(pid_key))

        rm_btn = QPushButton("✕")
        rm_btn.setFixedSize(18, 18)
        rm_btn.setToolTip("Remove this channel from graph")
        rm_btn.clicked.connect(lambda: self.remove_pid(pid_key))

        row.addWidget(dot)
        row.addWidget(lbl)
        row.addWidget(val_lbl)
        row.addWidget(axis_btn)
        row.addWidget(rm_btn)

        self._style_chip(chip, axis_btn, rm_btn, color, t, alerting=False)
        return chip, axis_btn, val_lbl

    def _style_chip(self, chip, axis_btn, rm_btn, color, t, alerting=False):
        if alerting:
            bg = "#450a0a" if self.parent_window.settings.get("theme", "dark") == "dark" else "#fee2e2"
            chip.setStyleSheet(f"#ChannelChip {{ background: {bg}; border: 2px solid #ef4444; border-radius: 10px; }}")
        else:
            chip.setStyleSheet(f"#ChannelChip {{ background: {t['chip_bg']}; border: 1px solid {color}; border-radius: 10px; }}")
        axis_btn.setStyleSheet(
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; "
            f"border-radius: 4px; font-size: 10px; font-weight: bold; padding: 0px; }}"
            f"QPushButton:hover {{ background: {t['accent']}; color: #ffffff; }}"
        )
        rm_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {t['muted']}; border: none; font-size: 11px; padding: 0px; }}"
            f"QPushButton:hover {{ color: #ef4444; font-weight: bold; }}"
        )

    def update_chip_alert(self, pid_key, val):
        entry = self.curves.get(pid_key)
        if not entry:
            return
        s = self.parent_window.settings
        rule = (s.get("alerts") or {}).get(pid_key) if s.get("alerts_enabled", True) else None
        tripped = False
        if rule and val is not None and not (isinstance(val, float) and math.isnan(val)):
            if rule.get("min") is not None and val < float(rule["min"]):
                tripped = True
            if rule.get("max") is not None and val > float(rule["max"]):
                tripped = True

        unit = self.parent_window.get_channel_unit(pid_key)
        prefix = "⚠ " if tripped else ""
        if val is not None:
            entry["val_lbl"].setText(f"{prefix}{val:.1f}{(' ' + unit) if unit else ''}")
        if tripped != entry.get("alerting", False):
            entry["alerting"] = tripped
            t = self.parent_window.current_theme()
            btns = entry["chip"].findChildren(QPushButton)
            if len(btns) >= 2:
                self._style_chip(entry["chip"], btns[0], btns[1], entry["color"], t, alerting=tripped)
            entry["val_lbl"].setStyleSheet(f"color: {'#ef4444' if tripped else entry['color']}; border: none;")

    def toggle_pid_axis(self, pid_key):
        entry = self.curves.get(pid_key)
        if not entry:
            return
        curve = entry["item"]
        if entry["axis"] == "L":
            self.pi.removeItem(curve)
            self.vb2.addItem(curve)
            entry["axis"] = "R"
        else:
            self.vb2.removeItem(curve)
            self.pi.addItem(curve)
            entry["axis"] = "L"
        entry["axis_btn"].setText(entry["axis"])
        self._update_axes_labels()
        self.auto_range()

    def remove_pid(self, pid_key):
        entry = self.curves.pop(pid_key, None)
        if not entry:
            return
        if entry["axis"] == "L":
            self.pi.removeItem(entry["item"])
        else:
            self.vb2.removeItem(entry["item"])
        entry["chip"].setParent(None)
        entry["chip"].deleteLater()
        self.chips_host.setVisible(len(self.curves) > 0)
        self._update_axes_labels()
        self.update_window_stats(force=True)
        self.pid_changed.emit()

    def clear_pids(self):
        for k in list(self.curves.keys()):
            self.remove_pid(k)

    def auto_range(self):
        self.pi.enableAutoRange()
        try:
            self.vb2.enableAutoRange(axis=pg.ViewBox.YAxis)
        except Exception:
            pass

    def _update_axes_labels(self):
        left_units = sorted({self.parent_window.get_channel_unit(k) or k for k, e in self.curves.items() if e["axis"] == "L"})
        right_units = sorted({self.parent_window.get_channel_unit(k) or k for k, e in self.curves.items() if e["axis"] == "R"})

        self.pi.setLabel("left", " / ".join(left_units) if left_units else "")
        has_right = len(right_units) > 0
        self.pi.getAxis("right").setVisible(has_right)
        self.pi.setLabel("right", " / ".join(right_units) if has_right else "")
        if has_right:
            self._update_views()

    def apply_theme(self, t):
        self.setStyleSheet(
            f"#GraphPane {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 6px; }}"
        )
        self.title_lbl.setStyleSheet(f"color: {t['muted']}; font-weight: bold;")
        self.cursor_lbl.setStyleSheet(f"color: {t['readout_text']}; padding: 2px 4px;")
        self.stats_lbl.setStyleSheet(f"color: {t['muted']}; padding: 2px 4px;")
        pen = pg.mkPen(t["muted"], width=1, style=Qt.DashLine)
        self.crosshair_v.setPen(pen)
        self.crosshair_h.setPen(pen)
        self.plot.setBackground(t["plot_bg"])
        for ax_name in ("bottom", "left", "right"):
            ax = self.pi.getAxis(ax_name)
            ax.setPen(t["axis"])
            ax.setTextPen(t["axis"])

        for k, entry in self.curves.items():
            chip = entry["chip"]
            for child in chip.findChildren(QLabel):
                if child is not entry["val_lbl"] and child.text() != "●":
                    child.setStyleSheet(f"color: {t['text']}; font-size: 11px; border: none;")
            btns = chip.findChildren(QPushButton)
            if len(btns) >= 2:
                self._style_chip(chip, btns[0], btns[1], entry["color"], t, alerting=entry.get("alerting", False))


class AlertDialog(QDialog):
    def __init__(self, parent_window, preselect_key=None):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.alerts = {k: dict(v) for k, v in (parent_window.settings.get("alerts") or {}).items()}
        self.setWindowTitle("Threshold Warning Alerts")
        self.resize(540, 380)
        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QLabel {{ color: {t['text']}; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 10px; border-radius: 4px; }}"
            f"QTableWidget {{ background: {t['panel']}; color: {t['text']}; gridline-color: {t['border']}; border: 1px solid {t['border']}; }}"
            f"QHeaderView::section {{ background: {t['surface']}; color: {t['text']}; padding: 4px; border: 1px solid {t['border']}; }}"
        )

        lay = QVBoxLayout(self)
        add_row = QHBoxLayout()
        self.pid_combo = QComboBox()
        for k in sorted(parent_window.pid_registry.keys(), key=lambda x: parent_window.pid_registry[x]["name"].lower()):
            self.pid_combo.addItem(parent_window.get_channel_label(k), k)
        add_row.addWidget(self.pid_combo, 2)

        self.min_edit = QLineEdit()
        self.min_edit.setPlaceholderText("Min (opt)")
        self.min_edit.setFixedWidth(85)
        add_row.addWidget(self.min_edit)

        self.max_edit = QLineEdit()
        self.max_edit.setPlaceholderText("Max (opt)")
        self.max_edit.setFixedWidth(85)
        add_row.addWidget(self.max_edit)

        set_btn = QPushButton("Set")
        set_btn.clicked.connect(self.add_or_update)
        add_row.addWidget(set_btn)
        lay.addLayout(add_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Channel", "Min Alert (<)", "Max Alert (>)"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        lay.addWidget(self.table, 1)

        btns = QHBoxLayout()
        rm_btn = QPushButton("Remove Selected")
        rm_btn.clicked.connect(self.remove_selected)
        btns.addWidget(rm_btn)
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save Alerts")
        save_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        save_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        lay.addLayout(btns)

        self._refresh_table()
        if preselect_key:
            idx = self.pid_combo.findData(preselect_key)
            if idx >= 0:
                self.pid_combo.setCurrentIndex(idx)
            cur = self.alerts.get(preselect_key) or {}
            if cur.get("min") is not None:
                self.min_edit.setText(str(cur["min"]))
            if cur.get("max") is not None:
                self.max_edit.setText(str(cur["max"]))

    def _refresh_table(self):
        self.table.setRowCount(0)
        for r, (k, rule) in enumerate(sorted(self.alerts.items())):
            self.table.insertRow(r)
            c0 = QTableWidgetItem(self.parent_window.get_channel_label(k))
            c0.setData(Qt.UserRole, k)
            c1 = QTableWidgetItem("" if rule.get("min") is None else str(rule["min"]))
            c2 = QTableWidgetItem("" if rule.get("max") is None else str(rule["max"]))
            self.table.setItem(r, 0, c0)
            self.table.setItem(r, 1, c1)
            self.table.setItem(r, 2, c2)

    def add_or_update(self):
        key = self.pid_combo.currentData()
        rule = {}
        try:
            if self.min_edit.text().strip():
                rule["min"] = float(self.min_edit.text().strip())
            if self.max_edit.text().strip():
                rule["max"] = float(self.max_edit.text().strip())
        except ValueError:
            QMessageBox.warning(self, "Invalid Number", "Enter valid numbers for Min / Max thresholds.")
            return
        if not rule:
            self.alerts.pop(key, None)
        else:
            self.alerts[key] = rule
        self._refresh_table()

    def remove_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        key = self.table.item(row, 0).data(Qt.UserRole)
        self.alerts.pop(key, None)
        self._refresh_table()


class SettingsDialog(QDialog):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.setWindowTitle("OBD Workbench Settings")
        self.setFixedWidth(450)
        t = parent_window.current_theme()
        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QLabel, QCheckBox {{ color: {t['text']}; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
        )

        s = parent_window.settings
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark Mode", "dark")
        self.theme_combo.addItem("Light Mode", "light")
        self.theme_combo.setCurrentIndex(0 if s.get("theme", "dark") == "dark" else 1)
        form.addRow("Appearance:", self.theme_combo)

        self.units_combo = QComboBox()
        self.units_combo.addItem("Imperial (°F, mph, psi)", "imperial")
        self.units_combo.addItem("Metric (°C, km/h, kPa)", "metric")
        self.units_combo.setCurrentIndex(0 if s.get("unit_system", "imperial") == "imperial" else 1)
        form.addRow("Units:", self.units_combo)

        self.display_combo = QComboBox()
        self.display_combo.addItem("Normal Window", "normal")
        self.display_combo.addItem("Borderless Windowed (Shift+F11)", "borderless")
        self.display_combo.addItem("Fullscreen (F11)", "fullscreen")
        dm = s.get("display_mode", "normal")
        self.display_combo.setCurrentIndex({"normal": 0, "borderless": 1, "fullscreen": 2}.get(dm, 0))
        form.addRow("Display Mode:", self.display_combo)

        self.port_edit = QLineEdit(s.get("default_port", "AUTO"))
        self.port_edit.setPlaceholderText("AUTO, COM5, /dev/ttyUSB0, or /dev/rfcomm0")
        form.addRow("Default COM Port:", self.port_edit)

        self.auto_port_cb = QCheckBox("Auto-select default / Bluetooth Outgoing port")
        self.auto_port_cb.setChecked(bool(s.get("auto_select_port", True)))
        form.addRow("", self.auto_port_cb)

        self.readout_cb = QCheckBox("Show Pinned Readout Bar above graphs")
        self.readout_cb.setChecked(bool(s.get("show_readout_bar", False)))
        form.addRow("", self.readout_cb)

        self.crosshair_cb = QCheckBox("Enable hover crosshair on graphs")
        self.crosshair_cb.setChecked(bool(s.get("crosshair_enabled", True)))
        form.addRow("Graphing:", self.crosshair_cb)

        self.crosshair_sync_cb = QCheckBox("Sync crosshair timestamp across all panes")
        self.crosshair_sync_cb.setChecked(bool(s.get("crosshair_sync", True)))
        form.addRow("", self.crosshair_sync_cb)

        self.crosshair_h_cb = QCheckBox("Show horizontal crosshair hairline")
        self.crosshair_h_cb.setChecked(bool(s.get("crosshair_h_line", False)))
        form.addRow("", self.crosshair_h_cb)

        self.crosshair_readout_cb = QCheckBox("Show live cursor values under graph")
        self.crosshair_readout_cb.setChecked(bool(s.get("crosshair_readout", True)))
        form.addRow("", self.crosshair_readout_cb)

        self.stats_cb = QCheckBox("Show visible-window Min / Avg / Max stats")
        self.stats_cb.setChecked(bool(s.get("show_pane_stats", False)))
        form.addRow("", self.stats_cb)

        self.alerts_cb = QCheckBox("Highlight chips on Min/Max threshold alerts")
        self.alerts_cb.setChecked(bool(s.get("alerts_enabled", True)))
        form.addRow("", self.alerts_cb)

        self.popout_cb = QCheckBox("Enable Pop-Out buttons on graphs and tabs")
        self.popout_cb.setChecked(bool(s.get("popout_enabled", True)))
        form.addRow("Windows:", self.popout_cb)

        self.welcome_cb = QCheckBox("Show README / Setup Guide on startup")
        self.welcome_cb.setChecked(bool(s.get("show_welcome_on_startup", True)))
        form.addRow("", self.welcome_cb)

        self.fast_poll_cb = QCheckBox("Multi-PID CAN Fast Polling (auto-fallback if unsupported)")
        self.fast_poll_cb.setChecked(bool(s.get("fast_multi_pid", True)))
        form.addRow("Polling:", self.fast_poll_cb)

        self.dev_tools_cb = QCheckBox("Enable Developer Tools (Demo Sim & Clipboard Patcher)")
        self.dev_tools_cb.setChecked(bool(s.get("developer_tools", False)))
        form.addRow("Advanced:", self.dev_tools_cb)

        layout.addLayout(form)

        note = QLabel("Shortcuts: Hold Shift = Pan/Zoom | Space = Marker | Ctrl+B = Sidebar | F11 = Fullscreen")
        note.setStyleSheet(f"color: {t['muted']}; font-size: 11px; padding-top: 6px;")
        layout.addWidget(note)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save & Apply")
        save_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        save_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def get_values(self):
        port_txt = normalize_port_name(self.port_edit.text())
        return {
            "theme": self.theme_combo.currentData(),
            "unit_system": self.units_combo.currentData(),
            "display_mode": self.display_combo.currentData(),
            "show_readout_bar": self.readout_cb.isChecked(),
            "default_port": port_txt or "AUTO",
            "auto_select_port": self.auto_port_cb.isChecked(),
            "crosshair_enabled": self.crosshair_cb.isChecked(),
            "crosshair_sync": self.crosshair_sync_cb.isChecked(),
            "crosshair_h_line": self.crosshair_h_cb.isChecked(),
            "crosshair_readout": self.crosshair_readout_cb.isChecked(),
            "show_pane_stats": self.stats_cb.isChecked(),
            "alerts_enabled": self.alerts_cb.isChecked(),
            "popout_enabled": self.popout_cb.isChecked(),
            "show_welcome_on_startup": self.welcome_cb.isChecked(),
            "fast_multi_pid": self.fast_poll_cb.isChecked(),
            "developer_tools": self.dev_tools_cb.isChecked(),
        }


class WelcomeReadmeDialog(QDialog):
    @staticmethod
    def build_plain_text():
        return (
            f"OBD Workbench v{APP_VERSION} — README & Setup Guide\n"
            "====================================\n\n"
            "DISCLAIMER (VIBE-CODED SOFTWARE):\n"
            "This app was vibe-coded (AI-assisted) and is provided as-is with no warranty. "
            "Use it at your own risk. It is designed for read-only OBD-II logging, 2D heatmaps, "
            "and standard diagnostics (plus confirmation-gated trouble-code clears). It cannot "
            "reflash or tune ECUs. Never operate this software while driving—only adjust graphs "
            "or run scans while parked or with a passenger.\n\n"
            "REUSE & CREDIT:\n"
            "Anyone is free to use, modify, or build on this software as a base for their own "
            f"projects, provided you credit the original post: {PROJECT_POST_URL}\n\n"
            "1. QUICK START\n"
            "- Plug in a compatible ELM327 / STN / vLinker / OBDLink adapter (Bluetooth or USB) and turn the key to RUN (or idle).\n"
            "- Click Auto-Find in the top bar to automatically detect your adapter's COM port and baud rate (or pick the Bluetooth Outgoing port manually).\n"
            "- Choose (or add with +) your Brand preset and click Connect OBD. Switch Imperial/Metric anytime in Settings.\n"
            "- Drag PIDs onto graphs, use ▲/▼ to reorder, ✎ to rename, L/R chips for dual Y-axes, Window (All/30s/60s/5m) for rolling view, Hold Shift to pan/zoom, and Space to drop event markers.\n\n"
            "2. RECOMMENDED COMPATIBLE ADAPTERS\n"
            "STN-based adapters provide fast, reliable CAN polling and full Mode 06 / enhanced PID support:\n"
            "- Vgate vLinker MC / MC+ (Bluetooth) — fast wireless option for Windows & mobile.\n"
            "- Vgate vLinker FS (USB) — wired USB with zero Bluetooth COM port setup.\n"
            "- OBDLink EX (USB) / OBDLink MX+ (Bluetooth) — fast, reliable third-party-friendly adapters.\n"
            "Note: Avoid cheap generic ELM327 v2.1 clones; they frequently drop frames or fail Mode 06 / multi-PID polling.\n"
            f"Verified adapter links & updates: {PROJECT_POST_URL}\n\n"
            "3. WHERE TO GET ENHANCED VEHICLE PID PACKS (JSON)\n"
            "Standard OBD-II sensors work out of the box. Manufacturer PID packs are not bundled—download free community JSONs directly:\n"
            "- OBDb Vehicle Browser: https://pelican.clutch.engineering/cars\n"
            "- OBDb GitHub Repos: https://github.com/OBDb (open your vehicle -> signalsets/v3/default.json -> Raw -> Ctrl+S)\n"
            "How to import: Select your Brand -> File -> Import OBDb JSON... (auto-saved to pid_packs/<brand>/).\n\n"
            "4. WHERE TO GET OFFLINE DTC CODE LIBRARIES (9,500+ CODES)\n"
            "- Generic OBD-II Codes (OBDex, CC0 public domain):\n"
            "  Direct JSON: https://foerbsnavi.github.io/OBDex/generic.min.json (open -> Ctrl+S)\n"
            "  Project page: https://foerbsnavi.github.io/OBDex/\n"
            "- Manufacturer-Specific Codes (P1xxx / B1xxx / C1xxx / U1xxx):\n"
            "  GitHub repo: https://github.com/Automotive-9/dtc-codes (pick your make's JSON -> Raw -> Ctrl+S)\n"
            "How to import: Open DTC Reader -> click Import DTC Library -> select your JSON/CSV file(s).\n"
        )

    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.setWindowTitle(f"OBD Workbench v{APP_VERSION} — README & Setup Guide")
        self.resize(800, 650)
        t = parent_window.current_theme()
        is_dark = parent_window.settings.get("theme", "dark") == "dark"
        warn_bg = "#3b1d0a" if is_dark else "#fffbeb"
        warn_bd = "#d97706" if is_dark else "#f59e0b"
        info_bg = "#0c2438" if is_dark else "#eff6ff"
        info_bd = "#0284c7" if is_dark else "#3b82f6"
        link_col = "#38bdf8" if is_dark else "#0284c7"

        self.setStyleSheet(
            f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QCheckBox {{ color: {t['text']}; font-size: 12px; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 12px; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {t['hover']}; }}"
        )

        lay = QVBoxLayout(self)
        lay.setSpacing(8)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setStyleSheet(
            f"QTextBrowser {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 10px; }}"
        )

        post_html = (
            f"<a href='{PROJECT_POST_URL}'>{PROJECT_POST_URL}</a>"
            if PROJECT_POST_URL.startswith("http")
            else f"<code>{PROJECT_POST_URL}</code>"
        )

        html_tpl = (
            "<style>"
            "body { font-family: 'Segoe UI', sans-serif; font-size: 13px; color: __TEXT__; line-height: 1.45; }"
            "h2 { margin: 4px 0 8px 0; color: __TEXT__; }"
            "h3 { margin: 14px 0 6px 0; color: __LINK__; }"
            "a { color: __LINK__; text-decoration: none; font-weight: bold; }"
            "ul, ol { margin-top: 4px; margin-bottom: 8px; padding-left: 22px; }"
            "li { margin-bottom: 4px; }"
            "code { font-family: Consolas, monospace; background: __SURF__; padding: 1px 4px; border-radius: 3px; }"
            ".box { background: __WBG__; border: 1px solid __WBD__; border-radius: 6px; padding: 10px; margin: 8px 0 10px 0; }"
            ".credit { background: __IBG__; border: 1px solid __IBD__; border-radius: 6px; padding: 9px; margin: 6px 0 12px 0; }"
            "</style>"
            "<h2>OBD Workbench v__VER__ — README &amp; Setup Guide</h2>"
            "<div class='box'>"
            "<b>Disclaimer (Vibe-Coded / AI-Assisted Software):</b> This application was vibe-coded and is provided "
            "<b>as-is with no warranty</b>—use at your own risk. It is built for read-only OBD-II logging, 2D heatmaps, "
            "and standard diagnostics (plus confirmation-gated trouble-code resets). It cannot reflash or tune ECUs. "
            "<b>Never operate this app while driving</b>—connect, scan, and configure graphs while parked or with a passenger."
            "</div>"
            "<div class='credit'>"
            "<b>Free to Use &amp; Remix:</b> Anyone is welcome to use, modify, or build on this software as a base for "
            "their own projects—please credit the original post: __POST__"
            "</div>"
            "<h3>1. Quick Start</h3>"
            "<ol>"
            "<li>Plug in a compatible <b>ELM327 / STN / vLinker / OBDLink</b> adapter (Bluetooth or USB) and turn the ignition to <b>RUN</b> or idle the engine.</li>"
            "<li>Click <b>Auto-Find</b> in the top bar to scan COM ports (<code>115200</code> &amp; <code>38400</code>) automatically, or pick your Bluetooth <b>Outgoing</b> COM port manually.</li>"
            "<li>Pick (or add with <b>+</b>) your <b>Brand</b> preset and click <b>Connect OBD</b>. Switch <b>Imperial / Metric</b> units anytime in <code>⚙ &rarr; Settings</code>.</li>"
            "<li>Drag PIDs onto graphs. Use <b>▲ / ▼</b> to reorder, <b>✎</b> to rename, <b>L / R</b> chips for dual Y-axes, <b>Window</b> (<code>All / 30s / 60s / 5m</code>) for live scrolling, <b>Hold Shift</b> to pan/zoom, and <b>Space</b> to drop event markers.</li>"
            "</ol>"
            "<h3>2. Recommended Compatible Adapters</h3>"
            "<p>STN-based adapters deliver the fastest polling rates and reliable Mode 06 / enhanced PID support:</p>"
            "<ul>"
            "<li><b>Vgate vLinker MC / MC+ (Bluetooth):</b> Fast wireless option widely supported by OBD apps.</li>"
            "<li><b>Vgate vLinker FS (USB):</b> Wired USB option with zero Bluetooth COM port pairing headaches.</li>"
            "<li><b>OBDLink EX (USB) / OBDLink MX+ (Bluetooth):</b> Fast, rock-solid STN adapters with open third-party app support.</li>"
            "</ul>"
            "<p style='color: __MUTED__; font-size: 12px;'><i>Tip:</i> Avoid ultra-cheap generic ELM327 v2.1 clones—they often drop packets or reject Mode 06 and multi-PID requests. Links to verified adapters are posted on the project page: __POST__</p>"
            "<h3>3. Downloading Enhanced Vehicle PID Packs (JSON)</h3>"
            "<p>Standard OBD-II Mode 01 sensors work out of the box. Brand-specific PID files are not bundled—download free community JSON packs directly:</p>"
            "<ul>"
            "<li><b>OBDb Vehicle Browser:</b> <a href='https://pelican.clutch.engineering/cars'>https://pelican.clutch.engineering/cars</a> — pick your make/model and download its JSON.</li>"
            "<li><b>OBDb GitHub Repositories:</b> <a href='https://github.com/OBDb'>https://github.com/OBDb</a> — open your vehicle repo &rarr; <code>signalsets/v3/default.json</code> &rarr; click <b>Raw</b> &rarr; press <code>Ctrl+S</code>.</li>"
            "</ul>"
            "<p><b>How to import:</b> Select your <b>Brand</b> in the top bar &rarr; click <code>File &rarr; Import OBDb JSON...</code> (or <code>Load Custom PIDs CSV...</code>). Files are saved in <code>pid_packs/&lt;brand&gt;/</code> automatically.</p>"
            "<h3>4. Downloading Offline DTC Code Libraries (9,500+ Codes)</h3>"
            "<ul>"
            "<li><b>Generic OBD-II Codes (OBDex — CC0 Public Domain):</b><br>"
            "Direct JSON: <a href='https://foerbsnavi.github.io/OBDex/generic.min.json'>https://foerbsnavi.github.io/OBDex/generic.min.json</a> (open in browser &rarr; <code>Ctrl+S</code>)<br>"
            "All bundles: <a href='https://foerbsnavi.github.io/OBDex/'>https://foerbsnavi.github.io/OBDex/</a></li>"
            "<li><b>Manufacturer-Specific Codes (P1xxx / B1xxx / C1xxx / U1xxx):</b><br>"
            "GitHub Repo: <a href='https://github.com/Automotive-9/dtc-codes'>https://github.com/Automotive-9/dtc-codes</a> — open your brand's JSON (e.g. <code>Chrysler.json</code>, <code>BMW.json</code>, <code>Ford.json</code>, <code>GM.json</code>) &rarr; click <b>Raw</b> &rarr; <code>Ctrl+S</code>.</li>"
            "</ul>"
            "<p><b>How to import:</b> Open <b>DTC Reader</b> &rarr; click <b>Import DTC Library</b> &rarr; select the downloaded JSON/CSV file(s).</p>"
            "<p style='color: __MUTED__; font-size: 11px;'>Reopen this guide anytime from <code>⚙ &rarr; 📖 README &amp; Setup Guide...</code>. Testing/dev tools (Demo Sim &amp; Clipboard Patcher) can be enabled in <code>⚙ &rarr; Settings</code>.</p>"
        )
        html = (
            html_tpl.replace("__TEXT__", t["text"])
            .replace("__MUTED__", t["muted"])
            .replace("__SURF__", t["surface"])
            .replace("__LINK__", link_col)
            .replace("__WBG__", warn_bg)
            .replace("__WBD__", warn_bd)
            .replace("__IBG__", info_bg)
            .replace("__IBD__", info_bd)
            .replace("__POST__", post_html)
            .replace("__VER__", APP_VERSION)
        )
        browser.setHtml(html)
        lay.addWidget(browser, 1)

        bottom = QHBoxLayout()
        self.show_startup_cb = QCheckBox("Show this README / Setup Guide on startup")
        self.show_startup_cb.setChecked(bool(parent_window.settings.get("show_welcome_on_startup", True)))
        self.show_startup_cb.stateChanged.connect(self._on_toggle_startup)
        bottom.addWidget(self.show_startup_cb)
        bottom.addStretch()

        copy_btn = QPushButton("Copy README Text")
        copy_btn.setToolTip("Copy plain-text README & links to clipboard")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.build_plain_text()))
        bottom.addWidget(copy_btn)

        close_btn = QPushButton("Got It")
        close_btn.setStyleSheet(f"background: {t['accent']}; color: #ffffff; font-weight: bold;")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        lay.addLayout(bottom)

    def _on_toggle_startup(self, *_):
        self.parent_window.settings["show_welcome_on_startup"] = self.show_startup_cb.isChecked()
        self.parent_window._save_settings()


class FloatingDockWindow(QMainWindow):
    def __init__(self, title, widget, on_redock, parent_window):
        super().__init__()
        self._widget = widget
        self._on_redock = on_redock
        self._redocked = False
        self.setWindowTitle(f"OBD Workbench — {title}")
        self.resize(960, 560)
        icon_path = os.path.join(APP_DIR, "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(widget, 1)
        self.setCentralWidget(host)
        self.apply_theme(parent_window.current_theme())

    def apply_theme(self, t):
        self.setStyleSheet(
            f"QMainWindow, QWidget {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 9px; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {t['hover']}; }}"
            f"QPushButton:checked {{ background: {t['accent']}; color: #ffffff; border: 1px solid {t['accent_border']}; }}"
            f"QPushButton#PrimaryBtn {{ background: #0284c7; color: #ffffff; font-weight: bold; border: 1px solid #0369a1; }}"
            f"QPushButton#RecordBtn {{ background: #991b1b; color: #ffffff; font-weight: bold; border: 1px solid #7f1d1d; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QCheckBox {{ color: {t['text']}; font-size: 12px; }}"
            f"QTabWidget::pane {{ border: 1px solid {t['border']}; background: {t['bg']}; }}"
            f"QTabBar::tab {{ background: {t['surface']}; color: {t['muted']}; padding: 6px 12px; border: 1px solid {t['border']}; border-bottom: none; border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px; }}"
            f"QTabBar::tab:selected {{ background: {t['panel']}; color: {t['text']}; font-weight: bold; border-bottom: 2px solid {t['accent']}; }}"
        )

    def redock_now(self):
        if self._redocked:
            return
        self._redocked = True
        widget = self._widget
        self._widget = None
        if widget is not None:
            widget.setParent(None)
            self._on_redock(widget, self)

    def closeEvent(self, event):
        self.redock_now()
        event.accept()


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------
class OBDWorkbench(QMainWindow):
    def __init__(self):
        super().__init__()
        self._normal_flags = self.windowFlags()
        self.settings = self._load_settings()

        self.setWindowTitle(f"OBD Workbench v{APP_VERSION} — Multi-Brand Diagnostic & Telemetry")
        self.resize(1400, 860)

        icon_path = os.path.join(APP_DIR, "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.pid_registry = dict(PIDS)
        self.supported_pids = set()
        self.selected_group_variants = {}
        self.custom_math_defs = self._load_custom_math_defs()
        self.custom_brands = self._load_custom_brands()
        self.brand_presets = dict(BRAND_PRESETS)
        self.brand_presets.update(self.custom_brands)
        self.graph_unlocked = False
        self.graph_paused = False
        self.time_offset = 0.0
        self._reset_time_on_next = True
        self._pause_started = None
        self.discovering = False
        self.current_baud = int(self.settings.get("baud_rate", 115200))
        self.sidebar_visible = bool(self.settings.get("sidebar_visible", True))
        self._saved_sidebar_width = 340
        self.event_markers = []
        self._pending_marker = ""
        self.layouts = self._load_layouts()
        self.floating_windows = []
        self.floating_tabs = {}
        self._tab_order = []
        self._closing_app = False
        self._marker_cursor = -1
        self._hz_times = []
        self._last_hz_update = 0.0
        self._csv_row_count = 0
        self._last_csv_flush = 0.0
        self.probe_worker = None
        self.active_discovery_dlg = None
        self.debug_lines = []
        self.worker = None
        self.panes = []
        self.series = {}
        self.sample_rows = []
        self.log_labels = {}

        self.recording = False
        self.csv_file = None
        self.csv_writer = None
        self.csv_headers = []

        self._ensure_helper_bats()
        self._build_ui()
        self._setup_shortcuts()
        self._autoload_brand_packs()
        self.apply_theme()
        self.refresh_ports()
        self.add_graph_pane()
        self.add_graph_pane()
        self.apply_display_mode(self.settings.get("display_mode", "normal"), initial=True)
        QTimer.singleShot(150, self._maybe_show_welcome)

    def current_theme(self):
        return THEMES.get(self.settings.get("theme", "dark"), THEMES["dark"])

    def current_brand_name(self):
        b = self.settings.get("brand_preset", "Universal OBD-II")
        return b if b in self.brand_presets else "Universal OBD-II"

    def current_brand_cfg(self):
        return self.brand_presets[self.current_brand_name()]

    def _load_custom_brands(self):
        try:
            if os.path.exists(CUSTOM_BRANDS_PATH):
                with open(CUSTOM_BRANDS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def _save_custom_brands(self):
        try:
            with open(CUSTOM_BRANDS_PATH, "w", encoding="utf-8") as f:
                json.dump(self.custom_brands, f, indent=2)
        except Exception:
            pass

    def rebuild_brand_combo(self, select_name=None):
        target = select_name or self.current_brand_name()
        self.brand_combo.blockSignals(True)
        self.brand_combo.clear()
        for bname in self.brand_presets:
            self.brand_combo.addItem(bname)
        if target in self.brand_presets:
            self.brand_combo.setCurrentText(target)
        self.brand_combo.setToolTip(self.current_brand_cfg().get("note", ""))
        self.brand_combo.blockSignals(False)

    def open_brand_manager(self):
        dlg = BrandManagerDialog(self)
        dlg.exec()

    def current_brand_pack_dir(self):
        return os.path.join(PID_PACKS_DIR, self.current_brand_cfg()["slug"])

    def _load_settings(self):
        cfg = dict(DEFAULT_SETTINGS)
        try:
            if os.path.exists(SETTINGS_PATH):
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    cfg.update(loaded)
        except Exception:
            pass
        return cfg

    def _save_settings(self):
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except Exception:
            pass

    def _ensure_helper_bats(self):
        if not sys.platform.startswith("win"):
            return
        run_bat = os.path.join(APP_DIR, "Run_OBD_Workbench.bat")
        build_bat = os.path.join(APP_DIR, "Build_EXE.bat")
        has_icon = os.path.exists(os.path.join(APP_DIR, "icon.png"))
        icon_flag = " --icon=icon.png" if has_icon else ""
        try:
            if not os.path.exists(run_bat):
                with open(run_bat, "w", encoding="utf-8") as f:
                    f.write(
                        "@echo off\n"
                        'cd /d "%~dp0"\n'
                        "where pythonw >nul 2>&1\n"
                        "if %errorlevel%==0 (\n"
                        '    start "" pythonw obd_workbench.py\n'
                        ") else (\n"
                        "    python obd_workbench.py\n"
                        "    pause\n"
                        ")\n"
                    )
            with open(build_bat, "w", encoding="utf-8") as f:
                f.write(
                    "@echo off\n"
                    'cd /d "%~dp0"\n'
                    "echo Building portable OBD_Workbench.exe...\n"
                    f"python -m PyInstaller --onefile --windowed{icon_flag} --name OBD_Workbench obd_workbench.py\n"
                    "echo.\n"
                    "echo Done! Your standalone app is in the dist folder.\n"
                    "pause\n"
                )
        except Exception:
            pass

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("F11"), self).activated.connect(self._toggle_fullscreen_shortcut)
        QShortcut(QKeySequence("Shift+F11"), self).activated.connect(self._toggle_borderless_shortcut)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self._exit_immersive_mode)
        QShortcut(QKeySequence("Ctrl+B"), self).activated.connect(self.toggle_sidebar)
        QShortcut(QKeySequence("Ctrl+M"), self).activated.connect(self.add_event_marker)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not isinstance(QApplication.focusWidget(), (QLineEdit, QTextEdit, QComboBox)):
            self.add_event_marker()
            event.accept()
            return
        super().keyPressEvent(event)

    def _toggle_fullscreen_shortcut(self):
        cur = self.settings.get("display_mode", "normal")
        self.apply_display_mode("normal" if cur == "fullscreen" else "fullscreen")

    def _toggle_borderless_shortcut(self):
        cur = self.settings.get("display_mode", "normal")
        self.apply_display_mode("normal" if cur == "borderless" else "borderless")

    def _exit_immersive_mode(self):
        if self.settings.get("display_mode", "normal") != "normal":
            self.apply_display_mode("normal")

    def apply_display_mode(self, mode, initial=False):
        mode = mode if mode in ("normal", "borderless", "fullscreen") else "normal"
        self.settings["display_mode"] = mode
        if not initial:
            self._save_settings()

        if mode == "normal":
            self.setWindowFlags(self._normal_flags)
            self.showNormal()
            self.win_controls_widget.setVisible(False)
        elif mode == "borderless":
            self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
            screen = QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()
            self.showNormal()
            if screen:
                self.setGeometry(screen.availableGeometry())
            else:
                self.showMaximized()
            self.win_controls_widget.setVisible(True)
        elif mode == "fullscreen":
            self.setWindowFlags(self._normal_flags)
            self.showFullScreen()
            self.win_controls_widget.setVisible(True)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(6)

        # --- Single Clean Top Bar ---
        bar = QHBoxLayout()
        bar.setSpacing(6)

        bar.addWidget(QLabel("Brand:"))
        self.brand_combo = QComboBox()
        for bname in self.brand_presets:
            self.brand_combo.addItem(bname)
        self.brand_combo.setCurrentText(self.current_brand_name())
        self.brand_combo.setToolTip(self.current_brand_cfg().get("note", ""))
        self.brand_combo.currentTextChanged.connect(self.on_brand_changed)
        bar.addWidget(self.brand_combo)

        add_brand_btn = QPushButton("+")
        add_brand_btn.setFixedWidth(28)
        add_brand_btn.setToolTip("Add or manage custom brand / vehicle presets")
        add_brand_btn.clicked.connect(self.open_brand_manager)
        bar.addWidget(add_brand_btn)

        bar.addWidget(QLabel("Port:"))
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(190)
        bar.addWidget(self.port_combo)

        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.setToolTip("Refresh COM ports")
        refresh_btn.clicked.connect(self.refresh_ports)
        bar.addWidget(refresh_btn)

        self.autofind_btn = QPushButton("Auto-Find")
        self.autofind_btn.setToolTip("Automatically probe COM ports (115200 & 38400) to find your OBD adapter")
        self.autofind_btn.clicked.connect(self.start_adapter_probe)
        bar.addWidget(self.autofind_btn)

        self.connect_btn = QPushButton("Connect OBD")
        self.connect_btn.setObjectName("PrimaryBtn")
        self.connect_btn.clicked.connect(lambda: self.toggle_connection(sim=False))
        bar.addWidget(self.connect_btn)

        self.record_btn = QPushButton("● Record CSV")
        self.record_btn.setObjectName("RecordBtn")
        self.record_btn.clicked.connect(self.toggle_recording)
        bar.addWidget(self.record_btn)

        file_btn = QPushButton("File")
        file_menu = QMenu(self)
        file_menu.addAction("Open Recorded CSV...", self.open_csv_log)
        file_menu.addAction("Export Clean Excel CSV...", self.export_clean_csv)
        file_menu.addSeparator()
        file_menu.addAction("Import OBDb JSON...", self.import_obdb_json)
        file_menu.addAction("Load Custom PIDs CSV...", self.load_custom_pids_csv)
        file_menu.addAction("Manage Brand Presets...", self.open_brand_manager)
        file_menu.addSeparator()
        file_menu.addAction("Open Data Folder...", self.open_data_folder)
        file_btn.setMenu(file_menu)
        bar.addWidget(file_btn)

        tools_btn = QPushButton("Tools")
        tools_menu = QMenu(self)
        tools_menu.addAction("Auto-Find OBD Adapter", self.start_adapter_probe)
        tools_menu.addAction("Scan Loaded PIDs", self.trigger_pid_scan)
        self.discover_action = tools_menu.addAction("🔍 Discover 21xx (Auto-Sweep)", self.trigger_discovery)
        tools_menu.addSeparator()
        tools_menu.addAction("Adapter Debug Log...", self.show_debug_log)
        tools_menu.addAction("Configure Threshold Alerts...", self.open_alerts_dialog)
        tools_menu.addAction("Add Custom PID / Math Channel...", self.open_custom_pid_math_dialog)
        self.fast_poll_action = tools_menu.addAction("Multi-PID CAN Fast Polling")
        self.fast_poll_action.setCheckable(True)
        self.fast_poll_action.setChecked(bool(self.settings.get("fast_multi_pid", True)))
        self.fast_poll_action.triggered.connect(lambda c: self.toggle_setting_flag("fast_multi_pid", c))
        tools_menu.addSeparator()
        baud_menu = tools_menu.addMenu("Baud Rate")
        self.baud_actions = {}
        for b_val in (115200, 38400, 230400, 500000):
            act = baud_menu.addAction(f"{b_val}")
            act.setCheckable(True)
            act.setChecked(b_val == self.current_baud)
            act.triggered.connect(lambda checked=False, b=b_val: self.set_baud_rate(b))
            self.baud_actions[b_val] = act
        tools_btn.setMenu(tools_menu)
        bar.addWidget(tools_btn)

        view_btn = QPushButton("View")
        view_menu = QMenu(self)
        self.sidebar_action = view_menu.addAction("Show PID Sidebar (Ctrl+B)")
        self.sidebar_action.setCheckable(True)
        self.sidebar_action.setChecked(self.sidebar_visible)
        self.sidebar_action.triggered.connect(self.toggle_sidebar)

        self.readout_action = view_menu.addAction("Show Pinned Readout Bar")
        self.readout_action.setCheckable(True)
        self.readout_action.setChecked(bool(self.settings.get("show_readout_bar", False)))
        self.readout_action.triggered.connect(self.toggle_readout_bar)

        self.lock_action = view_menu.addAction("Unlock Graph Pan/Zoom")
        self.lock_action.setCheckable(True)
        self.lock_action.setChecked(False)
        self.lock_action.triggered.connect(self.toggle_graph_lock)

        self.pause_action = view_menu.addAction("Pause Graphing")
        self.pause_action.setCheckable(True)
        self.pause_action.setChecked(False)
        self.pause_action.triggered.connect(self.set_graph_paused)

        view_menu.addAction("Clear All Graph Data", self.clear_all_data)
        view_menu.addAction("+ Add Graph Pane", self.add_graph_pane)
        view_menu.addSeparator()
        self.crosshair_action = view_menu.addAction("Show Hover Crosshair")
        self.crosshair_action.setCheckable(True)
        self.crosshair_action.setChecked(bool(self.settings.get("crosshair_enabled", True)))
        self.crosshair_action.triggered.connect(lambda c: self.toggle_setting_flag("crosshair_enabled", c))

        self.crosshair_sync_action = view_menu.addAction("Sync Crosshair Across Panes")
        self.crosshair_sync_action.setCheckable(True)
        self.crosshair_sync_action.setChecked(bool(self.settings.get("crosshair_sync", True)))
        self.crosshair_sync_action.triggered.connect(lambda c: self.toggle_setting_flag("crosshair_sync", c))

        self.stats_action = view_menu.addAction("Show Window Min/Avg/Max Stats")
        self.stats_action.setCheckable(True)
        self.stats_action.setChecked(bool(self.settings.get("show_pane_stats", False)))
        self.stats_action.triggered.connect(lambda c: self.toggle_setting_flag("show_pane_stats", c))

        self.alerts_action = view_menu.addAction("Enable Threshold Alerts")
        self.alerts_action.setCheckable(True)
        self.alerts_action.setChecked(bool(self.settings.get("alerts_enabled", True)))
        self.alerts_action.triggered.connect(lambda c: self.toggle_setting_flag("alerts_enabled", c))

        view_menu.addAction("Clear Event Markers", self.clear_event_markers)
        view_menu.addSeparator()
        self.popout_enabled_action = view_menu.addAction("Enable Pop-Out Buttons")
        self.popout_enabled_action.setCheckable(True)
        self.popout_enabled_action.setChecked(bool(self.settings.get("popout_enabled", True)))
        self.popout_enabled_action.triggered.connect(lambda c: self.toggle_setting_flag("popout_enabled", c))

        self.popout_tab_action = view_menu.addAction("Pop Out Current Tab", self.popout_current_tab)
        self.popout_tab_action.setEnabled(bool(self.settings.get("popout_enabled", True)))
        view_menu.addAction("Re-Dock All Popped Windows", self.redock_all_windows)
        view_menu.addSeparator()
        view_menu.addAction("Normal Window (Esc)", lambda: self.apply_display_mode("normal"))
        view_menu.addAction("Borderless Windowed (Shift+F11)", lambda: self.apply_display_mode("borderless"))
        view_menu.addAction("Fullscreen (F11)", lambda: self.apply_display_mode("fullscreen"))
        view_btn.setMenu(view_menu)
        bar.addWidget(view_btn)

        app_btn = QPushButton("⚙")
        app_btn.setToolTip("Settings & App Updates")
        app_menu = QMenu(self)
        app_menu.addAction("⚙ Settings (Theme / Units / Port / Display)...", self.open_settings)
        app_menu.addAction("📖 README & Setup Guide...", self.show_welcome_dialog)
        app_menu.addSeparator()
        self.dev_menu = app_menu.addMenu("Developer")
        self.sim_action = self.dev_menu.addAction("Demo Simulation", lambda: self.toggle_connection(sim=True))
        self.dev_menu.addAction("⟳ Update from Clipboard", self.update_from_clipboard)
        self.dev_menu.menuAction().setVisible(bool(self.settings.get("developer_tools", False)))
        app_btn.setMenu(app_menu)
        bar.addWidget(app_btn)

        bar.addStretch()
        self.hz_lbl = QLabel("")
        self.hz_lbl.setFont(QFont("Consolas", 9, QFont.Bold))
        bar.addWidget(self.hz_lbl)
        self.status_lbl = QLabel("Disconnected")
        bar.addWidget(self.status_lbl)

        self.win_controls_widget = QWidget()
        wc_lay = QHBoxLayout(self.win_controls_widget)
        wc_lay.setContentsMargins(8, 0, 0, 0)
        wc_lay.setSpacing(4)
        min_btn = QPushButton("—")
        min_btn.setFixedWidth(30)
        min_btn.clicked.connect(self.showMinimized)
        restore_btn = QPushButton("❐")
        restore_btn.setFixedWidth(30)
        restore_btn.setToolTip("Exit Borderless / Fullscreen (Esc)")
        restore_btn.clicked.connect(lambda: self.apply_display_mode("normal"))
        quit_btn = QPushButton("✕")
        quit_btn.setFixedWidth(30)
        quit_btn.clicked.connect(self.close)
        wc_lay.addWidget(min_btn)
        wc_lay.addWidget(restore_btn)
        wc_lay.addWidget(quit_btn)
        self.win_controls_widget.setVisible(False)
        bar.addWidget(self.win_controls_widget)
        root.addLayout(bar)

        # --- Full-Width Workspace Tabs (PID Sidebar lives ONLY inside Live Graphs) ---
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self.sync_active_pids)
        self.tab_popout_btn = QPushButton("↗ Pop Out Tab")
        self.tab_popout_btn.setFixedHeight(26)
        self.tab_popout_btn.setToolTip("Detach the active tab into its own window (close window to re-dock)")
        self.tab_popout_btn.clicked.connect(self.popout_current_tab)
        self.tabs.setCornerWidget(self.tab_popout_btn, Qt.TopRightCorner)
        self.tab_popout_btn.setVisible(bool(self.settings.get("popout_enabled", True)))
        root.addWidget(self.tabs, 1)

        # Tab 1: Live Graphs (with collapsible PID sidebar)
        self.graphs_tab = QWidget()
        graphs_tab = self.graphs_tab
        g_root = QVBoxLayout(graphs_tab)
        g_root.setContentsMargins(4, 6, 4, 4)
        g_root.setSpacing(6)

        g_bar = QHBoxLayout()
        g_bar.setSpacing(6)
        self.sidebar_toggle_btn = QPushButton("◀ Hide PIDs" if self.sidebar_visible else "▶ Show PIDs")
        self.sidebar_toggle_btn.setToolTip("Collapse or expand the PID sidebar (Ctrl+B)")
        self.sidebar_toggle_btn.clicked.connect(self.toggle_sidebar)
        g_bar.addWidget(self.sidebar_toggle_btn)

        add_pane_btn = QPushButton("+ Graph")
        add_pane_btn.clicked.connect(self.add_graph_pane)
        g_bar.addWidget(add_pane_btn)

        self.pause_btn = QPushButton("⏸ Pause")
        self.pause_btn.setCheckable(True)
        self.pause_btn.setChecked(False)
        self.pause_btn.setToolTip("Pause or resume live graphing without disconnecting your adapter")
        self.pause_btn.clicked.connect(self.set_graph_paused)
        g_bar.addWidget(self.pause_btn)

        clear_data_btn = QPushButton("↺ Clear Data")
        clear_data_btn.setToolTip("Clear plotted data from all PIDs and start fresh at 0s (keeps your selected PIDs)")
        clear_data_btn.clicked.connect(self.clear_all_data)
        g_bar.addWidget(clear_data_btn)

        mark_btn = QPushButton("⚑ Mark")
        mark_btn.setToolTip("Drop a vertical event marker across all graphs (Shortcut: Space or Ctrl+M)")
        mark_btn.clicked.connect(self.add_event_marker)
        g_bar.addWidget(mark_btn)

        prev_m_btn = QPushButton("◀")
        prev_m_btn.setFixedWidth(26)
        prev_m_btn.setToolTip("Jump to previous event marker")
        prev_m_btn.clicked.connect(lambda: self.jump_event_marker(-1))
        g_bar.addWidget(prev_m_btn)

        next_m_btn = QPushButton("▶")
        next_m_btn.setFixedWidth(26)
        next_m_btn.setToolTip("Jump to next event marker")
        next_m_btn.clicked.connect(lambda: self.jump_event_marker(1))
        g_bar.addWidget(next_m_btn)

        self.layouts_btn = QPushButton("Layouts")
        self.layouts_menu = QMenu(self)
        self.layouts_btn.setMenu(self.layouts_menu)
        self.rebuild_layouts_menu()
        g_bar.addWidget(self.layouts_btn)

        g_bar.addWidget(QLabel("Window:"))
        self.window_combo = QComboBox()
        for lbl, sec in (("All", 0), ("30s", 30), ("60s", 60), ("5m", 300)):
            self.window_combo.addItem(lbl, sec)
        w_idx = self.window_combo.findData(int(self.settings.get("time_window_s", 0)))
        if w_idx >= 0:
            self.window_combo.setCurrentIndex(w_idx)
        self.window_combo.setToolTip("Rolling live time window (All keeps entire drive in view)")
        self.window_combo.currentIndexChanged.connect(self.on_time_window_changed)
        g_bar.addWidget(self.window_combo)

        self.lock_btn = QPushButton("🔒 Scale Locked")
        self.lock_btn.setCheckable(True)
        self.lock_btn.setChecked(False)
        self.lock_btn.setToolTip("Click to unlock pan and zoom, or hold Shift while dragging/scrolling any graph")
        self.lock_btn.clicked.connect(self.toggle_graph_lock)
        g_bar.addWidget(self.lock_btn)

        g_bar.addStretch()
        self.drag_hint_lbl = QLabel("Drag PIDs to a graph | Hold Shift to pan/zoom")
        g_bar.addWidget(self.drag_hint_lbl)
        g_root.addLayout(g_bar)

        self.graph_splitter = QSplitter(Qt.Horizontal)
        g_root.addWidget(self.graph_splitter, 1)

        self.sidebar_widget = QWidget()
        left_layout = QVBoxLayout(self.sidebar_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        search_row = QHBoxLayout()
        search_row.setSpacing(4)
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search PIDs, modules, units...")
        self.search_box.textChanged.connect(self.filter_pid_list)
        search_row.addWidget(self.search_box, 1)

        self.filters_toggle_btn = QPushButton("Filters ▾")
        self.filters_toggle_btn.setCheckable(True)
        self.filters_toggle_btn.setChecked(True)
        self.filters_toggle_btn.setToolTip("Show or collapse PID filters")
        self.filters_toggle_btn.clicked.connect(self.toggle_filters_panel)
        search_row.addWidget(self.filters_toggle_btn)

        add_math_btn = QPushButton("+ Math/PID")
        add_math_btn.setToolTip("Create a custom Math Function or Hardware PID")
        add_math_btn.clicked.connect(self.open_custom_pid_math_dialog)
        search_row.addWidget(add_math_btn)
        left_layout.addLayout(search_row)

        self.filters_panel = QFrame()
        self.filters_panel.setObjectName("FiltersPanel")
        fp_lay = QVBoxLayout(self.filters_panel)
        fp_lay.setContentsMargins(8, 6, 8, 6)
        fp_lay.setSpacing(5)

        fp_r1 = QHBoxLayout()
        self.working_only_cb = QCheckBox("✓ Working Only (0)")
        self.working_only_cb.stateChanged.connect(self.filter_pid_list)
        fp_r1.addWidget(self.working_only_cb)

        self.group_dupes_cb = QCheckBox("Group Duplicates")
        self.group_dupes_cb.setChecked(bool(self.settings.get("group_duplicate_pids", True)))
        self.group_dupes_cb.setToolTip("Merge duplicate units & variants into a single dropdown row")
        self.group_dupes_cb.stateChanged.connect(self.on_group_dupes_toggled)
        fp_r1.addWidget(self.group_dupes_cb)
        fp_r1.addStretch()
        fp_lay.addLayout(fp_r1)

        fp_r2 = QHBoxLayout()
        fp_r2.setSpacing(5)
        fp_r2.addWidget(QLabel("Source:"))
        self.source_filter_combo = QComboBox()
        self.source_filter_combo.addItem("All", "all")
        self.source_filter_combo.addItem("Standard OBD-II", "Standard")
        self.source_filter_combo.addItem("Enhanced / Brand", "Enhanced")
        self.source_filter_combo.addItem("Math Functions", "Math")
        self.source_filter_combo.addItem("CSV Log", "CSV")
        self.source_filter_combo.currentIndexChanged.connect(self.filter_pid_list)
        fp_r2.addWidget(self.source_filter_combo, 1)
        fp_lay.addLayout(fp_r2)

        fp_r3 = QHBoxLayout()
        fp_r3.setSpacing(5)
        fp_r3.addWidget(QLabel("Module:"))
        self.module_filter_combo = QComboBox()
        self.module_filter_combo.addItem("All Modules", "all")
        self.module_filter_combo.currentIndexChanged.connect(self.filter_pid_list)
        fp_r3.addWidget(self.module_filter_combo, 1)

        reset_flt_btn = QPushButton("Reset")
        reset_flt_btn.setFixedWidth(54)
        reset_flt_btn.clicked.connect(self.reset_pid_filters)
        fp_r3.addWidget(reset_flt_btn)
        fp_lay.addLayout(fp_r3)

        left_layout.addWidget(self.filters_panel)

        self.pid_list = PidListWidget()
        self.pid_list.itemDoubleClicked.connect(self.on_pid_double_click)
        left_layout.addWidget(self.pid_list)
        self.graph_splitter.addWidget(self.sidebar_widget)

        graphs_right = QWidget()
        g_lay = QVBoxLayout(graphs_right)
        g_lay.setContentsMargins(0, 0, 0, 0)
        g_lay.setSpacing(6)

        self.pinned_bar = PinnedReadoutBar(self)
        self.pinned_bar.pins_changed.connect(self.sync_active_pids)
        self.pinned_bar.setVisible(bool(self.settings.get("show_readout_bar", False)))
        g_lay.addWidget(self.pinned_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.panes_container = QWidget()
        self.panes_layout = QVBoxLayout(self.panes_container)
        self.panes_layout.setContentsMargins(0, 0, 0, 0)
        self.panes_layout.addStretch()
        self.scroll.setWidget(self.panes_container)
        g_lay.addWidget(self.scroll, 1)

        self.graph_splitter.addWidget(graphs_right)
        self.graph_splitter.setSizes([340, 1060])
        self.sidebar_widget.setVisible(self.sidebar_visible)
        self.tabs.addTab(graphs_tab, "Live Graphs")

        # Tab 2: 2D Map / Heatmap (Full Width)
        self.heatmap_tab = HeatmapTab(self)
        self.heatmap_tab.poll_needs_changed.connect(self.sync_active_pids)
        self.tabs.addTab(self.heatmap_tab, "2D Map / Heatmap")

        # Tab 3: DTC Reader (Full Width)
        self.dtc_tab = DTCTab(self)
        self.tabs.addTab(self.dtc_tab, "DTC Reader")

        # Tab 4: Misfires / Monitors
        self.mode06_tab = Mode06Tab(self)
        self.tabs.addTab(self.mode06_tab, "Misfires / Monitors")

        self._tab_order = [
            (self.graphs_tab, "Live Graphs"),
            (self.heatmap_tab, "2D Map / Heatmap"),
            (self.dtc_tab, "DTC Reader"),
            (self.mode06_tab, "Misfires / Monitors"),
        ]

        self.populate_pid_list()

    def set_baud_rate(self, baud):
        self.current_baud = int(baud)
        self.settings["baud_rate"] = self.current_baud
        self._save_settings()
        for b_val, act in self.baud_actions.items():
            act.setChecked(b_val == self.current_baud)
        self.status_lbl.setText(f"Baud rate set to {self.current_baud}")

    def toggle_sidebar(self, checked=None):
        if isinstance(checked, bool) and self.sender() is self.sidebar_action:
            new_state = checked
        else:
            new_state = not self.sidebar_visible

        if self.sidebar_visible and not new_state:
            sizes = self.graph_splitter.sizes()
            if sizes and sizes[0] > 120:
                self._saved_sidebar_width = sizes[0]

        self.sidebar_visible = bool(new_state)
        self.settings["sidebar_visible"] = self.sidebar_visible
        self._save_settings()
        self.sidebar_widget.setVisible(self.sidebar_visible)
        self.sidebar_toggle_btn.setText("◀ Hide PIDs" if self.sidebar_visible else "▶ Show PIDs")
        self.sidebar_action.setChecked(self.sidebar_visible)
        if self.sidebar_visible:
            total = max(self.graph_splitter.width(), 1000)
            w = min(self._saved_sidebar_width, max(240, total - 300))
            self.graph_splitter.setSizes([w, max(300, total - w)])

    def on_brand_changed(self, brand_name):
        if brand_name not in self.brand_presets:
            return
        self.settings["brand_preset"] = brand_name
        self._save_settings()
        self.brand_combo.setToolTip(self.current_brand_cfg()["note"])

        self.supported_pids.clear()
        self._autoload_brand_packs()
        if self.worker and self.worker.isRunning():
            self.worker.brand_cfg = self.current_brand_cfg()
            self.worker.pid_registry = self.pid_registry
            self.sync_active_pids()
        self.status_lbl.setText(f"Brand preset: {brand_name} ({len(self.pid_registry)} PIDs loaded)")

    def _autoload_brand_packs(self):
        self.pid_registry = dict(PIDS)
        self.pid_registry.update(MATH_PIDS)
        self._register_custom_math_pids()
        cfg = self.current_brand_cfg()
        dirs_to_scan = []
        if cfg.get("include_root_packs") and os.path.isdir(PID_PACKS_DIR):
            dirs_to_scan.append(PID_PACKS_DIR)
        bdir = self.current_brand_pack_dir()
        if os.path.isdir(bdir):
            dirs_to_scan.append(bdir)

        loaded = 0
        for d in dirs_to_scan:
            for fname in sorted(os.listdir(d)):
                fpath = os.path.join(d, fname)
                if not os.path.isfile(fpath):
                    continue
                try:
                    if fname.lower().endswith(".json"):
                        loaded += self._load_obdb_file(fpath)
                    elif fname.lower().endswith(".csv"):
                        loaded += self._load_custom_csv_file(fpath)
                except Exception:
                    pass
        self.populate_pid_list()
        self.heatmap_tab.refresh_channel_lists()
        if loaded:
            self.status_lbl.setText(f"{self.current_brand_name()}: loaded {loaded} saved brand PIDs")

    def _save_to_brand_packs(self, src_path):
        try:
            bdir = self.current_brand_pack_dir()
            os.makedirs(bdir, exist_ok=True)
            dst = os.path.join(bdir, os.path.basename(src_path))
            if os.path.abspath(src_path) != os.path.abspath(dst):
                shutil.copy2(src_path, dst)
        except Exception:
            pass

    def toggle_graph_lock(self, unlocked):
        self.graph_unlocked = bool(unlocked)
        self.lock_btn.setChecked(self.graph_unlocked)
        self.lock_action.setChecked(self.graph_unlocked)
        self.lock_btn.setText("🔓 Pan/Zoom Active" if self.graph_unlocked else "🔒 Scale Locked")
        for pane in self.panes:
            pane.apply_lock_state()

    def set_graph_paused(self, paused):
        paused = bool(paused)
        if paused == self.graph_paused:
            self.pause_btn.setChecked(paused)
            self.pause_action.setChecked(paused)
            return

        self.graph_paused = paused
        self.pause_btn.setChecked(paused)
        self.pause_action.setChecked(paused)
        self.pause_btn.setText("▶ Resume" if paused else "⏸ Pause")
        self.pause_action.setText("Resume Graphing" if paused else "Pause Graphing")

        if self.worker and self.worker.isRunning():
            self.worker.set_paused(paused)
            if paused:
                self._pause_started = time.time()
                self._hz_times.clear()
                self.hz_lbl.setText("Paused")
                self.status_lbl.setText("Graphing Paused (adapter still connected)")
            else:
                if self._pause_started is not None:
                    if not self._reset_time_on_next:
                        self.time_offset += time.time() - self._pause_started
                    self._pause_started = None
                self.hz_lbl.setText("")
                self.status_lbl.setText("Graphing Resumed")
        else:
            self._pause_started = None

    def clear_all_data(self):
        self.series.clear()
        self.sample_rows.clear()
        self._reset_time_on_next = True
        self._pause_started = time.time() if (self.graph_paused and self.worker and self.worker.isRunning()) else None
        self.heatmap_tab.clear_map()

        for k, (_, val_lbl) in self.pinned_bar.tiles.items():
            unit = self.get_channel_unit(k)
            val_lbl.setText(f"-- {unit}".strip())

        self.clear_event_markers()
        for pane in self.panes:
            for entry in pane.curves.values():
                entry["item"].setData([], [])
                entry["val_lbl"].setText("--")
            pane.update_window_stats(force=True)
            pane.auto_range()

        if self.worker and self.worker.isRunning():
            self.status_lbl.setText("Data cleared (paused)" if self.graph_paused else "Data cleared — logging fresh")
        else:
            self.status_lbl.setText("Data cleared")

    def apply_theme(self):
        t = self.current_theme()
        self.setStyleSheet(
            f"QMainWindow, QWidget {{ background: {t['bg']}; color: {t['text']}; }}"
            f"QPushButton {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 6px 9px; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {t['hover']}; }}"
            f"QPushButton:checked {{ background: {t['accent']}; color: #ffffff; border: 1px solid {t['accent_border']}; }}"
            f"QPushButton#PrimaryBtn {{ background: #0284c7; color: #ffffff; font-weight: bold; border: 1px solid #0369a1; }}"
            f"QPushButton#RecordBtn {{ background: #991b1b; color: #ffffff; font-weight: bold; border: 1px solid #7f1d1d; }}"
            f"QPushButton#TealBtn {{ background: #0f766e; color: #ffffff; font-weight: bold; border: 1px solid #115e59; }}"
            f"QPushButton#DiscoverBtn {{ background: #b45309; color: #ffffff; font-weight: bold; border: 1px solid #92400e; }}"
            f"QPushButton#UpdateBtn {{ background: #4338ca; color: #ffffff; font-weight: bold; border: 1px solid #3730a3; }}"
            f"QPushButton#CatPill {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 4px 6px; border-radius: 10px; font-size: 11px; }}"
            f"QPushButton#CatPill:checked {{ background: {t['accent']}; color: #ffffff; border: 1px solid {t['accent_border']}; font-weight: bold; }}"
            f"QComboBox, QLineEdit {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_btn']}; padding: 5px; border-radius: 4px; }}"
            f"QCheckBox {{ color: {t['text']}; font-size: 12px; }}"
            f"QScrollArea {{ border: none; background: {t['bg']}; }}"
            f"QTabWidget::pane {{ border: 1px solid {t['border']}; background: {t['bg']}; }}"
            f"QTabBar::tab {{ background: {t['surface']}; color: {t['muted']}; padding: 7px 14px; border: 1px solid {t['border']}; border-bottom: none; border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px; }}"
            f"QTabBar::tab:selected {{ background: {t['panel']}; color: {t['text']}; font-weight: bold; border-bottom: 2px solid {t['accent']}; }}"
            f"QMenu {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 4px; }}"
            f"QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 3px; }}"
            f"QMenu::item:selected {{ background: {t['accent']}; color: #ffffff; }}"
            f"QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 8px; }}"
        )
        self.pid_list.setStyleSheet(
            f"QListWidget {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; font-size: 13px; }}"
            f"QListWidget::item {{ padding: 6px; border-bottom: 1px solid {t['border']}; }}"
            f"QListWidget::item:selected {{ background: {t['accent']}; color: #ffffff; }}"
        )
        self.status_lbl.setStyleSheet(f"color: {t['muted']}; font-weight: bold;")
        self.hz_lbl.setStyleSheet(f"color: {t['readout_text']}; padding-right: 6px;")
        self.drag_hint_lbl.setStyleSheet(f"color: {t['muted']}; font-size: 11px;")
        self.filters_panel.setStyleSheet(f"#FiltersPanel {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 6px; }}")
        self.pinned_bar.apply_theme(t)
        self.heatmap_tab.apply_theme(t)
        self.dtc_tab.apply_theme(t)
        self.mode06_tab.apply_theme(t)
        for pane in self.panes:
            pane.apply_theme(t)
        for win in list(self.floating_windows):
            win.apply_theme(t)
        self.populate_pid_list()

    def toggle_readout_bar(self, checked):
        self.settings["show_readout_bar"] = bool(checked)
        self._save_settings()
        self.readout_action.setChecked(bool(checked))
        self.pinned_bar.setVisible(bool(checked))

    def open_settings(self):
        dlg = SettingsDialog(self)
        if dlg.exec() == QDialog.Accepted:
            vals = dlg.get_values()
            old_mode = self.settings.get("display_mode", "normal")
            old_units = self.settings.get("unit_system", "imperial")
            self.settings.update(vals)
            self._save_settings()

            self.readout_action.setChecked(self.settings["show_readout_bar"])
            self.pinned_bar.setVisible(self.settings["show_readout_bar"])
            self.dev_menu.menuAction().setVisible(bool(self.settings.get("developer_tools", False)))
            if self.settings.get("unit_system", "imperial") != old_units:
                self.on_unit_system_changed(old_units, self.settings["unit_system"])
            self.apply_graph_preferences()
            self.apply_theme()
            self.refresh_ports()
            if self.settings["display_mode"] != old_mode:
                self.apply_display_mode(self.settings["display_mode"])

    def on_unit_system_changed(self, old_sys, new_sys):
        if self.worker and self.worker.isRunning():
            self.worker.set_unit_system(new_sys)
        for k, (ts, vs) in self.series.items():
            meta = self.pid_registry.get(k)
            if meta:
                self.series[k] = (ts, [convert_value_between_systems(meta, v, old_sys, new_sys) for v in vs])
        for idx, (t, sample) in enumerate(self.sample_rows):
            conv = {}
            for k, v in sample.items():
                meta = self.pid_registry.get(k)
                conv[k] = convert_value_between_systems(meta, v, old_sys, new_sys) if meta else v
            self.sample_rows[idx] = (t, conv)
        for pane in self.panes:
            pane._update_axes_labels()
            self.refresh_pane(pane)
            pane.auto_range()
        self.heatmap_tab.refresh_channel_lists()
        self.heatmap_tab._setup_bins()
        self.heatmap_tab.rebuild_from_history()
        self.populate_pid_list()

    def on_time_window_changed(self, *_):
        sec = int(self.window_combo.currentData() or 0)
        self.settings["time_window_s"] = sec
        self._save_settings()
        if sec == 0:
            for pane in self.panes:
                pane.auto_range()
        elif self.sample_rows and self.panes:
            last_t = self.sample_rows[-1][0]
            self.panes[0].pi.setXRange(max(0.0, last_t - sec), max(float(sec), last_t), padding=0.02)

    def jump_event_marker(self, delta):
        if not self.event_markers or not self.panes:
            self.status_lbl.setText("No event markers yet (press Space or click ⚑ Mark while logging).")
            return
        if self._marker_cursor < 0:
            self._marker_cursor = len(self.event_markers) - 1 if delta < 0 else 0
        else:
            self._marker_cursor = (self._marker_cursor + delta) % len(self.event_markers)
        mt, mlabel = self.event_markers[self._marker_cursor]
        win_s = int(self.window_combo.currentData() or 0)
        half_span = (win_s / 2.0) if win_s > 0 else 15.0
        self.panes[0].pi.setXRange(max(0.0, mt - half_span), mt + half_span, padding=0.0)
        self.status_lbl.setText(f"Jumped to marker {mlabel} @ {mt:.1f}s")

    def open_data_folder(self):
        try:
            if sys.platform.startswith("win"):
                os.startfile(APP_DIR)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", APP_DIR])
            else:
                subprocess.Popen(["xdg-open", APP_DIR])
        except Exception as e:
            QMessageBox.information(self, "Data Folder", f"App folder location:\n{APP_DIR}\n({e})")

    def start_adapter_probe(self):
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "Disconnect First", "Disconnect the active session before running Auto-Find.")
            return
        if self.probe_worker and self.probe_worker.isRunning():
            return
        self.autofind_btn.setEnabled(False)
        self.autofind_btn.setText("Probing...")
        self.probe_worker = AdapterProbeThread(preferred_port=self.settings.get("default_port", "AUTO"))
        self.probe_worker.progress.connect(self.status_lbl.setText)
        self.probe_worker.found.connect(self._on_adapter_found)
        self.probe_worker.not_found.connect(self._on_adapter_not_found)
        self.probe_worker.start()

    def _on_adapter_found(self, port, baud, banner):
        self.autofind_btn.setEnabled(True)
        self.autofind_btn.setText("Auto-Find")
        norm_port = normalize_port_name(port)
        self.settings["default_port"] = norm_port
        self.set_baud_rate(baud)
        self.refresh_ports()
        for idx in range(self.port_combo.count()):
            if (self.port_combo.itemData(idx) or "").lower() == norm_port.lower():
                self.port_combo.setCurrentIndex(idx)
                break
        self.status_lbl.setText(f"Found adapter on {port} @ {baud} ({banner[:28]})")
        QMessageBox.information(self, "Adapter Found", f"Detected OBD adapter on {port} @ {baud} baud:\n{banner}\n\nClick 'Connect OBD' to start.")

    def _on_adapter_not_found(self, msg):
        self.autofind_btn.setEnabled(True)
        self.autofind_btn.setText("Auto-Find")
        self.status_lbl.setText("Auto-Find: no adapter replied")
        QMessageBox.warning(self, "No Adapter Found", msg)

    def toggle_setting_flag(self, key, value):
        self.settings[key] = bool(value)
        self._save_settings()
        self.apply_graph_preferences()

    def apply_graph_preferences(self):
        self.crosshair_action.setChecked(bool(self.settings.get("crosshair_enabled", True)))
        self.crosshair_sync_action.setChecked(bool(self.settings.get("crosshair_sync", True)))
        self.stats_action.setChecked(bool(self.settings.get("show_pane_stats", False)))
        self.alerts_action.setChecked(bool(self.settings.get("alerts_enabled", True)))
        fast_on = bool(self.settings.get("fast_multi_pid", True))
        self.fast_poll_action.setChecked(fast_on)
        if self.worker and self.worker.isRunning():
            self.worker.set_fast_multi_pid(fast_on)
        pop_on = bool(self.settings.get("popout_enabled", True))
        self.popout_enabled_action.setChecked(pop_on)
        self.popout_tab_action.setEnabled(pop_on)
        self.tab_popout_btn.setVisible(pop_on)
        if not self.settings.get("crosshair_enabled", True):
            self.hide_all_crosshairs()
        for pane in self.panes:
            pane.set_popout_visible(pop_on)
            pane.update_window_stats(force=True)
            self.refresh_pane(pane)

    def _maybe_show_welcome(self):
        if self.settings.get("show_welcome_on_startup", True):
            self.show_welcome_dialog()

    def show_welcome_dialog(self):
        dlg = WelcomeReadmeDialog(self)
        dlg.exec()

    def _update_pane_reorder_buttons(self):
        docked = [p for p in self.panes if p.floating_window is None]
        for idx, p in enumerate(docked):
            p.up_btn.setVisible(True)
            p.down_btn.setVisible(True)
            p.up_btn.setEnabled(idx > 0)
            p.down_btn.setEnabled(idx < len(docked) - 1)
        for p in self.panes:
            if p.floating_window is not None:
                p.up_btn.setVisible(False)
                p.down_btn.setVisible(False)

    def _rebuild_docked_panes_layout(self):
        for p in self.panes:
            if p.floating_window is None:
                self.panes_layout.removeWidget(p)
        for p in self.panes:
            if p.floating_window is None:
                self.panes_layout.insertWidget(max(0, self.panes_layout.count() - 1), p)
                p.show()
        for p in self.panes:
            p.pi.setXLink(None)
        if len(self.panes) > 1:
            for other in self.panes[1:]:
                other.pi.setXLink(self.panes[0].pi)
        self._update_pane_reorder_buttons()

    def move_graph_pane(self, pane, delta):
        if pane.floating_window is not None or pane not in self.panes:
            return
        docked_indices = [i for i, p in enumerate(self.panes) if p.floating_window is None]
        cur_idx = self.panes.index(pane)
        pos = docked_indices.index(cur_idx)
        target_pos = pos + delta
        if not (0 <= target_pos < len(docked_indices)):
            return
        i1, i2 = docked_indices[pos], docked_indices[target_pos]
        self.panes[i1], self.panes[i2] = self.panes[i2], self.panes[i1]
        self._rebuild_docked_panes_layout()

    def toggle_pane_popout(self, pane):
        if pane.floating_window is not None:
            pane.floating_window.close()
            return
        if not self.settings.get("popout_enabled", True):
            return
        self.panes_layout.removeWidget(pane)
        pane.popout_btn.setText("↙")
        pane.popout_btn.setToolTip("Re-dock this graph into the main window")
        pane.popout_btn.setVisible(True)
        pane.close_btn.setVisible(False)
        win = FloatingDockWindow(pane.pane_title, pane, self._redock_pane, self)
        pane.floating_window = win
        self.floating_windows.append(win)
        self._update_pane_reorder_buttons()
        win.show()
        pane.show()

    def _redock_pane(self, pane, win):
        if win in self.floating_windows:
            self.floating_windows.remove(win)
        pane.floating_window = None
        if self._closing_app or pane not in self.panes:
            return
        pane.popout_btn.setText("↗")
        pane.popout_btn.setToolTip("Pop out this graph into its own window (close window to re-dock)")
        pane.popout_btn.setVisible(bool(self.settings.get("popout_enabled", True)))
        pane.close_btn.setVisible(True)
        self._rebuild_docked_panes_layout()

    def popout_current_tab(self):
        if not self.settings.get("popout_enabled", True):
            return
        if self.tabs.count() <= 1:
            self.status_lbl.setText("Keep at least one tab docked in the main window.")
            return
        idx = self.tabs.currentIndex()
        widget = self.tabs.widget(idx)
        title = self.tabs.tabText(idx)
        if widget is None:
            return
        self.tabs.removeTab(idx)
        win = FloatingDockWindow(title, widget, self._redock_tab, self)
        self.floating_tabs[widget] = (title, win)
        self.floating_windows.append(win)
        win.show()
        widget.show()
        self.sync_active_pids()

    def _redock_tab(self, widget, win):
        if win in self.floating_windows:
            self.floating_windows.remove(win)
        entry = self.floating_tabs.pop(widget, None)
        if self._closing_app or entry is None:
            return
        title, _ = entry
        order_map = {w: i for i, (w, _) in enumerate(self._tab_order)}
        my_ord = order_map.get(widget, 99)
        target_pos = self.tabs.count()
        for idx in range(self.tabs.count()):
            if order_map.get(self.tabs.widget(idx), 99) > my_ord:
                target_pos = idx
                break
        self.tabs.insertTab(target_pos, widget, title)
        self.tabs.setCurrentWidget(widget)
        widget.show()
        self.sync_active_pids()

    def redock_all_windows(self):
        for win in list(self.floating_windows):
            win.close()

    def closeEvent(self, event):
        self._closing_app = True
        for win in list(self.floating_windows):
            win._redocked = True
            win.close()
        self.floating_windows.clear()
        self.floating_tabs.clear()
        if self.probe_worker and self.probe_worker.isRunning():
            self.probe_worker.stop()
            self.probe_worker.wait()
        if self.recording:
            self.toggle_recording()
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        super().closeEvent(event)

    def broadcast_crosshair(self, x_val, source_pane=None, y_val=None):
        for pane in self.panes:
            pane.set_crosshair(x_val, y_val=y_val if pane is source_pane else None, is_source=(pane is source_pane))

    def hide_all_crosshairs(self):
        for pane in self.panes:
            pane.hide_crosshair()

    def add_event_marker(self):
        if not self.sample_rows:
            return
        t = self.sample_rows[-1][0]
        label = f"M{len(self.event_markers) + 1}"
        self.event_markers.append((t, label))
        self._pending_marker = label
        for pane in self.panes:
            pane.add_marker(t, label)
        self.status_lbl.setText(f"Dropped event marker {label} @ {t:.1f}s")

    def clear_event_markers(self):
        self.event_markers.clear()
        self._pending_marker = ""
        self._marker_cursor = -1
        for pane in self.panes:
            pane.clear_markers()

    def open_alerts_dialog(self, preselect_key=None):
        dlg = AlertDialog(self, preselect_key=preselect_key)
        if dlg.exec() == QDialog.Accepted:
            self.settings["alerts"] = dlg.alerts
            self._save_settings()
            for pane in self.panes:
                self.refresh_pane(pane)

    def edit_single_alert(self, pid_key):
        self.open_alerts_dialog(preselect_key=pid_key)

    def _default_layouts(self):
        return {
            "Daily Health Check": {
                "panes": [
                    {"title": "Temperatures", "pids": [{"key": "COOLANT", "axis": "L"}, {"key": "OIL_TEMP", "axis": "L"}, {"key": "IAT", "axis": "L"}, {"key": "MATH_OIL_COOL_DELTA", "axis": "R"}]},
                    {"title": "Charging & RPM", "pids": [{"key": "VOLTS", "axis": "L"}, {"key": "RPM", "axis": "R"}]},
                ],
                "pins": ["COOLANT", "OIL_TEMP", "VOLTS"],
            },
            "WOT Pull & Timing": {
                "panes": [
                    {"title": "RPM & Spark Advance", "pids": [{"key": "RPM", "axis": "L"}, {"key": "TIMING", "axis": "R"}]},
                    {"title": "Throttle, Load & Manifold", "pids": [{"key": "THROTTLE", "axis": "L"}, {"key": "LOAD", "axis": "L"}, {"key": "MAP", "axis": "R"}]},
                ],
                "pins": ["RPM", "TIMING", "THROTTLE"],
            },
            "Fuel Trims (V6 / V8)": {
                "panes": [
                    {"title": "Bank 1 Fuel Trims", "pids": [{"key": "STFT1", "axis": "L"}, {"key": "LTFT1", "axis": "L"}, {"key": "MATH_TOT_FT1", "axis": "L"}]},
                    {"title": "Bank 2 & Bank Delta", "pids": [{"key": "STFT2", "axis": "L"}, {"key": "LTFT2", "axis": "L"}, {"key": "MATH_TOT_FT2", "axis": "L"}, {"key": "MATH_BANK_DELTA", "axis": "R"}]},
                ],
                "pins": ["MATH_TOT_FT1", "MATH_TOT_FT2", "MATH_BANK_DELTA"],
            },
            "Fuel Trims & O2 (4-Cyl)": {
                "panes": [
                    {"title": "Bank 1 Fuel Trims", "pids": [{"key": "STFT1", "axis": "L"}, {"key": "LTFT1", "axis": "L"}, {"key": "MATH_TOT_FT1", "axis": "L"}]},
                    {"title": "O2 Sensors & Lambda", "pids": [{"key": "O2_B1S1", "axis": "L"}, {"key": "O2_B1S2", "axis": "L"}, {"key": "CMD_EQ", "axis": "R"}]},
                ],
                "pins": ["MATH_TOT_FT1", "CMD_EQ"],
            },
            "Idle & Vacuum Leak Check": {
                "panes": [
                    {"title": "Idle Stability & Vacuum", "pids": [{"key": "RPM", "axis": "L"}, {"key": "MATH_VAC_BOOST", "axis": "R"}]},
                    {"title": "Short-Term Trims & Throttle", "pids": [{"key": "STFT1", "axis": "L"}, {"key": "STFT2", "axis": "L"}, {"key": "THROTTLE", "axis": "R"}]},
                ],
                "pins": ["RPM", "MATH_VAC_BOOST"],
            },
            "Catalyst & O2 Health": {
                "panes": [
                    {"title": "Bank 1 O2 & Catalyst", "pids": [{"key": "O2_B1S1", "axis": "L"}, {"key": "O2_B1S2", "axis": "L"}, {"key": "CAT_B1S1", "axis": "R"}]},
                    {"title": "Bank 2 O2 & Catalyst", "pids": [{"key": "O2_B2S1", "axis": "L"}, {"key": "O2_B2S2", "axis": "L"}, {"key": "CAT_B2S1", "axis": "R"}]},
                ],
                "pins": ["CAT_B1S1", "CAT_B2S1"],
            },
        }

    def _load_layouts(self):
        try:
            if os.path.exists(LAYOUTS_PATH):
                with open(LAYOUTS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
        return self._default_layouts()

    def _save_layouts(self):
        try:
            with open(LAYOUTS_PATH, "w", encoding="utf-8") as f:
                json.dump(self.layouts, f, indent=2)
        except Exception:
            pass

    def rebuild_layouts_menu(self):
        self.layouts_menu.clear()
        for name in sorted(self.layouts.keys()):
            self.layouts_menu.addAction(name, lambda checked=False, n=name: self.load_layout(n))
        self.layouts_menu.addSeparator()
        self.layouts_menu.addAction("Save Current Layout...", self.save_current_layout)
        self.layouts_menu.addAction("Add / Reset Starter Layouts", self.restore_starter_layouts)
        self.layouts_menu.addAction("Delete Layout...", self.delete_layout)

    def restore_starter_layouts(self):
        self.layouts.update(self._default_layouts())
        self._save_layouts()
        self.rebuild_layouts_menu()
        self.status_lbl.setText("Starter layouts added/updated (your custom layouts were kept).")

    def save_current_layout(self):
        name, ok = QInputDialog.getText(self, "Save Dashboard Layout", "Layout name:")
        name = name.strip()
        if not ok or not name:
            return
        pane_specs = []
        for pane in self.panes:
            pane_specs.append({
                "title": pane.pane_title,
                "pids": [{"key": k, "axis": e["axis"]} for k, e in pane.curves.items()],
            })
        self.layouts[name] = {"panes": pane_specs, "pins": list(self.pinned_bar.tiles.keys())}
        self._save_layouts()
        self.rebuild_layouts_menu()
        self.status_lbl.setText(f"Saved layout '{name}'")

    def load_layout(self, name):
        spec = self.layouts.get(name)
        if not spec:
            return
        for pane in list(self.panes):
            if pane.floating_window is not None:
                win = pane.floating_window
                win._redocked = True
                if win in self.floating_windows:
                    self.floating_windows.remove(win)
                pane.floating_window = None
                win.close()
            pane.setParent(None)
            pane.deleteLater()
        self.panes.clear()

        for k in list(self.pinned_bar.tiles.keys()):
            self.pinned_bar.remove_pin(k)
        for pk in spec.get("pins", []):
            if pk in self.pid_registry or pk in self.log_labels:
                self.pinned_bar.add_pin(pk)

        pane_list = spec.get("panes") or [{"pids": []}]
        for pspec in pane_list:
            pane = self.add_graph_pane(title=pspec.get("title"))
            for item in pspec.get("pids", []):
                k = item.get("key")
                if k in self.pid_registry or k in self.log_labels:
                    pane.add_pid(k, axis=item.get("axis"))
        self.sync_active_pids()
        self.status_lbl.setText(f"Loaded layout '{name}'")

    def delete_layout(self):
        names = sorted(self.layouts.keys())
        if not names:
            return
        name, ok = QInputDialog.getItem(self, "Delete Layout", "Choose layout to delete:", names, 0, False)
        if ok and name in self.layouts:
            del self.layouts[name]
            self._save_layouts()
            self.rebuild_layouts_menu()
            self.status_lbl.setText(f"Deleted layout '{name}'")

    def trigger_discovery(self):
        if not self.worker or not self.worker.isRunning():
            QMessageBox.information(
                self, "Connect First", "Connect your OBD adapter (key in RUN or idling in Park) before running Discover 21xx."
            )
            return
        if self.discovering:
            self.worker.cancel_discovery()
            self.discover_action.setText("Stopping Discovery...")
            return

        mods = ", ".join(f"{m[0]} ({m[2]})" for m in self.current_brand_cfg()["modules"])
        if not self.worker.sim_mode:
            reply = QMessageBox.question(
                self,
                "Auto-Discover Service 21 PIDs?",
                f"Run a read-only sweep of 2100–21FF on {mods}?\n\n"
                "Make sure the car is parked (takes ~25–45 seconds). Live graphing pauses briefly during the sweep.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        self.discovering = True
        self.discover_action.setText("■ Stop Discovery")
        self.worker.request_discovery()

    def _on_discovery_finished(self, entries):
        self.discovering = False
        self.discover_action.setText("🔍 Discover 21xx (Auto-Sweep)")
        dlg = DiscoveryDialog(self, entries)
        self.active_discovery_dlg = dlg
        dlg.exec()
        self.active_discovery_dlg = None

    def _on_diff_finished(self, diff_entries):
        if self.active_discovery_dlg is not None:
            self.active_discovery_dlg.apply_diff_results(diff_entries)

    def _on_dtcs_cleared(self, ok, msg):
        if ok:
            self.dtc_tab.display_dtcs([])
            self.mode06_tab.clear_results("Misfires / monitors reset — click 'Read Monitors' to verify.")
            QMessageBox.information(self, "Reset Complete", msg)
        else:
            QMessageBox.warning(self, "Reset Failed", msg)

    def append_debug_line(self, line):
        self.debug_lines.append(line)
        if len(self.debug_lines) > 400:
            self.debug_lines = self.debug_lines[-400:]

    def show_debug_log(self):
        t = self.current_theme()
        dlg = QDialog(self)
        dlg.setWindowTitle("Adapter Debug Log")
        dlg.resize(700, 420)
        dlg.setStyleSheet(f"QDialog {{ background: {t['bg']}; color: {t['text']}; }}")
        lay = QVBoxLayout(dlg)
        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Consolas", 10))
        txt.setStyleSheet(f"background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']};")
        txt.setPlainText("\n".join(self.debug_lines) if self.debug_lines else "No adapter messages yet. Click Connect OBD first.")
        lay.addWidget(txt)

        row = QHBoxLayout()
        copy_btn = QPushButton("Copy Log")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(txt.toPlainText()))
        row.addWidget(copy_btn)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dlg.accept)
        row.addStretch()
        row.addWidget(close_btn)
        lay.addLayout(row)
        dlg.exec()

    def get_channel_short_name(self, key):
        if key in self.pid_registry:
            return self.pid_registry[key]["name"]
        return self.log_labels.get(key, key or "")

    def get_channel_unit(self, key):
        if key in self.pid_registry:
            raw_u = self.pid_registry[key].get("unit", "")
            return convert_unit_label(raw_u, self.settings.get("unit_system", "imperial"))
        return ""

    def get_channel_label(self, key):
        if key in self.pid_registry:
            p = self.pid_registry[key]
            u = self.get_channel_unit(key)
            return f"{p['name']} ({u})" if u else p["name"]
        return self.log_labels.get(key, key or "")

    def _load_custom_math_defs(self):
        try:
            if os.path.exists(CUSTOM_MATH_PATH):
                with open(CUSTOM_MATH_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def _save_custom_math_defs(self):
        try:
            with open(CUSTOM_MATH_PATH, "w", encoding="utf-8") as f:
                json.dump(self.custom_math_defs, f, indent=2)
        except Exception:
            pass

    def _register_custom_math_pids(self):
        for key, d in self.custom_math_defs.items():
            deps_map = d.get("deps_map") or {}
            self.pid_registry[key] = {
                "cat": "Math",
                "hdr": "MATH",
                "rax": "",
                "cmd": "MATH",
                "math": True,
                "deps": [v for v in deps_map.values() if v],
                "deps_map": deps_map,
                "name": d.get("name", key),
                "unit": d.get("unit", ""),
                "calc": make_custom_math_fn(d.get("expr", "X")),
            }

    def open_custom_pid_math_dialog(self):
        dlg = CustomPidMathDialog(self)
        dlg.exec()

    def toggle_filters_panel(self, checked):
        show = bool(checked)
        self.filters_panel.setVisible(show)
        self.filters_toggle_btn.setText("Filters ▾" if show else "Filters ▸")

    def on_group_dupes_toggled(self, *_):
        self.settings["group_duplicate_pids"] = self.group_dupes_cb.isChecked()
        self._save_settings()
        self.populate_pid_list()

    def reset_pid_filters(self):
        self.search_box.clear()
        self.working_only_cb.setChecked(False)
        self.source_filter_combo.setCurrentIndex(0)
        self.module_filter_combo.setCurrentIndex(0)
        self.populate_pid_list()

    def _refresh_module_filter_options(self):
        cur = self.module_filter_combo.currentData()
        mods = sorted({v.get("hdr", "7DF").upper() for v in self.pid_registry.values()})
        if self.log_labels:
            mods.append("CSV")
        self.module_filter_combo.blockSignals(True)
        self.module_filter_combo.clear()
        self.module_filter_combo.addItem("All Modules", "all")
        for m in mods:
            lbl = "7DF (Standard OBD-II)" if m == "7DF" else ("MATH (Calculated)" if m == "MATH" else m)
            self.module_filter_combo.addItem(lbl, m)
        idx = self.module_filter_combo.findData(cur)
        if idx >= 0:
            self.module_filter_combo.setCurrentIndex(idx)
        self.module_filter_combo.blockSignals(False)

    def _variant_short_label(self, key, meta):
        is_ok = key in self.supported_pids
        mark = "✓ " if is_ok else ""
        hdr = meta.get("hdr", "7DF").upper()
        cmd = meta.get("cmd", "").upper()
        unit = convert_unit_label(meta.get("unit", ""), self.settings.get("unit_system", "imperial"))
        src = "OBD" if (hdr == "7DF" and cmd.startswith("01")) else f"{hdr} {cmd}"
        if unit:
            return f"{mark}{unit} ({src})"
        return f"{mark}{src}"

    def populate_pid_list(self):
        self._refresh_module_filter_options()
        t = self.current_theme()
        self.pid_list.clear()

        text = self.search_box.text().lower().strip()
        working_only = self.working_only_cb.isChecked()
        source_flt = self.source_filter_combo.currentData() or "all"
        mod_flt = self.module_filter_combo.currentData() or "all"
        group_dupes = self.group_dupes_cb.isChecked()

        matched_keys = []
        for k, v in self.pid_registry.items():
            is_ok = k in self.supported_pids
            if working_only and not is_ok:
                continue
            src_type = pid_source_type(v)
            if source_flt != "all" and src_type != source_flt:
                continue
            hdr = v.get("hdr", "7DF").upper()
            if mod_flt != "all" and hdr != mod_flt:
                continue
            search_blob = f"{v['name']} {v.get('unit', '')} {hdr} {v.get('cmd', '')} {src_type}".lower()
            if text and text not in search_blob:
                continue
            matched_keys.append(k)

        if group_dupes:
            groups = {}
            for k in matched_keys:
                v = self.pid_registry[k]
                gkey, gdisp = normalize_pid_group(v["name"])
                if v.get("math"):
                    gkey = f"math::{k}"
                    gdisp = v["name"]
                grp = groups.setdefault(gkey, {"disp": gdisp, "keys": []})
                grp["keys"].append(k)

            def _grp_sort(item):
                g = item[1]
                any_ok = any(k in self.supported_pids for k in g["keys"])
                return (0 if any_ok else 1, g["disp"].lower())

            for gkey, grp in sorted(groups.items(), key=_grp_sort):
                keys = sorted(
                    grp["keys"],
                    key=lambda k: (0 if k in self.supported_pids else 1, self.pid_registry[k].get("hdr", ""), self.pid_registry[k].get("cmd", "")),
                )
                if len(keys) == 1:
                    k = keys[0]
                    v = self.pid_registry[k]
                    is_ok = k in self.supported_pids
                    mark = "[✓] " if is_ok else ""
                    hdr_tag = f"[{v['hdr']}] " if v.get("hdr", "7DF") != "7DF" else ""
                    unit_str = f" ({v['unit']})" if v["unit"] else ""
                    item = QListWidgetItem(f"{mark}{hdr_tag}{v['name']}{unit_str}")
                    item.setData(Qt.UserRole, k)
                    if is_ok:
                        item.setForeground(QColor(t["ok_text"]))
                    self.pid_list.addItem(item)
                else:
                    pref_k = self.selected_group_variants.get(gkey)
                    sel_k = pref_k if pref_k in keys else keys[0]
                    variants = []
                    for k in keys:
                        v = self.pid_registry[k]
                        short_lbl = self._variant_short_label(k, v)
                        full_tip = f"{v['name']} ({v.get('unit', '')}) [{v.get('hdr', '7DF')} {v.get('cmd', '')}]"
                        variants.append((k, short_lbl, full_tip))
                    item = QListWidgetItem()
                    item.setSizeHint(QSize(0, 34))
                    item.setData(Qt.UserRole, sel_k)
                    self.pid_list.addItem(item)
                    row_w = PidGroupRowWidget(grp["disp"], variants, sel_k, self.pid_list, item, self, gkey)
                    self.pid_list.setItemWidget(item, row_w)
        else:
            matched_keys.sort(key=lambda k: (0 if k in self.supported_pids else 1, self.pid_registry[k]["name"].lower()))
            for k in matched_keys:
                v = self.pid_registry[k]
                is_ok = k in self.supported_pids
                mark = "[✓] " if is_ok else ""
                hdr_tag = f"[{v['hdr']}] " if v.get("hdr", "7DF") != "7DF" else ""
                unit_str = f" ({v['unit']})" if v["unit"] else ""
                item = QListWidgetItem(f"{mark}{hdr_tag}{v['name']}{unit_str}")
                item.setData(Qt.UserRole, k)
                if is_ok:
                    item.setForeground(QColor(t["ok_text"]))
                self.pid_list.addItem(item)

        if source_flt in ("all", "CSV") and mod_flt in ("all", "CSV"):
            for k, label in sorted(self.log_labels.items(), key=lambda x: x[1].lower()):
                if text and text not in label.lower():
                    continue
                item = QListWidgetItem(f"[CSV] {label}")
                item.setData(Qt.UserRole, k)
                self.pid_list.addItem(item)

        self.working_only_cb.setText(f"✓ Working Only ({len(self.supported_pids)})")

    def on_supported_found(self, keys):
        self.supported_pids = set(keys)
        for mk, mv in self.pid_registry.items():
            if mv.get("math"):
                deps = [actual for _, actual in self._resolve_math_deps(mk)]
                if deps and all(d in self.supported_pids for d in deps):
                    self.supported_pids.add(mk)
        self.populate_pid_list()
        self.sync_active_pids()

    def trigger_pid_scan(self):
        if self.worker and self.worker.isRunning() and not self.worker.sim_mode:
            self.worker.request_full_scan()
        else:
            QMessageBox.information(self, "Connect First", "Connect your OBD adapter with the key in RUN or the engine idling first.")

    def filter_pid_list(self, *_):
        self.populate_pid_list()

    def refresh_ports(self):
        self.port_combo.clear()
        pref = normalize_port_name(self.settings.get("default_port", "AUTO"))
        auto_sel = bool(self.settings.get("auto_select_port", True))
        ports = list(serial.tools.list_ports.comports())

        if not ports:
            self.port_combo.addItem("No serial ports found", None)
            return

        scored = []
        for p in ports:
            sc, tag = score_com_port(p, preferred_port=pref)
            scored.append((sc, tag, p))

        if auto_sel:
            scored.sort(key=lambda item: (-item[0], item[2].device))

        for sc, tag, p in scored:
            tag_str = f" {tag}" if tag else ""
            self.port_combo.addItem(f"{p.device}{tag_str} - {p.description}", p.device)

        if auto_sel and pref and pref != "AUTO":
            for idx in range(self.port_combo.count()):
                if (self.port_combo.itemData(idx) or "").lower() == pref.lower():
                    self.port_combo.setCurrentIndex(idx)
                    break

    def _on_connected_ok(self, port):
        norm_port = normalize_port_name(port)
        if norm_port and norm_port != "AUTO" and norm_port.lower() != self.settings.get("default_port", "").lower():
            self.settings["default_port"] = norm_port
            self._save_settings()

    def add_graph_pane(self, title=None):
        pane_title = title.strip() if isinstance(title, str) and title.strip() else f"Graph {len(self.panes) + 1}"
        pane = GraphPane(pane_title, self)
        pane.pid_changed.connect(self.sync_active_pids)
        pane.pane_closed.connect(self.remove_graph_pane)
        pane.apply_lock_state()
        for mt, mlabel in self.event_markers:
            pane.add_marker(mt, mlabel)
        if self.panes:
            pane.pi.setXLink(self.panes[0].pi)
        self.panes.append(pane)
        self.panes_layout.insertWidget(self.panes_layout.count() - 1, pane)
        self._update_pane_reorder_buttons()
        return pane

    def remove_graph_pane(self, pane):
        if len(self.panes) <= 1:
            return
        self.panes.remove(pane)
        pane.setParent(None)
        pane.deleteLater()
        for p in self.panes:
            p.pi.setXLink(None)
        if len(self.panes) > 1:
            for other in self.panes[1:]:
                other.pi.setXLink(self.panes[0].pi)
        self._update_pane_reorder_buttons()
        self.sync_active_pids()

    def on_pid_double_click(self, item):
        if self.panes:
            idx = self.tabs.indexOf(self.graphs_tab)
            if idx >= 0:
                self.tabs.setCurrentIndex(idx)
            self.panes[0].add_pid(item.data(Qt.UserRole))

    def get_all_active_pids(self):
        active = set(self.pinned_bar.tiles.keys())
        for p in self.panes:
            active.update(p.curves.keys())
        map_visible = (self.tabs.currentWidget() is self.heatmap_tab) or (self.heatmap_tab in self.floating_tabs)
        active.update(self.heatmap_tab.required_pids(map_visible))
        return sorted(active)

    def _resolve_math_deps(self, key):
        meta = self.pid_registry.get(key)
        if not meta or not meta.get("math"):
            return []
        if meta.get("deps_map"):
            return [(slot, actual) for slot, actual in meta["deps_map"].items() if actual]
        active_now = set(self.get_all_active_pids())
        resolved = []
        for d in meta.get("deps", []):
            if d == "OIL_TEMP":
                chosen = None
                for pk in sorted(active_now):
                    pv = self.pid_registry.get(pk)
                    if pv and not pv.get("math") and "oil temp" in pv.get("name", "").lower():
                        if not self.supported_pids or pk in self.supported_pids:
                            chosen = pk
                            break
                if chosen is None and (not self.supported_pids or "OIL_TEMP" in self.supported_pids):
                    chosen = "OIL_TEMP"
                if chosen is None:
                    for pk, pv in self.pid_registry.items():
                        if not pv.get("math") and "oil temp" in pv.get("name", "").lower() and pk in self.supported_pids:
                            chosen = pk
                            break
                resolved.append((d, chosen or "OIL_TEMP"))
            else:
                resolved.append((d, d))
        return resolved

    def get_physical_active_pids(self):
        phys = set()
        for k in self.get_all_active_pids():
            meta = self.pid_registry.get(k)
            if not meta:
                continue
            if meta.get("math"):
                for _, dep_key in self._resolve_math_deps(k):
                    if dep_key in self.pid_registry and not self.pid_registry[dep_key].get("math"):
                        phys.add(dep_key)
            else:
                phys.add(k)
        return sorted(phys)

    def sync_active_pids(self, *_):
        if self.worker:
            self.worker.set_active_pids(self.get_physical_active_pids())

    def toggle_connection(self, sim=False):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
            self.worker = None
            self.discovering = False
            self._hz_times.clear()
            self.hz_lbl.setText("")
            self.discover_action.setText("🔍 Discover 21xx (Auto-Sweep)")
            self.connect_btn.setText("Connect OBD")
            self.sim_action.setText("Demo Simulation")
            self.set_graph_paused(False)
            return

        port = self.port_combo.currentData()
        if not sim and not port:
            QMessageBox.warning(
                self, "No Port", "No COM port selected. Pair your Bluetooth adapter or plug in your USB adapter, then click Auto-Find."
            )
            return

        self.set_graph_paused(False)
        self.time_offset = 0.0
        self._reset_time_on_next = True
        self._pause_started = None
        self.debug_lines.clear()
        self.clear_all_data()

        self._hz_times.clear()
        self.hz_lbl.setText("")
        self.worker = OBDWorker(
            self.pid_registry,
            self.current_brand_cfg(),
            port=port,
            baud=self.current_baud,
            sim_mode=sim,
            fast_multi_pid=bool(self.settings.get("fast_multi_pid", True)),
            unit_system=self.settings.get("unit_system", "imperial"),
        )
        self.worker.set_active_pids(self.get_physical_active_pids())
        self.worker.data_ready.connect(self.on_new_data)
        self.worker.status_changed.connect(self.status_lbl.setText)
        self.worker.supported_found.connect(self.on_supported_found)
        self.worker.debug_line.connect(self.append_debug_line)
        self.worker.connected_ok.connect(self._on_connected_ok)
        self.worker.discovery_finished.connect(self._on_discovery_finished)
        self.worker.diff_finished.connect(self._on_diff_finished)
        self.worker.dtcs_ready.connect(self.dtc_tab.display_dtcs)
        self.worker.dtcs_cleared.connect(self._on_dtcs_cleared)
        self.worker.readiness_ready.connect(self.dtc_tab.display_readiness)
        self.worker.freeze_frame_ready.connect(self.dtc_tab.display_freeze_frame)
        self.worker.mode06_ready.connect(self.mode06_tab.display_results)
        self.worker.error_occurred.connect(self._on_worker_error)
        self.worker.start()

        if sim:
            self.sim_action.setText("Stop Demo Simulation")
            self.connect_btn.setText("Stop Sim")
        else:
            self.connect_btn.setText("Disconnect")

    def _on_worker_error(self, msg):
        self.discovering = False
        self._hz_times.clear()
        self.hz_lbl.setText("")
        self.discover_action.setText("🔍 Discover 21xx (Auto-Sweep)")
        self.connect_btn.setText("Connect OBD")
        self.sim_action.setText("Demo Simulation")
        QMessageBox.critical(self, "Connection Error", msg)

    def on_new_data(self, t, sample):
        if self.graph_paused:
            return
        if self._reset_time_on_next:
            self.time_offset = t
            self._reset_time_on_next = False
        plot_t = max(0.0, t - self.time_offset)
        if self.sample_rows and plot_t <= self.sample_rows[-1][0]:
            plot_t = self.sample_rows[-1][0] + 0.05

        sample = dict(sample)
        for mk in self.get_all_active_pids():
            meta = self.pid_registry.get(mk)
            if not meta or not meta.get("math"):
                continue
            vals = {}
            ok = True
            for slot, actual in self._resolve_math_deps(mk):
                if actual in sample:
                    vals[slot] = sample[actual]
                elif actual in self.series and self.series[actual][1]:
                    vals[slot] = self.series[actual][1][-1]
                else:
                    ok = False
                    break
            if ok:
                try:
                    sample[mk] = round(float(meta["calc"](vals)), 3)
                except Exception:
                    sample.pop(mk, None)
            else:
                sample.pop(mk, None)

        unit_sys = self.settings.get("unit_system", "imperial")
        if unit_sys != "imperial":
            for k in list(sample.keys()):
                meta = self.pid_registry.get(k)
                if meta:
                    sample[k] = convert_value_between_systems(meta, sample[k], "imperial", unit_sys)

        now = time.time()
        self._hz_times.append(now)
        cutoff = now - 3.0
        while self._hz_times and self._hz_times[0] < cutoff:
            self._hz_times.pop(0)
        if now - self._last_hz_update >= 0.45 and len(self._hz_times) >= 2:
            span = max(0.2, self._hz_times[-1] - self._hz_times[0])
            self.hz_lbl.setText(f"{(len(self._hz_times) - 1) / span:.1f} Hz")
            self._last_hz_update = now

        self.sample_rows.append((plot_t, dict(sample)))
        for k, v in sample.items():
            ts, vs = self.series.setdefault(k, ([], []))
            ts.append(plot_t)
            vs.append(v)

        self.heatmap_tab.ingest_sample(sample)

        if self.pinned_bar.isVisible():
            self.pinned_bar.update_values(sample)

        for pane in self.panes:
            self.refresh_pane(pane)

        win_s = int(self.window_combo.currentData() or 0)
        if win_s > 0 and not self.graph_unlocked and self.panes:
            self.panes[0].pi.setXRange(max(0.0, plot_t - win_s), max(float(win_s), plot_t), padding=0.02)

        if self.recording and self.csv_writer:
            marker_txt = self._pending_marker
            self._pending_marker = ""
            row = [round(plot_t, 3)] + [sample.get(h, "") for h in self.csv_headers] + [marker_txt]
            self.csv_writer.writerow(row)
            self._csv_row_count += 1
            if self._csv_row_count % 10 == 0 or (now - self._last_csv_flush) >= 2.0:
                try:
                    self.csv_file.flush()
                    self._last_csv_flush = now
                except Exception:
                    pass

    def refresh_pane(self, pane):
        for k, entry in pane.curves.items():
            if k in self.series:
                ts, vs = self.series[k]
                entry["item"].setData(ts, vs)
                if vs:
                    pane.update_chip_alert(k, vs[-1])
        pane.update_window_stats(force=False)

    def toggle_recording(self):
        if not self.recording:
            active = self.get_all_active_pids()
            if not active:
                QMessageBox.information(self, "No PIDs Selected", "Drag at least one PID into a graph pane first.")
                return
            default_name = f"obd_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            path, _ = QFileDialog.getSaveFileName(self, "Save Live Log CSV", default_name, "CSV Files (*.csv)")
            if not path:
                return
            self.csv_headers = active
            self.csv_file = open(path, "w", newline="", encoding="utf-8")
            self.csv_writer = csv.writer(self.csv_file)
            self.csv_writer.writerow(["Time_s"] + [self.get_channel_label(h) for h in self.csv_headers] + ["Event_Marker"])
            self.csv_file.flush()
            self._csv_row_count = 0
            self._last_csv_flush = time.time()
            self.recording = True
            self.record_btn.setText("■ Stop Recording")
        else:
            self.recording = False
            if self.csv_file:
                self.csv_file.close()
                self.csv_file = None
            self.csv_writer = None
            self.record_btn.setText("● Record CSV")

    def _load_obdb_file(self, path):
        added = 0
        with open(path, "r", encoding="utf-8-sig") as f:
            doc = json.load(f)
        for c in doc.get("commands", []):
            hdr = str(c.get("hdr", "7DF")).upper().strip()
            rax = str(c.get("rax", "")).upper().strip()
            cmd_obj = c.get("cmd", {})
            if not isinstance(cmd_obj, dict) or not cmd_obj:
                continue
            svc, pid_hex = next(iter(cmd_obj.items()))
            cmd_str = f"{svc}{pid_hex}".replace(" ", "").upper()
            for sig in c.get("signals", []):
                sig_id = sig.get("id") or f"{cmd_str}_{added}"
                name = sig.get("name", sig_id)
                sig_path = sig.get("path", "")
                fmt = sig.get("fmt") or {}
                raw_unit = str(fmt.get("unit", ""))
                unit = "°F" if raw_unit.lower() == "celsius" else raw_unit
                self.pid_registry[sig_id] = {
                    "cat": classify_category(name, hdr, sig_path),
                    "hdr": hdr,
                    "rax": rax,
                    "cmd": cmd_str,
                    "name": name,
                    "unit": unit,
                    "fn": make_obdb_fn(fmt),
                }
                added += 1
        return added

    def import_obdb_json(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, f"Select OBDb Signalset JSON for {self.current_brand_name()}", "", "JSON Files (*.json)"
        )
        if not paths:
            return
        total = 0
        try:
            for path in paths:
                total += self._load_obdb_file(path)
                self._save_to_brand_packs(path)
            self.populate_pid_list()
            self.heatmap_tab.refresh_channel_lists()
            QMessageBox.information(
                self,
                "OBDb Imported",
                f"Imported & saved {total} signals under '{self.current_brand_name()}'.\n"
                "Connect with the key in RUN or engine idling, then click 'Scan Loaded PIDs' to flag working channels with [✓].",
            )
        except Exception as e:
            QMessageBox.critical(self, "JSON Error", f"Failed to parse OBDb JSON:\n{e}")

    def _load_custom_csv_file(self, path):
        added = 0
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = (row.get("Key") or "").strip()
                cmd = (row.get("Command") or "").strip().replace(" ", "")
                formula = (row.get("Formula") or "A").strip()
                if not key or not cmd:
                    continue
                hdr = (row.get("Header") or "7E0").strip().upper()
                name = (row.get("Name") or key).strip()
                cat = (row.get("Category") or "").strip() or classify_category(name, hdr)
                self.pid_registry[key] = {
                    "cat": cat if cat in CATEGORIES else classify_category(name, hdr),
                    "hdr": hdr,
                    "rax": (row.get("Rax") or "").strip().upper(),
                    "cmd": cmd.upper(),
                    "name": name,
                    "unit": (row.get("Unit") or "").strip(),
                    "fn": make_formula_fn(formula),
                }
                added += 1
        return added

    def load_custom_pids_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, f"Load Custom PIDs CSV for {self.current_brand_name()}", "", "CSV Files (*.csv)"
        )
        if not path:
            return
        try:
            added = self._load_custom_csv_file(path)
            self._save_to_brand_packs(path)
            self.populate_pid_list()
            self.heatmap_tab.refresh_channel_lists()
            QMessageBox.information(
                self, "Custom PIDs Loaded", f"Loaded & saved {added} custom PIDs under '{self.current_brand_name()}'."
            )
        except Exception as e:
            QMessageBox.critical(self, "CSV Error", f"Failed to load custom PIDs:\n{e}")

    def _apply_patch_payload(self, src, payload):
        src = src.replace("\r\n", "\n")
        ops = payload.get("ops", [])
        if not isinstance(ops, list) or not ops:
            raise ValueError("Patch JSON is missing an 'ops' list.")

        new_ver = payload.get("version")
        if new_ver:
            src = re.sub(r'^APP_VERSION\s*=\s*"[^"]*"', f'APP_VERSION = "{new_ver}"', src, count=1, flags=re.MULTILINE)

        for idx, op in enumerate(ops, start=1):
            action = op.get("action", "replace")
            if action == "replace":
                find = op["find"].replace("\r\n", "\n")
                repl = op["replace"].replace("\r\n", "\n")
                n = src.count(find)
                if n != 1:
                    raise ValueError(f"Op #{idx} (replace): expected 1 match, found {n}.")
                src = src.replace(find, repl, 1)
            elif action == "replace_between":
                start = op["start"].replace("\r\n", "\n")
                end = op["end"].replace("\r\n", "\n")
                repl = op["replace"].replace("\r\n", "\n")
                if src.count(start) != 1:
                    raise ValueError(f"Op #{idx} (replace_between): start anchor not uniquely found.")
                i_start = src.index(start)
                i_end = src.find(end, i_start + len(start))
                if i_end == -1:
                    raise ValueError(f"Op #{idx} (replace_between): end anchor not found after start.")
                cut_end = i_end + len(end) if op.get("include_end", False) else i_end
                src = src[:i_start] + repl + src[cut_end:]
            elif action == "insert_after":
                anchor = op["anchor"].replace("\r\n", "\n")
                text = op["text"].replace("\r\n", "\n")
                if src.count(anchor) != 1:
                    raise ValueError(f"Op #{idx} (insert_after): anchor not uniquely found.")
                src = src.replace(anchor, anchor + text, 1)
            elif action == "insert_before":
                anchor = op["anchor"].replace("\r\n", "\n")
                text = op["text"].replace("\r\n", "\n")
                if src.count(anchor) != 1:
                    raise ValueError(f"Op #{idx} (insert_before): anchor not uniquely found.")
                src = src.replace(anchor, text + anchor, 1)
            else:
                raise ValueError(f"Op #{idx}: unknown action '{action}'.")
        return src

    def update_from_clipboard(self):
        raw = QApplication.clipboard().text().strip()
        if not raw:
            QMessageBox.warning(self, "Clipboard Empty", "Copy an update patch or full code from chat first, then click this button.")
            return

        if raw.startswith("```"):
            lines = raw.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            raw = "\n".join(lines).strip()

        target_py = os.path.join(APP_DIR, "obd_workbench.py") if IS_FROZEN else os.path.abspath(__file__)
        new_code = None
        prompt_desc = ""

        # Mode A: Lightweight JSON Patch (obd_patch)
        if raw.startswith("{"):
            try:
                payload = json.loads(raw)
            except Exception:
                payload = None
            if isinstance(payload, dict) and payload.get("obd_patch") == 1:
                if not os.path.exists(target_py):
                    QMessageBox.critical(self, "Source Not Found", f"Cannot patch because {target_py} was not found.")
                    return
                try:
                    with open(target_py, "r", encoding="utf-8") as f:
                        old_src = f.read()
                    new_code = self._apply_patch_payload(old_src, payload)
                except Exception as e:
                    QMessageBox.critical(self, "Patch Failed", f"Could not apply patch (your app was NOT changed):\n{e}")
                    return
                ver_txt = f" -> v{payload['version']}" if payload.get("version") else ""
                summary = payload.get("summary", "Section update")
                prompt_desc = f"Patch{ver_txt} ({len(payload.get('ops', []))} change(s)): {summary}"

        # Mode B: Full Python file replacement (backwards compatible)
        if new_code is None:
            if "class OBDWorkbench" not in raw:
                QMessageBox.warning(
                    self,
                    "Not an Update",
                    "Clipboard doesn't look like an OBD Workbench patch JSON or full Python file.\nCopy the full code block first.",
                )
                return
            new_code = raw
            prompt_desc = f"Full file update ({len(new_code.splitlines())} lines)"

        try:
            ast.parse(new_code)
        except SyntaxError as e:
            QMessageBox.critical(
                self,
                "Syntax Error Detected",
                f"Python syntax error on line {e.lineno} — update aborted so your current app stays safe.\nRe-copy the full block and try again.",
            )
            return

        reply = QMessageBox.question(
            self,
            "Apply Update?",
            f"{prompt_desc}\n\nBack up current file and write update to:\n{target_py}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            if os.path.exists(target_py):
                shutil.copy2(target_py, target_py + ".bak")
            with open(target_py, "w", encoding="utf-8") as f:
                f.write(new_code.rstrip() + "\n")
        except Exception as e:
            QMessageBox.critical(self, "Write Error", f"Could not save update:\n{e}")
            return

        if IS_FROZEN:
            QMessageBox.information(
                self,
                "Update Saved",
                "Saved updated obd_workbench.py next to this .exe.\n"
                "• For instant updates, launch using Run_OBD_Workbench.bat.\n"
                "• To rebuild a portable .exe, double-click Build_EXE.bat.",
            )
            return

        self._closing_app = True
        for win in list(self.floating_windows):
            win._redocked = True
            win.close()
        if self.recording:
            self.toggle_recording()
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()

        subprocess.Popen([sys.executable, target_py], cwd=APP_DIR)
        QApplication.quit()

    def open_csv_log(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open CSV Log", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                rows = list(csv.reader(f))
            if len(rows) < 2:
                return
            self.series.clear()
            self.sample_rows.clear()
            self.log_labels.clear()
            self.clear_event_markers()
            headers = rows[0]
            for i, r in enumerate(rows[1:]):
                try:
                    t = float(r[0])
                except ValueError:
                    t = float(i)
                sample = {}
                for col_idx, h in enumerate(headers[1:], start=1):
                    if h.strip() == "Event_Marker":
                        if col_idx < len(r) and r[col_idx].strip():
                            mlabel = r[col_idx].strip()
                            self.event_markers.append((t, mlabel))
                            for pane in self.panes:
                                pane.add_marker(t, mlabel)
                        continue
                    self.log_labels[h] = h
                    if col_idx < len(r):
                        m = re.search(r"-?\d+(\.\d+)?", r[col_idx])
                        if m:
                            val = float(m.group(0))
                            sample[h] = val
                            ts, vs = self.series.setdefault(h, ([], []))
                            ts.append(t)
                            vs.append(val)
                if sample:
                    self.sample_rows.append((t, sample))
            self.populate_pid_list()
            self.heatmap_tab.refresh_channel_lists()
            self.heatmap_tab.rebuild_from_history()
            self.status_lbl.setText(f"Loaded {os.path.basename(path)} ({len(self.sample_rows)} samples)")
        except Exception as e:
            QMessageBox.critical(self, "Open Error", f"Failed to open CSV:\n{e}")

    def export_clean_csv(self):
        if not self.sample_rows:
            QMessageBox.information(self, "No Data", "No data in memory to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Clean Excel CSV", "clean_obd_export.csv", "CSV Files (*.csv)")
        if not path:
            return
        keys = sorted(self.series.keys())
        marker_by_row = {}
        if self.event_markers:
            row_times = [r[0] for r in self.sample_rows]
            for mt, mlabel in self.event_markers:
                idx = bisect.bisect_left(row_times, mt)
                idx = min(max(idx, 0), len(row_times) - 1)
                marker_by_row[idx] = (marker_by_row[idx] + "; " + mlabel) if idx in marker_by_row else mlabel
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Time_s"] + [self.get_channel_label(k) for k in keys] + ["Event_Marker"])
            for idx, (t, sample) in enumerate(self.sample_rows):
                row = [round(t, 3)] + [sample.get(k, "") for k in keys] + [marker_by_row.get(idx, "")]
                writer.writerow(row)
        QMessageBox.information(self, "Exported", f"Saved clean Excel CSV to:\n{path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = OBDWorkbench()
    win.show()
    sys.exit(app.exec())
