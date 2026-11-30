"""Moles of gas in a sealed chamber and net exchange rates.

The chamber gas is treated as ideal. With pressure P, free gas volume V, and
temperature T, the total amount is n = P V / (R T). A sensor that reports a
mole fraction x of the gas as measured gives the amount of that gas as x n.

Net exchange is the rate of change of that amount. A known leak can be
removed: with exchange rate k toward an ambient amount n_a,

    dn/dt = flux - k (n - n_a)

so flux = dn/dt + k (mean(n) - n_a) over a window where the flux is steady.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["R", "mole_inventory", "net_flux", "GasExchange", "exchange", "resolution"]

#: Molar gas constant, J/(mol K). Exact by the 2019 SI definition.
R = 8.314462618


def mole_inventory(fraction, pressure_kpa, temperature_c, volume_l):
    """Amount of one gas in mol.

    fraction : mole fraction (ppm / 1e6, or percent / 100).
    pressure_kpa, temperature_c : chamber pressure and gas temperature.
    volume_l : free gas volume of the chamber in litres.
    """
    x = np.asarray(fraction, dtype=float)
    p = np.asarray(pressure_kpa, dtype=float)
    t = np.asarray(temperature_c, dtype=float) + 273.15
    if volume_l <= 0:
        raise ValueError("volume_l must be positive")
    if np.any(t <= 0) or np.any(p <= 0):
        raise ValueError("pressure and absolute temperature must be positive")
    if np.any(x < 0) or np.any(x > 1):
        raise ValueError("fraction must be between 0 and 1")
    # kPa * L = J, so P V / (R T) is in mol.
    return x * p * volume_l / (R * t)


def net_flux(hours, moles, leak_rate_per_hour: float = 0.0, ambient_moles: float | None = None) -> tuple[float, float]:
    """Net production rate of a gas in mol/h and its standard error.

    Least-squares slope of amount against time, plus the leak term when
    ``leak_rate_per_hour`` is given. Positive means the chamber contents
    release the gas. At least three points are required.
    """
    t = np.asarray(hours, dtype=float)
    n = np.asarray(moles, dtype=float)
    keep = np.isfinite(t) & np.isfinite(n)
    t, n = t[keep], n[keep]
    if t.size < 3:
        raise ValueError("need at least three points")
    if leak_rate_per_hour < 0:
        raise ValueError("leak_rate_per_hour must be non-negative")
    if leak_rate_per_hour > 0 and ambient_moles is None:
        raise ValueError("ambient_moles is required with a leak rate")
    tc = t - t.mean()
    sxx = float(tc @ tc)
    if sxx == 0:
        raise ValueError("all times are identical")
    slope = float(tc @ (n - n.mean())) / sxx
    resid = n - n.mean() - slope * tc
    stderr = float(np.sqrt((resid @ resid) / (t.size - 2) / sxx))
    leak = leak_rate_per_hour * (float(n.mean()) - ambient_moles) if leak_rate_per_hour > 0 else 0.0
    return slope + leak, stderr


@dataclass(frozen=True)
class GasExchange:
    """co2_mol_h, o2_mol_h : net production rates (negative for uptake).
    quotient : moles of oxygen released per mole of carbon dioxide taken up
    (or oxygen consumed per carbon dioxide released). None when the carbon
    dioxide flux is not distinguishable from zero."""

    co2_mol_h: float
    co2_stderr: float
    o2_mol_h: float
    o2_stderr: float
    quotient: float | None


def exchange(hours, co2_ppm, o2_percent, pressure_kpa, temperature_c, volume_l, *,
             leak_rate_per_hour: float = 0.0, ambient_co2_ppm: float | None = None,
             ambient_o2_percent: float | None = None) -> GasExchange:
    """Net carbon dioxide and oxygen exchange over one window."""
    n_co2 = mole_inventory(np.asarray(co2_ppm, dtype=float) / 1e6, pressure_kpa, temperature_c, volume_l)
    n_o2 = mole_inventory(np.asarray(o2_percent, dtype=float) / 100.0, pressure_kpa, temperature_c, volume_l)
    amb_c = amb_o = None
    if leak_rate_per_hour > 0:
        if ambient_co2_ppm is None or ambient_o2_percent is None:
            raise ValueError("ambient concentrations are required with a leak rate")
        p, t = float(np.mean(pressure_kpa)), float(np.mean(temperature_c))
        amb_c = float(mole_inventory(ambient_co2_ppm / 1e6, p, t, volume_l))
        amb_o = float(mole_inventory(ambient_o2_percent / 100.0, p, t, volume_l))
    fc, sc = net_flux(hours, n_co2, leak_rate_per_hour, amb_c)
    fo, so = net_flux(hours, n_o2, leak_rate_per_hour, amb_o)
    quotient = -fo / fc if abs(fc) > 2 * sc and fc != 0 else None
    return GasExchange(fc, sc, fo, so, quotient)


def resolution(step_fraction: float, pressure_kpa: float, temperature_c: float, volume_l: float) -> float:
    """Amount of gas in mol that corresponds to one sensor step.

    ``step_fraction`` is the smallest change the sensor reports, as a mole
    fraction. Use it to judge whether an expected exchange is measurable.
    """
    return float(mole_inventory(step_fraction, pressure_kpa, temperature_c, volume_l))
