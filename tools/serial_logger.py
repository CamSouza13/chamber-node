#!/usr/bin/env python3
"""Record node output from USB serial as a canonical chamberlog CSV file.

    python tools/serial_logger.py /dev/ttyACM0 run.csv

The node prints one JSON message per cycle. This script stamps each message
with the computer's UTC clock, because the node has no clock of its own, and
appends the readings to the CSV file. Lines that begin with # are node status
messages and are shown but not stored. Requires pyserial.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Iterable, Iterator

COLUMNS = ("time", "chamber_id", "variable", "value", "unit", "sensor_id", "qc")
UNITS = {"co2": "ppm", "o2": "percent", "air_temperature": "degC", "relative_humidity": "percent", "pressure": "kPa"}


def rows_from_line(line: str, now: dt.datetime) -> list[dict[str, str]]:
    """Canonical rows for one node line. Status and malformed lines give no rows."""
    line = line.strip()
    if not line or line.startswith("#"):
        return []
    try:
        msg = json.loads(line)
        readings = msg["readings"]
        chamber = str(msg["chamber_id"])
    except (ValueError, KeyError, TypeError):
        return []
    if not isinstance(readings, dict) or not chamber:
        return []
    time = msg.get("time") or now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for variable, value in readings.items():
        if variable not in UNITS:
            continue
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        rows.append({"time": time, "chamber_id": chamber, "variable": variable, "value": repr(float(value)) if ok else "",
                     "unit": UNITS[variable], "sensor_id": str(msg.get("sensor_id", "node")), "qc": "good" if ok else "missing"})
    return rows


def record(lines: Iterable[str], path: Path, clock=lambda: dt.datetime.now(dt.timezone.utc)) -> Iterator[int]:
    """Append rows for each incoming line. Yields the number of rows written per line."""
    new = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        if new:
            writer.writeheader()
        for line in lines:
            rows = rows_from_line(line, clock())
            writer.writerows(rows)
            fh.flush()
            yield len(rows)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    import serial  # pyserial

    with serial.Serial(argv[1], 115200, timeout=None) as port:
        def lines() -> Iterator[str]:
            while True:
                text = port.readline().decode("utf-8", errors="replace")
                if text.lstrip().startswith("#"):
                    print(text.strip())
                yield text

        try:
            for n in record(lines(), Path(argv[2])):
                if n:
                    print(f"stored {n} readings")
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
