# Building the node

Not yet built. This document is the plan for a first build.

## Parts

| Part | Role | I2C address | Notes |
|---|---|---|---|
| CircuitPython board with I2C | Controller | | Wi-Fi is needed only for network upload. USB serial logging works on any board |
| Sensirion SCD30 breakout | Carbon dioxide, temperature, humidity | 0x61 | Supply 3.3 to 5.5 V. Average current 19 mA at one measurement per 2 s, 75 mA peak |
| DFRobot SEN0322 | Oxygen | 0x70 to 0x73, set by DIP switch | Supply 3.3 to 5.5 V |
| Bosch BME280 breakout | Pressure, temperature, humidity | 0x77, or 0x76 with the address jumper closed | |
| Cables and a sealed feed-through | Wiring through the chamber wall | | The feed-through is usually the largest leak. Test it |

Prices and suppliers are left out because they change. All three sensors are sold as breakout boards by several vendors.

## Wiring

All three sensors share one I2C bus: SDA, SCL, 3.3 V, and ground. The firmware runs the bus at 50 kHz because the SCD30 needs clock stretching and a bus speed of 100 kHz or less.

Check that the SEN0322 DIP switch matches `O2_ADDRESS` in `settings.toml`. The firmware default is 0x73.

## Libraries

Copy these from the Adafruit CircuitPython library bundle to `lib/` on the board: `adafruit_scd30`, `adafruit_bme280`, `adafruit_bus_device`, `adafruit_register`, and, for network upload, `adafruit_requests` and `adafruit_connection_manager`. Copy `firmware/lib/chamber_node/` to `lib/` and `firmware/code.py` to the root of the drive.

The exact dependency list of the Adafruit drivers changes between releases. If an import fails, the serial console names the missing module.

## Bring-up checks

1. Power the board with only the BME280 attached. The console should print `# found BME280` and a JSON line with pressure near the local barometric pressure.
2. Add the SCD30. Allow two minutes. Carbon dioxide in a ventilated room should read near outdoor air, and it should rise when breathed on.
3. Add the SEN0322. In room air it should read near 20.9 percent. If it does not, calibrate it in air with the manufacturer's procedure.
4. Run `python tools/serial_logger.py <port> test.csv` and validate the file with `chamberlog validate test.csv`.
5. Seal the node in the chamber and run a leak test before any experiment (see `kit/KIT.md`).

Record what fails. The firmware has not met real hardware, and the first build will find errors.

## Sensor placement

- Keep the SCD30 away from the lamp and from condensation. Its optical cell is sensitive to mechanical stress.
- The SCD30 warms itself, which is why the firmware takes air temperature from the BME280 when one is present.
- Stir the chamber air. Every calculation assumes it is well mixed.
