# chamber-node

Sensor node firmware and analysis for sealed biological chambers, with a design for a benchtop teaching kit.

Status: version 0.1.0. **No hardware has been built or tested.** The firmware logic, the oxygen sensor driver, the logger, and the analysis are tested on a computer against stand-in sensors. `firmware/code.py` has never run on a board. Treat the first build as a test of this design.

## Contents

| Path | Purpose |
|---|---|
| `firmware/code.py` | CircuitPython program for the board |
| `firmware/lib/chamber_node/` | Measurement cycle and the SEN0322 oxygen driver. Runs on CircuitPython and CPython |
| `tools/serial_logger.py` | Records node output from USB as a canonical `chamberlog` CSV file |
| `analysis/` | Gas inventory and net exchange from a chamber log |
| `hardware/BUILD.md` | Parts, wiring, and bring-up checks |
| `kit/KIT.md` | Benchtop sealed-ecosystem kit: design, protocol, and what the sensors can resolve |

## What the node measures

| Variable | Sensor | Specification | Source |
|---|---|---|---|
| Carbon dioxide | Sensirion SCD30 | Reads 0 to 40,000 ppm. Accuracy of ±(30 ppm + 3 percent of reading) is specified from 400 to 10,000 ppm | Sensirion SCD30 datasheet |
| Oxygen | DFRobot SEN0322 | 0 to 25 percent by volume, resolution 0.15 percent by volume | DFRobot product page and wiki |
| Pressure, temperature, humidity | Bosch BME280 | Pressure 300 to 1100 hPa | Adafruit CircuitPython BME280 driver |

Each cycle the node prints one JSON line on USB serial. With Wi-Fi settings it also posts the message to a `chamberlog` telemetry service. The node has no clock. The receiver stamps each message.

When both sensors are present, the SCD30 is given the measured pressure before each reading, within the 700 to 1200 mbar range it accepts.

## Tests

```
pip install numpy pandas pytest
pytest
```

31 tests. The oxygen driver reproduces a worked example from the manufacturer's forum: data bytes `0x61 0x03 0x02` with key `0xD6` decode to 20.83 percent. The gas inventory matches the ideal gas molar volume of 24.465 L at 25 degrees C and 101.325 kPa. The exchange analysis recovers a known synthetic uptake rate and quotient.

## Analysis

```
python analysis/analyze.py run.csv --volume 20 --start 2026-12-01T09:00:00Z --end 2026-12-01T13:00:00Z
```

Reports net carbon dioxide and oxygen production in mmol per hour with standard errors, and their quotient when the carbon dioxide flux is distinguishable from zero. A leak rate from a tracer test can be supplied with `--leak-rate`, `--ambient-co2`, and `--ambient-o2`.

## Limits

- Untested on hardware. Pin names, bus timing, and library versions may need changes on a given board.
- The oxygen channel is coarse. See `kit/KIT.md` for what it can and cannot resolve.
- The SEN0322 is an electrochemical cell that consumes a small amount of oxygen and ages. Its calibration is a single point in air.
- Gas amounts assume an ideal gas, a well-mixed chamber, and a known free volume.
- No light sensor, no water-quality probes, and no on-board storage.

## Sources

- Sensirion. SCD30 datasheet and Interface Description (I2C address 0x61, bus speed of 100 kHz or less, pressure compensation range).
- DFRobot. DFRobot_OxygenSensor Arduino library, MIT License, `src/DFRobot_OxygenSensor.h` and `.cpp` (register map and conversion). https://github.com/DFRobot/DFRobot_OxygenSensor
- Adafruit. CircuitPython SCD30 and BME280 driver documentation. https://docs.circuitpython.org/projects/scd30/ and https://docs.circuitpython.org/projects/bme280/

## License

MIT.
