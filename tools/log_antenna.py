"""Record one antenna test run to CSV.

Usage:  python log_antenna.py ANTENNA [--minutes 5] [--port COM18] [--out results]
Close the serial monitor first; only one program can use the port.
"""
import argparse
import csv
import re
import statistics
import time
from datetime import datetime
from pathlib import Path

import serial

READING = re.compile(
    r"CSQ\s+(\d+)/31 \| RSSI\s+(-?\d+) dBm.*?RSRP (-?\d+) dBm.*?RSRQ (-?[\d.]+) dB"
)
CELL = re.compile(r"\+CPSI: (.+)")

ap = argparse.ArgumentParser()
ap.add_argument("antenna", type=int, help="antenna number, e.g. 1 or 2")
ap.add_argument("--minutes", type=float, default=5)
ap.add_argument("--port", default="COM18")
ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "results"))
args = ap.parse_args()

out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
path = out / f"antenna{args.antenna}_{datetime.now():%Y%m%d_%H%M%S}.csv"

port = serial.Serial()
port.port, port.baudrate, port.timeout = args.port, 115200, 1
port.dtr = port.rts = False
port.open()
port.rts = True  # reset the ESP32 so every run starts the same way
time.sleep(0.2)
port.rts = False

rows, cells = [], set()
end = time.time() + args.minutes * 60
print(f"Antenna {args.antenna}: recording for {args.minutes} min. Do not touch the setup.")
with port, path.open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["time", "antenna", "csq", "rssi_dbm", "rsrp_dbm", "rsrq_db", "cell"])
    cell = ""
    while time.time() < end:
        line = port.readline().decode("utf-8", "replace").strip()
        if m := CELL.search(line):
            # keep system, network, TAC, cell ID, PCI, band, channel (not the signal fields)
            cell = ",".join(m.group(1).split(",")[:8])
            cells.add(cell)
        elif m := READING.search(line):
            row = [int(m[1]), int(m[2]), int(m[3]), float(m[4])]
            rows.append(row + [cell])
            writer.writerow([datetime.now().isoformat(timespec="seconds"), args.antenna, *row, cell])
            f.flush()
            print(line)
        elif "NO SIGNAL" in line or "not responding" in line or "No CSQ" in line:
            print(line)

if not rows:
    raise SystemExit("No readings received. Check module power and wiring.")

# summarise each serving cell separately: different cells/bands are not comparable
for c in sorted(cells):
    group = [r for r in rows if r[4] == c]
    if not group:
        continue
    print(f"\nAntenna {args.antenna}: {len(group)} readings on {c}")
    for name, i in (("RSRP dBm", 2), ("RSRQ dB", 3), ("RSSI dBm", 1)):
        v = [r[i] for r in group]
        print(f"  {name:9} mean {statistics.mean(v):7.1f}  median {statistics.median(v):7.1f}"
              f"  min {min(v):6}  max {max(v):6}")
if len(cells) > 1:
    print("WARNING: the serving cell changed during this run")
print(f"Saved to {path}")
