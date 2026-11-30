# Benchtop sealed-ecosystem kit

A design for a teaching and research kit: a sealed, instrumented vessel holding a small photosynthetic system, with a protocol that takes a class from a leak test to a carbon and oxygen budget.

Status: design only. Nothing here has been built. Vessel size, organisms, and lighting are choices for the builder. This document gives the requirements, the protocol, and the measurement limits.

## Components

| Component | Requirement |
|---|---|
| Vessel | Rigid and transparent, with a gasketed lid. Rigid matters: the analysis assumes a fixed volume |
| Sensor node | `chamber-node` with all three sensors inside the vessel |
| Feed-through | One sealed cable entry |
| Mixing | A small fan inside the vessel |
| Light | A lamp outside the vessel on a timer |
| Biology | Any small photosynthetic system: an aquatic plant, an algal culture, or a potted seedling |
| Software | `chamber-node` for logging, `chamberlog` for reports, `closedloop` for the leak fit |

## What the sensors can resolve

The amount of gas in the vessel follows from the ideal gas law. At 101.325 kPa and 25 degrees C:

| Free gas volume | Total gas | One oxygen sensor step (0.15 percent by volume) | Carbon dioxide accuracy floor (30 ppm) |
|---|---|---|---|
| 5 L | 0.204 mol | 0.307 mmol | 6.1 µmol |
| 20 L | 0.818 mol | 1.226 mmol | 24.5 µmol |
| 50 L | 2.044 mol | 3.066 mmol | 61.3 µmol |

One step of the oxygen sensor equals 1500 ppm. The carbon dioxide channel is therefore about fifty times finer than the oxygen channel at its accuracy floor, and finer still for changes over time. The design consequences:

- Carbon dioxide is the primary measurement. Net photosynthesis and respiration are read from its slope.
- Oxygen confirms direction and closes the budget only over long runs or with large biomass, when the exchange reaches several sensor steps.
- A quotient of oxygen to carbon dioxide is not reportable from a short run. The analysis withholds it when the flux is not resolved, and the oxygen standard error shows when it is too coarse to use.

`chamber_analysis.resolution` computes these amounts for any vessel.

## Protocol

### 1. Measure the free volume

Fill the empty vessel with water from a measuring container and record the volume. Subtract the volume of everything placed inside: node, fan, pots, water, and substrate.

### 2. Leak test

1. Seal the empty vessel with the node and fan running.
2. Raise carbon dioxide well above room level, for example by breathing into the vessel before closing it.
3. Log for several hours.
4. Fit the decay with `closedloop.fit_leak_rate`, using room carbon dioxide as the ambient value. The closure calculator page does the same fit.

The result is an exchange rate per hour and a half-life. A fit with low R squared means the decay is not a single exponential, which points to poor mixing or a temperature drift. Repeat the test after any change to the lid or feed-through.

### 3. Baseline

Run the sealed vessel with everything except the organisms. Any drift in carbon dioxide or oxygen here is instrument or leak behavior. It sets the detection floor for the experiment.

### 4. Light and dark runs

1. Add the organisms and seal the vessel.
2. Run at least one full light period and one full dark period. Keep temperature steady: a warming vessel raises pressure and changes sensor readings.
3. Analyze each period separately:

```
python analysis/analyze.py run.csv --volume <litres> --start <light on> --end <light off> \
    --leak-rate <from step 2> --ambient-co2 <room ppm> --ambient-o2 20.9
```

The light period gives net photosynthesis as carbon dioxide uptake. The dark period gives respiration as carbon dioxide release. Their difference estimates gross photosynthesis, on the assumption that respiration is the same in light and dark.

### 5. Budget

Convert the rates to carbon: one mole of carbon dioxide carries 12.011 g of carbon. Over a day, net carbon gain is light-period uptake minus dark-period release. Compare it with a dry mass change if the organisms can be weighed.

## Sources of error to discuss with students

- Leak: quantified in step 2 and corrected in the analysis.
- Temperature and pressure: measured, and used in the gas inventory.
- Water vapor: the sensors report fractions of moist air. Humidity changes shift the dry-gas fractions slightly. The analysis does not correct for this.
- Dissolved carbon dioxide: water in the vessel stores carbon dioxide and exchanges it slowly with the air. An aquatic system needs a longer run and shows smaller gas-phase changes than the biology alone would produce.
- Sensor self-heating and the oxygen consumed by the electrochemical cell.

## Links to the course

The kit produces real data for lessons 2, 4, and 6 of `closed-systems-course`: closure metrics, leak rate, and sizing.

## Not designed yet

Vessel drawings, a lamp specification, a bill of materials with costs, a carbon dioxide scrubber or injector for control, and a safety review. Each needs a physical prototype.
