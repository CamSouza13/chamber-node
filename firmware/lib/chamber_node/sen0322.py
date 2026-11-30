"""Driver for the DFRobot SEN0322 electrochemical oxygen sensor (0 to 25 %vol).

Register map and conversion follow the manufacturer's Arduino library
(DFRobot_OxygenSensor, MIT License, src/DFRobot_OxygenSensor.h and .cpp):

    0x03  oxygen data, 3 bytes: integer, tenths, hundredths of the raw value
    0x0A  calibration key, 2 bytes little-endian; key = value / 1000,
          or 20.9 / 120 when the stored value is 0

    oxygen (%vol) = key * (b0 + b1 / 10 + b2 / 100)

The device argument is an ``adafruit_bus_device.i2c_device.I2CDevice`` or any
object with the same context-manager, ``write``, and ``readinto`` interface.
The I2C address is set by the DIP switch on the board: 0x70 to 0x73.
"""
import time

ADDRESSES = (0x70, 0x71, 0x72, 0x73)
REG_OXYGEN = 0x03
REG_KEY = 0x0A
DEFAULT_KEY = 20.9 / 120.0


class SEN0322:
    def __init__(self, device, settle_s=0.05, sleep=time.sleep):
        self._device = device
        self._settle = settle_s
        self._sleep = sleep
        self.key = self._read_key()

    def _read(self, register, n):
        buf = bytearray(n)
        with self._device as dev:
            dev.write(bytes([register]))
        self._sleep(self._settle)
        with self._device as dev:
            dev.readinto(buf)
        return buf

    def _read_key(self):
        b = self._read(REG_KEY, 2)
        raw = (b[1] << 8) | b[0]
        return DEFAULT_KEY if raw == 0 else raw / 1000.0

    @property
    def oxygen_percent(self):
        """Oxygen concentration in percent by volume."""
        b = self._read(REG_OXYGEN, 3)
        return self.key * (b[0] + b[1] / 10.0 + b[2] / 100.0)
