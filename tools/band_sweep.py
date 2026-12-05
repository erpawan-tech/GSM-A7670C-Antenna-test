"""Measure signal on each LTE band for one antenna, then restore the module's bands.

Usage:  python band_sweep.py LABEL      (LABEL: none, antenna1, antenna2)
Needs the test sketch on the ESP32. Close the serial monitor first.
"""
import csv
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import serial

PORT = "COM18"
BANDS = [1, 3, 5, 8, 40, 41]
ORIGINAL = 0x000001E200000095  # LTE band mask the module had before testing
SETTLE_S, RECORD_S = 20, 30

READING = re.compile(
    r"CSQ\s+(\d+)/31 \| RSSI\s+(-?\d+) dBm.*?RSRP (-?\d+) dBm.*?RSRQ (-?[\d.]+) dB"
)
CELL = re.compile(r"\+CPSI: (.+)")


def band_command(mask):
    return f"AT+CNBP=0X0000000000000000,0X{mask:016X},0X0000"


def listen(port, seconds):
    end = time.time() + seconds
    while time.time() < end:
        line = port.readline().decode("utf-8", "replace").strip()
        if line:
            yield line


label = sys.argv[1]
out = Path(__file__).resolve().parent.parent / "results" / "sweep"
out.mkdir(parents=True, exist_ok=True)
path = out / f"{label}_{datetime.now():%Y%m%d_%H%M%S}.csv"

port = serial.Serial()
port.port, port.baudrate, port.timeout = PORT, 115200, 1
port.dtr = port.rts = False
port.open()
port.rts = True
time.sleep(0.2)
port.rts = False

with port, path.open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["time", "label", "band", "cell", "csq", "rssi_dbm", "rsrp_dbm", "rsrq_db"])
    list(listen(port, 10))  # let the sketch find the module
    try:
        for band in BANDS:
            port.write((band_command(1 << (band - 1)) + "\n").encode())
            list(listen(port, SETTLE_S))
            cell, groups = "", {}
            for line in listen(port, RECORD_S):
                if m := CELL.search(line):
                    cell = ",".join(m.group(1).split(",")[:8])
                elif (m := READING.search(line)) and f"EUTRAN-BAND{band}," in cell + ",":
                    row = [int(m[1]), int(m[2]), int(m[3]), float(m[4])]
                    groups.setdefault(cell, []).append(row)
                    writer.writerow([datetime.now().isoformat(timespec="seconds"), label, band, cell, *row])
                    f.flush()
            if not groups:
                print(f"band {band:2}: no signal / not registered (last: {cell or 'nothing'})", flush=True)
            for c, rows in groups.items():
                med = lambda i: statistics.median(r[i] for r in rows)
                print(f"band {band:2}: RSRP {med(2):7.1f}  RSRQ {med(3):6.1f}  RSSI {med(1):6.1f}"
                      f"  n={len(rows):2}  cell {c.split(',')[4]}/{c.split(',')[5]}", flush=True)
    finally:
        port.write((band_command(ORIGINAL) + "\n").encode())
        list(listen(port, 6))
        port.write(b"AT+CNBP?\n")
        reply = [l for l in listen(port, 8) if l.startswith("+CNBP:")]
        ok = any(f"{ORIGINAL:016X}" in l.upper() for l in reply)
        print("Bands restored:", "YES" if ok else "NOT CONFIRMED", reply)
print(f"Saved to {path}")
