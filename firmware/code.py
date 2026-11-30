"""Chamber sensor node. CircuitPython entry point.

Reads an SCD30 (carbon dioxide, temperature, humidity), a BME280 (pressure,
temperature, humidity), and a DFRobot SEN0322 (oxygen) on one I2C bus. Every
cycle it prints one JSON line on USB serial. When Wi-Fi settings are present
it also posts the message to a chamberlog telemetry service.

Settings come from settings.toml (see settings.toml.example). Sensors that
are not found at start-up are skipped.
"""
import json
import os
import time

import board
import busio

from chamber_node import SEN0322, payload, read_all

CHAMBER_ID = os.getenv("CHAMBER_ID", "chamber-1")
NODE_ID = os.getenv("NODE_ID", "node-1")
INTERVAL_S = max(int(os.getenv("INTERVAL_S", "60")), 5)
O2_ADDRESS = int(os.getenv("O2_ADDRESS", "0x73"), 16)
BME280_ADDRESS = int(os.getenv("BME280_ADDRESS", "0x77"), 16)
SERVICE_URL = os.getenv("SERVICE_URL")
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN")

# The SCD30 needs clock stretching and a bus speed of 100 kHz or less
# (Sensirion, SCD30 Interface Description). 50 kHz follows the driver example.
i2c = busio.I2C(board.SCL, board.SDA, frequency=50000)


def attach(name, factory):
    try:
        device = factory()
        print("# found", name)
        return device
    except Exception as exc:  # noqa: BLE001
        print("# not found:", name, repr(exc))
        return None


def make_scd30():
    import adafruit_scd30
    return adafruit_scd30.SCD30(i2c)


def make_bme280():
    from adafruit_bme280 import basic as adafruit_bme280
    return adafruit_bme280.Adafruit_BME280_I2C(i2c, address=BME280_ADDRESS)


def make_oxygen():
    from adafruit_bus_device.i2c_device import I2CDevice
    return SEN0322(I2CDevice(i2c, O2_ADDRESS))


scd30 = attach("SCD30", make_scd30)
bme280 = attach("BME280", make_bme280)
oxygen = attach("SEN0322", make_oxygen)

session = None
if SERVICE_URL and SERVICE_TOKEN and os.getenv("CIRCUITPY_WIFI_SSID"):
    try:
        import ssl

        import adafruit_requests
        import socketpool
        import wifi

        wifi.radio.connect(os.getenv("CIRCUITPY_WIFI_SSID"), os.getenv("CIRCUITPY_WIFI_PASSWORD"))
        session = adafruit_requests.Session(socketpool.SocketPool(wifi.radio), ssl.create_default_context())
        print("# network ready")
    except Exception as exc:  # noqa: BLE001
        print("# network unavailable:", repr(exc))

while True:
    started = time.monotonic()
    try:
        message = payload(CHAMBER_ID, NODE_ID, read_all(scd30, bme280, oxygen))
        print(json.dumps(message))
        if session is not None:
            try:
                response = session.post(SERVICE_URL, json=message, headers={"Authorization": "Bearer " + SERVICE_TOKEN})
                response.close()
            except Exception as exc:  # noqa: BLE001
                print("# post failed:", repr(exc))
    except ValueError as exc:
        print("#", exc)
    time.sleep(max(INTERVAL_S - (time.monotonic() - started), 1))
