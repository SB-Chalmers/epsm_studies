# epsm_studies guide

Run commands from the repository root unless stated otherwise.

Portable EPSM study definitions, research protocols and retained result archives.
Version **0.4.0** adds delegated study authoring, complete result collections,
general summaries and validated engine-result comparisons;
see the [release notes](../RELEASE_NOTES.md) for its public interface and scope.
`PaperStudy` records a study setup; reusable designs, optimisation and execution
belong to `epsm_workflows`. Existing named study implementations are archived
pending later decisions by the maintainer.

```python
from epsm_studies import PaperStudy

study = PaperStudy(
    name="renovation-alternatives",
    question="Which physical renovation sequences improve energy and carbon?",
    configuration={"max_depth": 2, "assessment_period_years": 50},
    sources={"catalogue": "reviewed-release-id"},
    plan_ids=("prepared-workflow-plan-id",),
)
study.save("outputs/renovation-alternatives/protocol.json")
```

These illustrative values are explicit protocol choices, not scientific defaults.
Changing the question or assumptions creates another protocol identity.
`configuration` and `sources` return independent copies for inspection; editing
those copies does not change the protocol or its identity. Construct another
`PaperStudy` to record changed assumptions.

## Engine comparison reports

`compare_energy_results` checks shared input identities, accepted results,
complete expected hourly coverage, units and annual/hourly accounting before
calculating annual, peak, monthly and hourly differences. `write_comparison_report`
stores a study's portable HTML report, JSON and paired hourly CSV, retaining failed
cases explicitly. Both APIs work without importing engine packages.

The [Core/RC fixture study](../examples/engine_comparison/README.md) runs real annual
EnergyPlus 24.2 and RC cases from captured shared Building inputs. It demonstrates
study-owned reporting while leaving simulation to Core/RC and reusable execution
to Workflows. The fixture assumptions are explicit and do not establish empirical
validation of either engine.

## Comparing renovation packages

`PackageComparison` is a protocol for the question "which package, or which order of
packages, is best on energy, carbon and cost?". It records the packages (EPSM
`RenovationPackage` and `StagedPackage`) and every `Portfolio.evaluate` choice that
changes results, so two comparisons with the same identity answer the same question.
[Comparing renovation packages](package-comparison.md) walks through it step by step.

```python
import epsm
from epsm_studies import PackageComparison

envelope = epsm.RenovationPackage.standard("envelope")
heat_pump = epsm.RenovationPackage.standard("heat_pump")
staged = epsm.StagedPackage("Envelope, then heat pump",
                            [(2027, envelope), (2035, heat_pump)])
comparison = PackageComparison(
    "envelope-or-staged", "Is the staged pathway worth its extra cost?",
    [envelope, heat_pump, staged], period=(2027, 2076), discount_rate=0.03,
    factors="constant", prices="constant")
comparison.save("outputs/packages/protocol.json")

results = comparison.evaluate(portfolio, workers=4)  # epsm.portfolio_results.PortfolioResults
compared = comparison.compare(results)
compared.summary          # per package and stage, over the buildings
compared.best("abatement_cost_per_tco2e")
compared.export("outputs/packages/comparison")
```

`compare_packages(results)` also takes rows from `epsm_workflows.portfolio.evaluate_portfolio`
or an EPSM JSON export, and needs no engine. Each row is compared with its own
building's baseline per m² of reference area. Savings are baseline minus row; extra
global cost is row minus baseline, so a negative value means the package pays for
itself over the period. The abatement cost is left blank unless carbon is saved.
Portfolio values weight by floor area over the buildings where each value is known,
and say how many buildings that is; buildings with a missing value are listed in
`left_out` with the reason. See the [example](../examples/package_comparison/README.md).

## Retired historical material

Two historical collections were removed from this repository in December 2026.
Both remain, with their checksum manifests, at
[revision 9ff325e](https://github.com/SB-Chalmers/epsm_studies/tree/9ff325e77772ddd24cd7bbaa9df92bb2f2d1ba02) and in the git history:

- `archive/`: the Workflows transfer from Workflows commit
  `1e49fa212f26ed80e6c2dce173cf5caa87a8b5b2` (national stock exploration, MF
  revisions, cohort transfer, archetype diagnosis, the surrogate campaign and
  weather-imputation study sources) and the former
  `src/epsm_studies/legacy_workflows/` implementations.
- `imports/epsm_data_harmonisation/`: historical LoD2 fitting/validation,
  frozen-baseline and cohort-profile evidence transferred from Data.

They are unsupported historical material with no execution, repair or
reproduction commitment. Current construction defaults and original source
evidence are owned by Data. The generic `PaperStudy` API and its tests remain
active.

## Reproducible study runs

A recorded run must be rebuildable from its manifest. Before it starts, call
`epsm_studies.provenance.code_provenance()`: it records the version, location and
git commit of every EPSM package, including `epsm_lca`, and refuses checkouts with
uncommitted changes. Pass `allow_dirty=True` with a `diffs` folder to run anyway; the
full diff of each checkout is then saved beside the manifest, not only its hash.
When the run ends, `check_unchanged(record)` lists any package whose source moved
while it ran, and `archive_outputs(run_folder, archive_root)` packs the raw outputs
into a fixed place and returns their checksum for the manifest.

Install pinned commits (for example from the release's `compatibility.json`) into a
fresh environment for recorded runs, rather than editable installs of checkouts you
keep working in. The catalogue validation runners in `validation/catalogue/` follow
this; see [its reproduce steps](../validation/catalogue/national.md#reproduce).

## Operation logging

Library calls use Python's standard `logging` module and install no console or
file output. Instrumented operations accept optional keyword-only `log_context`
with small identifier mappings; nested events carry operation and parent IDs.
INFO describes major stages; DEBUG exposes selections, conversions and caches.
Logging context does not change physical models or scientific cache inputs.

For an application using EPSM's coordinated logging setup:

```python
from epsm import configure_logging, reset_logging

configure_logging(directory="outputs/example")  # INFO stderr, DEBUG JSONL
# Run operations here.
configure_logging(enabled=False)  # Stop console and file logging.
reset_logging()  # Restore the host application's settings.
```

EPSM is needed only for this combined configuration, not for ordinary library
logging. Existing scripts can keep using `logging.basicConfig(level=logging.INFO)`.

## Portable study drafts

`StudySpec` keeps study metadata, protocol and reporting choices around a
Workflows-owned serialized specification. `Study` provides convenient authoring
methods that delegate to Workflows. Existing `PaperStudy` records remain supported.

```python
from epsm_studies import Study, StudySpec

# Existing workflow data can be inspected without installing engines or Workflows.
spec = StudySpec("Pilot", question="What changes heating?",
                 workflow={"format": "epsm-workflow/1"})
study = Study(spec)
assert Study.from_dict(study.to_dict()).id == study.id
```

The minimal workflow above illustrates the portable envelope; it is not an
executable experiment. Install `epsm_studies[workflows]` to start a real template,
configure `.set(...)`, `.vary(...)`, `.add_subject(...)`, `.add_weather(...)` and
`.add_scenario(...)`, explicitly `.resolve_inputs(...)` when acquisition was requested, then `.validate()`, `.preview()` and `.prepare(directory)`.
Workflows owns those scientific and execution rules. Each edit creates an
independent `study.spec` revision; earlier prepared plans are fixed.
`study.save(path)` refuses to replace a different specification. `Study.open(path)`
restores the draft without importing execution packages.

After execution, `study.archive(plan_directory, archive_directory)` publishes a
portable `StudyResults` snapshot. Every planned case remains visible, including
failures, missing results and incomplete assessments. Reopen it with
`StudyResults.open(archive_directory)` without Workflows or engine packages.
`coverage()`, `table()` and `select(...)` read only its loaded index. Explicit
`hourly(case, signal)` and `time_axis(case)` operations load individual checked
NumPy arrays; install `epsm_studies[results]` for these calls. A changed retry
outcome needs a new archive directory; an identical recollection is reused.

See [the study platform guide](../docs/study-platform.md) for complete public APIs,
result boundaries, supported formats and the `epsm-study` command harnesses.

`Study.schema()` composes one complete study document schema from the Studies
envelope and Workflows-owned scientific schema. `StudySpec.schema()` remains
dependency-light. General `describe(metric, case_ids=[...])` summaries retain
missing counts and require comparable units and boundaries.
