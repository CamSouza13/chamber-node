"""One measurement cycle: read every attached sensor and build a message.

Sensor objects are passed in, so the same code runs against real drivers on
the board and against stand-ins in tests. Expected interfaces:

    scd30   : ``data_available``, ``CO2`` (ppm), ``temperature`` (degC),
              ``relative_humidity`` (percent), settable ``ambient_pressure``
              (mbar)                                   [adafruit_scd30.SCD30]
    bme280  : ``pressure`` (hPa), ``temperature`` (degC),
              ``relative_humidity`` (percent)          [adafruit_bme280.basic]
    oxygen  : ``oxygen_percent``                       [chamber_node.SEN0322]

Any sensor may be None. A sensor that raises is reported as null readings, so
one failed device does not stop the others.
"""

#: Variable names and units of the chamberlog vocabulary used by the node.
VARIABLES = {"co2": "ppm", "o2": "percent", "air_temperature": "degC", "relative_humidity": "percent", "pressure": "kPa"}

# The SCD30 accepts 0 (off) or 700 to 1200 mbar for pressure compensation
# (Sensirion, SCD30 Interface Description, command 0x0010).
_SCD30_PRESSURE_RANGE = (700, 1200)


def compensation_pressure(pressure_hpa):
    """Pressure argument for the SCD30 in mbar, or None when out of its range."""
    if pressure_hpa is None:
        return None
    p = int(round(pressure_hpa))
    low, high = _SCD30_PRESSURE_RANGE
    return p if low <= p <= high else None


def _get(obj, name):
    try:
        value = getattr(obj, name)
    except Exception:  # noqa: BLE001 - any driver or bus error means a failed read
        return None
    if value is None or value != value:  # NaN check without math
        return None
    return float(value)


def read_all(scd30=None, bme280=None, oxygen=None):
    """Return ``{variable: value or None}`` for the attached sensors.

    Air temperature and humidity come from the BME280 when present, because
    the SCD30 module warms itself. The SCD30 values are the fallback. When
    both are present, the SCD30 is given the measured pressure before its
    reading is taken.
    """
    out = {}
    pressure_hpa = None
    if bme280 is not None:
        pressure_hpa = _get(bme280, "pressure")
        out["pressure"] = None if pressure_hpa is None else pressure_hpa / 10.0
        out["air_temperature"] = _get(bme280, "temperature")
        out["relative_humidity"] = _get(bme280, "relative_humidity")
    if scd30 is not None:
        comp = compensation_pressure(pressure_hpa)
        if comp is not None:
            try:
                if getattr(scd30, "ambient_pressure", None) != comp:
                    scd30.ambient_pressure = comp
            except Exception:  # noqa: BLE001
                pass
        ready = _get(scd30, "data_available")
        out["co2"] = _get(scd30, "CO2") if ready else None
        if out.get("air_temperature") is None:
            out["air_temperature"] = _get(scd30, "temperature") if ready else None
        if out.get("relative_humidity") is None:
            out["relative_humidity"] = _get(scd30, "relative_humidity") if ready else None
    if oxygen is not None:
        out["o2"] = _get(oxygen, "oxygen_percent")
    return out


def payload(chamber_id, node_id, readings, time_utc=None):
    """Message for the chamberlog telemetry service or the serial logger.

    ``time_utc`` is a ``YYYY-MM-DDTHH:MM:SSZ`` string. Leave it out on a board
    without a clock: the receiver stamps the message on arrival.
    """
    if not chamber_id:
        raise ValueError("chamber_id is required")
    if not readings:
        raise ValueError("no sensors attached")
    msg = {"chamber_id": chamber_id, "sensor_id": node_id or "node",
           "readings": {k: (None if v is None else round(v, 3)) for k, v in readings.items()}}
    if time_utc:
        msg["time"] = time_utc
    return msg
