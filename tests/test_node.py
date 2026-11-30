import csv
import datetime as dt
import json

import numpy as np
import pytest

import serial_logger
from chamber_analysis import R, exchange, mole_inventory, net_flux, resolution
from chamber_node import SEN0322, VARIABLES, compensation_pressure, payload, read_all


class FakeDevice:
    """Stands in for adafruit_bus_device.I2CDevice with a register map."""

    def __init__(self, registers):
        self.registers = registers
        self.selected = None
        self.log = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, data):
        self.selected = data[0]
        self.log.append(("w", bytes(data)))

    def readinto(self, buf):
        data = self.registers[self.selected]
        buf[:] = data[: len(buf)]
        self.log.append(("r", len(buf)))


class Fake:
    def __init__(self, **values):
        self.__dict__.update(values)


class Broken:
    def __getattr__(self, name):
        raise OSError("bus error")


def test_sen0322_reproduces_the_manufacturer_forum_example():
    # DFRobot forum topic 28134: data bytes 0x61 0x03 0x02 with key register 0xD6 decode to 20.83 percent.
    dev = FakeDevice({0x0A: bytes([0xD6, 0x00]), 0x03: bytes([0x61, 0x03, 0x02])})
    sensor = SEN0322(dev, sleep=lambda s: None)
    assert sensor.key == pytest.approx(0.214)
    assert sensor.oxygen_percent == pytest.approx(20.83, abs=0.005)
    assert dev.log == [("w", b"\x0a"), ("r", 2), ("w", b"\x03"), ("r", 3)]


def test_sen0322_default_key_and_little_endian_key():
    assert SEN0322(FakeDevice({0x0A: bytes([0, 0])}), sleep=lambda s: None).key == pytest.approx(20.9 / 120.0)
    assert SEN0322(FakeDevice({0x0A: bytes([0x2C, 0x01])}), sleep=lambda s: None).key == pytest.approx(0.300)


def test_read_all_prefers_bme280_and_compensates_pressure():
    scd = Fake(data_available=True, CO2=812.4, temperature=26.0, relative_humidity=40.0, ambient_pressure=0)
    bme = Fake(pressure=1009.6, temperature=23.5, relative_humidity=55.0)
    out = read_all(scd, bme, Fake(oxygen_percent=20.7))
    assert out == {"pressure": pytest.approx(100.96), "air_temperature": 23.5, "relative_humidity": 55.0, "co2": 812.4, "o2": 20.7}
    assert scd.ambient_pressure == 1010
    assert set(out) <= set(VARIABLES)


def test_read_all_falls_back_to_scd30_and_waits_for_data():
    scd = Fake(data_available=True, CO2=600.0, temperature=24.0, relative_humidity=50.0, ambient_pressure=0)
    assert read_all(scd) == {"co2": 600.0, "air_temperature": 24.0, "relative_humidity": 50.0}
    scd.data_available = False
    assert read_all(scd) == {"co2": None, "air_temperature": None, "relative_humidity": None}
    assert read_all() == {}


def test_failed_sensor_gives_nulls_and_spares_the_others():
    out = read_all(Broken(), Fake(pressure=1000.0, temperature=20.0, relative_humidity=float("nan")), Broken())
    assert out == {"pressure": 100.0, "air_temperature": 20.0, "relative_humidity": None, "co2": None, "o2": None}


@pytest.mark.parametrize("hpa, expected", [(1013.25, 1013), (700, 700), (1200.4, 1200), (699.4, None), (1201, None), (None, None)])
def test_compensation_pressure_respects_the_sensor_range(hpa, expected):
    assert compensation_pressure(hpa) == expected


def test_payload_shape_and_errors():
    msg = payload("c1", "n1", {"co2": 812.43219, "o2": None})
    assert msg == {"chamber_id": "c1", "sensor_id": "n1", "readings": {"co2": 812.432, "o2": None}}
    assert json.loads(json.dumps(msg)) == msg
    assert payload("c1", "", {"co2": 1.0}, "2026-11-30T10:00:00Z")["time"] == "2026-11-30T10:00:00Z"
    with pytest.raises(ValueError, match="chamber_id"):
        payload("", "n", {"co2": 1.0})
    with pytest.raises(ValueError, match="no sensors"):
        payload("c", "n", {})


NOW = dt.datetime(2026, 11, 30, 18, 0, 0, tzinfo=dt.timezone.utc)


def test_serial_logger_rows():
    line = json.dumps(payload("c1", "n1", {"co2": 800.0, "o2": None, "pressure": 101.2}))
    rows = serial_logger.rows_from_line(line, NOW)
    assert [(r["variable"], r["value"], r["unit"], r["qc"]) for r in rows] == [
        ("co2", "800.0", "ppm", "good"), ("o2", "", "percent", "missing"), ("pressure", "101.2", "kPa", "good")]
    assert all(r["time"] == "2026-11-30T18:00:00Z" and r["sensor_id"] == "n1" for r in rows)


@pytest.mark.parametrize("line", ["", "# found SCD30", "{broken", '{"chamber_id": "c"}', '{"chamber_id": "", "readings": {"co2": 1}}', '[1]'])
def test_serial_logger_ignores_status_and_malformed_lines(line):
    assert serial_logger.rows_from_line(line, NOW) == []


def test_serial_logger_appends_one_header(tmp_path):
    path = tmp_path / "run.csv"
    line = json.dumps(payload("c1", "n1", {"co2": 800.0, "bananas": 1.0}))
    assert list(serial_logger.record(["# hello", line], path, clock=lambda: NOW)) == [0, 1]
    assert list(serial_logger.record([line], path, clock=lambda: NOW + dt.timedelta(minutes=1))) == [1]
    rows = list(csv.DictReader(open(path, newline="")))
    assert [r["time"] for r in rows] == ["2026-11-30T18:00:00Z", "2026-11-30T18:01:00Z"]
    assert open(path).read().count("time,chamber_id") == 1


def test_mole_inventory_matches_the_ideal_gas_molar_volume():
    # One mole of ideal gas occupies R T / P = 24.465 L at 25 degC and 101.325 kPa.
    molar_volume = R * 298.15 / 101.325
    assert molar_volume == pytest.approx(24.465, abs=0.001)
    assert mole_inventory(1.0, 101.325, 25.0, molar_volume) == pytest.approx(1.0, rel=1e-12)
    assert mole_inventory(400e-6, 101.325, 25.0, 1000.0) == pytest.approx(400e-6 * 1000.0 / molar_volume, rel=1e-12)


@pytest.mark.parametrize("args", [(1.2, 100, 20, 10), (0.2, 0, 20, 10), (0.2, 100, -300, 10), (0.2, 100, 20, 0)])
def test_mole_inventory_rejects_bad_input(args):
    with pytest.raises(ValueError):
        mole_inventory(*args)


def test_net_flux_recovers_a_known_slope_and_leak():
    t = np.linspace(0, 6, 25)
    flux, err = net_flux(t, 0.02 - 0.0015 * t)
    assert flux == pytest.approx(-0.0015, rel=1e-10) and err < 1e-12
    # Steady state with a leak: uptake is balanced by inflow from ambient, so the amount is constant.
    k, ambient, n = 0.05, 0.016, 0.010
    flux, _ = net_flux(t, np.full_like(t, n), leak_rate_per_hour=k, ambient_moles=ambient)
    assert flux == pytest.approx(k * (n - ambient))
    with pytest.raises(ValueError, match="three points"):
        net_flux([0, 1], [1, 2])
    with pytest.raises(ValueError, match="ambient_moles"):
        net_flux(t, t, leak_rate_per_hour=0.1)


def test_exchange_recovers_a_synthetic_photosynthesis_run():
    volume, p, temp = 20.0, 101.0, 24.0
    total = p * volume / (R * (temp + 273.15))
    t = np.linspace(0, 4, 49)
    uptake = 0.0004  # mol CO2 per hour, with 1.05 mol O2 released per mol CO2
    co2 = (3000e-6 * total - uptake * t) / total * 1e6
    o2 = (0.209 * total + 1.05 * uptake * t) / total * 100
    r = exchange(t, co2, o2, np.full_like(t, p), np.full_like(t, temp), volume)
    assert r.co2_mol_h == pytest.approx(-uptake, rel=1e-9)
    assert r.o2_mol_h == pytest.approx(1.05 * uptake, rel=1e-9)
    assert r.quotient == pytest.approx(1.05, rel=1e-9)


def test_quotient_is_withheld_when_co2_flux_is_noise():
    rng = np.random.default_rng(1)
    t = np.linspace(0, 4, 49)
    r = exchange(t, 800 + rng.normal(0, 5, t.size), 20.9 + rng.normal(0, 0.05, t.size), np.full(49, 101.0), np.full(49, 24.0), 20.0)
    assert r.quotient is None


def test_resolution_of_the_oxygen_and_co2_channels():
    # SEN0322 resolution 0.15 %vol against 1 ppm of CO2, in a 20 L chamber at 101.325 kPa and 25 degC.
    o2_step = resolution(0.0015, 101.325, 25.0, 20.0)
    co2_step = resolution(1e-6, 101.325, 25.0, 20.0)
    assert o2_step == pytest.approx(1.226e-3, rel=1e-3)
    assert o2_step / co2_step == pytest.approx(1500)
