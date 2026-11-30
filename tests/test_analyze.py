import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))
import analyze  # noqa: E402
from chamber_analysis import R  # noqa: E402


def log(tmp_path, drop=None):
    volume, p, temp = 20.0, 101.0, 24.0
    total = p * volume / (R * (temp + 273.15))
    rows = []
    for k in range(25):
        time = (pd.Timestamp("2026-11-30T10:00:00Z") + pd.Timedelta(minutes=10 * k)).strftime("%Y-%m-%dT%H:%M:%SZ")
        hours = k / 6
        values = {"co2": (3000e-6 * total - 0.0004 * hours) / total * 1e6, "o2": (0.209 * total + 0.0004 * hours) / total * 100,
                  "pressure": p, "air_temperature": temp}
        units = {"co2": "ppm", "o2": "percent", "pressure": "kPa", "air_temperature": "degC"}
        for name, value in values.items():
            if name != drop:
                rows.append((time, "c1", name, value, units[name], "n1", "good"))
    path = tmp_path / "run.csv"
    pd.DataFrame(rows, columns=["time", "chamber_id", "variable", "value", "unit", "sensor_id", "qc"]).to_csv(path, index=False)
    return path


def test_cli_reports_exchange(tmp_path, capsys):
    assert analyze.main([str(log(tmp_path)), "--volume", "20"]) == 0
    out = capsys.readouterr().out
    assert "25 readings" in out
    assert "CO2 net production: -0.4000 mmol/h" in out and "O2 net production:  +0.4000 mmol/h" in out
    assert "quotient: 1.000" in out


def test_cli_window_and_errors(tmp_path, capsys):
    path = log(tmp_path)
    assert analyze.main([str(path), "--volume", "20", "--start", "2026-11-30T11:00:00Z", "--end", "2026-11-30T12:00:00Z"]) == 0
    assert "7 readings" in capsys.readouterr().out
    assert analyze.main([str(path), "--volume", "20", "--start", "2026-12-01T00:00:00Z"]) == 1
    assert "fewer than three" in capsys.readouterr().out
    assert analyze.main([str(log(tmp_path, drop="o2")), "--volume", "20"]) == 1
    assert "no good readings of: ['o2']" in capsys.readouterr().out
    assert analyze.main([str(path), "--volume", "20", "--leak-rate", "0.05"]) == 1
