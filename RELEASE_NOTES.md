# Unreleased

## Results have the shared shape

`StudyResults` gains `plot(metric)` and `to_dataframe()`, and `PackageComparisonResult`
gains `table()`, `plot(indicator)` and `to_dataframe()`, so every EPSM result has
`table()`, `plot()`, `export()` and `to_dataframe()`. A case or package stage without a
known value is labelled "not known" in a plot and is never drawn as zero. Plots need
matplotlib and data frames need pandas; neither is loaded until asked for. Nothing is
renamed (#57).

## Renamed or removed

| Old name | Replacement |
| --- | --- |
| `Study.validate()` (#55) | `Study.check()` |

The agreed verb for checking readiness is `check`. There is no alias. This needs the
Workflows release in which `WorkflowSpec.validate()` became `check(cases=False)`.

## Comparing renovation packages, one page

[Comparing renovation packages](docs/package-comparison.md) explains the
`PackageComparison` protocol for researchers: what it fixes and why, evaluating a
portfolio with it, reading `compare()` and `best()`, and comparing rows from
`evaluate_portfolio` or a JSON export. A test runs its code (#53).

## Printouts suggest the next step

`Study`, `StudySpec`, `StudyResults` and `PaperStudy` print one short line that ends
with what to do next, for example `Study(name='Envelope alternatives', revision=...).
Next: .check(), then .run(directory)`. The package-comparison printouts use the same
"Next:" wording (#34).

## PyPI packaging

The version is written in `pyproject.toml`, so tools can read it without building, and the
package metadata carries the README, authors, keywords, classifiers and project links.
Publishing to PyPI: tagging `v<version>` now runs `.github/workflows/release.yml`, which
builds the sdist and wheel, checks them with twine and that the tag names the package
version, and publishes them to PyPI by trusted publishing (GitHub environment `pypi`, no
stored token). Development checks now install the built wheel in a fresh environment.
(#38)

`PackageComparison` records a protocol comparing renovation packages, staged ones
included, on energy, climate impact and cost: the question, the packages and every
`Portfolio.evaluate` choice that changes results, as a `PaperStudy` with its own
identity. `compare_packages` puts each package and stage next to the building's
baseline per m², adds the abatement cost (extra global cost per tonne CO2e saved)
and averages the portfolio by floor area. Missing values stay missing with their
reason. See `examples/package_comparison` (#33).

An API reference is built from the docstrings with Sphinx (`docs/conf.py`,
`docs/index.rst`, the new `docs` extra). Pull-request checks build it with `-W` and
run the docstring examples; release verification also runs the portable study
notebook in a fresh kernel. `CONTRIBUTING.md` points to the shared handbook (#35).

# Release 0.5.1 — open sibling bounds and RC 0.12 settings (13 November 2026)

The `workflows` extra declares only a lower bound (`epsm_workflows[epsm]>=0.5.0`),
as the other in-house packages do; EPSM's supported manifest selects the exact
combination. The engine-comparison fixture names the former `epsm_rc_5r1c_v1`
choices (`iso13790_5r1c`, `constant_shgc`, `hour_start`, recovery `always`)
instead of `policy_version`, which RC 0.12.0 deprecates, so the comparison keeps
its 5R1C physics.

# Release 0.5.0 — the Workflows 0.5 cohort (29 October 2026)

Compatibility release. The `workflows` extra now requires Workflows 0.5.0
(`epsm_workflows[epsm]>=0.5.0,<0.6`), which carries Core 0.9.0, Data 0.7.0 and
EPSM 0.5.0. Study authoring, result archives and comparison APIs are unchanged.

# Release 0.4.0 — portable study authoring and outcomes

`StudySpec` keeps versioned metadata/protocol and reporting choices around the
Workflows-owned specification. `Study` delegates authoring, preflight, prepared
local execution and explicit Vera submission; reconstruction needs no execution
packages. Existing `PaperStudy` and comparison APIs remain supported.

`StudyResults` publishes immutable, relocatable archives of every planned case
and attempt with owner evaluation bundles, model/weather assets and checksums.
Metadata inspection is dependency-light; numerical signals load individually.
Coverage, explicit portfolio totals, baseline/engine differences, temporal energy
sums and CSV/JSON exports preserve unknown values and incomplete outcomes.
The `epsm-study` CLI calls the same collection, inspection and export operations.

See [the study platform guide](docs/study-platform.md) for APIs, optional extras,
portable formats and limitations. These features establish software contracts;
they do not establish empirical prediction accuracy.

# Studies 0.3.0 — engine comparison reports

The public interface includes `PaperStudy`, `compare_energy_results` and
`write_comparison_report`. These protocol and reporting functions use the Python
standard library and do not import Core or RC.

Comparison checks accepted engine results, shared snapshot/physical/weather
identities, complete expected hourly calendars, kWh units and annual/hourly
accounting before calculating annual, peak, monthly and hourly differences.
Reports retain failed cases explicitly and write portable HTML, JSON and paired
hourly CSV alongside the study protocol. Existing report artifacts are not
overwritten.

The [shared-fixture study](examples/engine_comparison/README.md) supplies an
explicit optional runner for actual Core and RC calculations. Its recorded
observations retain their original dependencies and assumptions. Software
agreement in these illustrative cases does not establish empirical accuracy.

# Release 0.2.0 — 15 October 2026

Protocol persistence and reuse identified by the existing immutable protocol identity.

Libraries emit through Python's standard logging without configuring output.
Instrumented operations accept optional keyword-only `log_context`; identifiers
stay separate from scientific inputs, saved models and cache keys. INFO shows
major stages; DEBUG adds decisions and timing. Standalone commands support
`--log-level`, including `OFF`, where the package provides a command.

The EPSM application configures the combined stderr and optional DEBUG JSONL
output with `configure_logging`; `enabled=False` disables both destinations.
Existing callers and supported older collaborator signatures remain supported.
No new mandatory dependency is introduced by the logging implementation.

The coordinated release was requested for manual review and local validation
because GitHub refused to start several hosted jobs due to account billing.
Hosted checks that did not run are not counted as passes. See the
[coordinated verification record](https://github.com/SB-Chalmers/epsm_development/blob/main/docs/logging-verification.md)
for exact tested revisions, executed checks and remaining limitations.
