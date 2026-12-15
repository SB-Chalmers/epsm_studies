# Package comparison protocol

`run.py` compares three renovation packages for a 1975 single-family house and a
1955 multi-family block on energy, climate impact and life-cycle cost:

- **Envelope**: wall insulation and new windows, with the sealing Core adds.
- **Heat pump**: an air-to-water heat pump.
- **Envelope 2027, heat pump 2035**: the envelope first, the heat pump eight
  years later, as one staged pathway.

`PackageComparison` fixes the question, the packages and every choice that changes
the results (engine, period, discount rate, factors, prices) as a `PaperStudy` with
its own identity. EPSM's `Portfolio.evaluate` calculates; `compare` puts each package
and stage next to the building's own baseline, per m² of reference area, and averages
the portfolio weighted by floor area.

```sh
python examples/package_comparison/run.py --weather /path/to/goteborg.epw \
  --output outputs/package-comparison
```

The output folder holds:

- `runs/`: EPSM's saved energy evaluations;
- `results.json`: every EPSM row with coverage, assumptions and provenance;
- `comparison/comparison.csv`: savings, extra global cost and abatement cost
  (extra global cost per tonne CO2e saved) per building, package and stage;
- `comparison/summary.csv`: the same per package and stage over the buildings,
  with how many buildings each value covers and which were left out and why;
- `comparison/protocol.json`: the protocol, so the comparison can be rerun.

For a larger portfolio, run the same packages with `epsm_workflows.portfolio.evaluate_portfolio`
(locally or on Vera) and pass its results to `comparison.compare(...)`.

## What the numbers do and don't say

The factors and prices in `run.py` are illustrative constants, not sourced values.
Replace them with the study's own, or name a Data scenario.

With the data that ships today, energy savings are complete. Climate impact and
global cost of the renovated states are not: the catalogue lacks end-of-life
factors for windows and production factors for the heat pump
(SB-Chalmers/epsm_data#119), and most measures have no price for outside users
(SB-Chalmers/epsm_data#86). Those values stay blank with the reason in `missing`
and in the summary's `left_out`. They are never counted as zero. Once Data fills
them, the same protocol gives complete carbon and cost without any change here.
