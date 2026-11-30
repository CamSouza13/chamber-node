#!/usr/bin/env python3
"""Analyze one window of a chamber log.

    python analysis/analyze.py run.csv --volume 20 [--start T --end T]
        [--leak-rate K --ambient-co2 PPM --ambient-o2 PERCENT]

Input is a canonical chamberlog CSV with co2, o2, pressure, and
air_temperature. Output is the net carbon dioxide and oxygen exchange in the
window. Times are UTC ISO strings.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_analysis import exchange  # noqa: E402

NEEDED = ("co2", "o2", "pressure", "air_temperature")


def window(df: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    good = df[df["qc"] == "good"]
    wide = good.pivot_table(index="time", columns="variable", values="value", aggfunc="mean")
    missing = [v for v in NEEDED if v not in wide.columns]
    if missing:
        raise ValueError(f"the log has no good readings of: {missing}")
    wide = wide[list(NEEDED)].dropna()
    if start:
        wide = wide[wide.index >= start]
    if end:
        wide = wide[wide.index <= end]
    if len(wide) < 3:
        raise ValueError("fewer than three complete readings in the window")
    return wide


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Net gas exchange in a sealed chamber.")
    p.add_argument("path")
    p.add_argument("--volume", type=float, required=True, help="free gas volume in litres")
    p.add_argument("--start"); p.add_argument("--end")
    p.add_argument("--leak-rate", type=float, default=0.0, help="exchange rate per hour from a leak test")
    p.add_argument("--ambient-co2", type=float); p.add_argument("--ambient-o2", type=float)
    a = p.parse_args(argv)
    try:
        w = window(pd.read_csv(a.path), a.start, a.end)
        t = pd.to_datetime(w.index, utc=True)
        hours = (t - t[0]).total_seconds() / 3600.0
        r = exchange(hours, w["co2"], w["o2"], w["pressure"], w["air_temperature"], a.volume,
                     leak_rate_per_hour=a.leak_rate, ambient_co2_ppm=a.ambient_co2, ambient_o2_percent=a.ambient_o2)
    except ValueError as exc:
        print(f"ERROR {exc}")
        return 1
    print(f"window: {w.index[0]} to {w.index[-1]}, {len(w)} readings")
    print(f"CO2 net production: {r.co2_mol_h * 1000:+.4f} mmol/h (standard error {r.co2_stderr * 1000:.4f})")
    print(f"O2 net production:  {r.o2_mol_h * 1000:+.4f} mmol/h (standard error {r.o2_stderr * 1000:.4f})")
    print("O2 to CO2 quotient: " + ("not resolved" if r.quotient is None else f"{r.quotient:.3f}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
