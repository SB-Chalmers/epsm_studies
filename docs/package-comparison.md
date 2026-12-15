# Comparing renovation packages: the PackageComparison protocol

A research question such as "is it better to insulate first and add the heat pump
later?" has an answer only for a stated set of packages, years, discount rate,
climate factors and energy prices. Change one and the answer may change.
`PackageComparison` writes all of these down once, gives them one identity, and
then answers the question the same way every time it runs.

EPSM calculates. `epsm.Portfolio.evaluate` runs the buildings and assesses energy,
climate impact and cost, as the
[EPSM tutorial](https://github.com/SB-Chalmers/epsm/blob/dev/docs/tutorial.md)
shows. This protocol fixes the inputs to that calculation and compares its rows.
The code on this page runs as a test (`tests/test_package_comparison_doc.py`).

## 1. State the question

```python
import epsm
from epsm_studies import PackageComparison

envelope = epsm.RenovationPackage.standard("envelope")
heat_pump = epsm.RenovationPackage.standard("heat_pump")
staged = epsm.StagedPackage(
    "Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)]
)

comparison = PackageComparison(
    "envelope-or-staged",
    "Is adding a heat pump in 2035 worth its extra cost over the envelope alone?",
    [envelope, staged],
    period=(2027, 2076),
    discount_rate=0.03,
    factors="constant",
    prices="constant",
)
print(comparison)
comparison.save("outputs/packages/protocol.json")
```

The protocol fixes everything that changes the results:

- the packages, by catalogue measure ID;
- the `Portfolio.evaluate` choices: `engine`, `period`, `factors`, `prices`,
  `discount_rate`, `replacements`, `currency`, `design_outdoor_temperature_c`
  and `assessment`.

Here `factors="constant"` and `prices="constant"` name Data's constant scenarios:
Boverket's climate-declaration factors and current Swedish energy prices, held
over the period. Everything is stored as JSON, so `comparison.id` is the same on
every machine for the same question. Two results with the same protocol ID
answer the same question. `save` writes the protocol once and refuses to
overwrite it with a different one. `PackageComparison.open(path)` reads it back.

## 2. Answer it for a portfolio

```python
from epsm_core import Footprint, Weather

weather = Weather.from_epw("gothenburg.epw")
portfolio = epsm.Portfolio.from_archetypes(
    [
        {"identifier": "house", "footprint": Footprint.rectangle(12, 9),
         "category": "single_family", "construction_year": 1975, "storeys": 2},
        {"identifier": "block", "footprint": Footprint.rectangle(30, 12),
         "category": "multi_family", "construction_year": 1955, "storeys": 3},
    ],
    weather=weather,
    storey_height_m=2.8,
)
results = comparison.evaluate(portfolio, directory="outputs/packages/runs")
```

`evaluate` passes the protocol's packages and choices to `Portfolio.evaluate`.
It takes only the choices that do not change results: `workers`, `directory` and
`engine_options`. Anything else belongs in the protocol, so a run cannot quietly
answer a different question.

## 3. Compare

```python
compared = comparison.compare(results)
for row in compared.summary:
    print(row["package"], row["stage_name"],
          row["carbon_saving_kgco2e_m2"], row["extra_global_cost_m2"],
          row["abatement_cost_per_tco2e"])
```

`compare` puts every package and stage next to its own building's baseline, per
m² of reference area:

| Column | Meaning |
| --- | --- |
| `energy_saving_kwh_m2` | Baseline delivered energy minus this state's, per year |
| `carbon_saving_kgco2e_m2` | Baseline climate impact minus this row's, over the period |
| `extra_global_cost_m2` | This row's global cost minus the baseline's. Negative means the package pays for itself over the period |
| `abatement_cost_per_tco2e` | Extra global cost per tonne CO2e saved. Blank unless carbon is saved |

`compared.rows` has one row per building, package and stage. `compared.summary`
averages over the buildings, weighted by floor area. Each value uses only the
buildings where that value and its baseline are known, and says how many that
is. A building with a missing value is named in `left_out` with the reason. A
missing value is never counted as zero.

For a staged package, compare its last stage. That row covers the whole pathway.

```python
best = compared.best("abatement_cost_per_tco2e")
print(best["package"], best["stage_name"])
compared.export("outputs/packages/comparison")
```

`best` picks the summary row with the largest saving, or the lowest abatement
cost, among those with a value. `export` writes `comparison.csv`, `summary.csv`
and `comparison.json`, with the protocol, into a folder that must not exist yet:
a recorded comparison is never replaced.

## Rows from elsewhere

`compare_packages` needs no engine. It accepts the results of
`epsm_workflows.portfolio.evaluate_portfolio` (see
[Package studies at scale](https://github.com/SB-Chalmers/epsm_workflows/blob/dev/docs/package-studies-at-scale.md)
for many buildings or Vera), or an EPSM JSON export:

```python
from epsm_studies import compare_packages

results.export("outputs/packages/results.json")
again = compare_packages("outputs/packages/results.json", protocol=comparison)
assert again.summary == compared.summary
```

Pass `protocol=` so the export records which question the rows answer.

## What the protocol does not do

It does not calculate anything, choose buildings or weather, or judge the
inputs. The evidence behind the numbers is described in
[How the results were checked](https://github.com/SB-Chalmers/epsm/blob/dev/docs/validation.md),
and how to read a row's coverage in
[How far can I trust this?](https://github.com/SB-Chalmers/epsm/blob/dev/docs/trust.md).
The [package comparison example](../examples/package_comparison/README.md) runs
a fuller version from the command line.
