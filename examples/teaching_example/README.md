# Teaching example study as a release asset

EPSM Studio shows students one verified worked example: the retained
`renovation-paired` study. It compares a baseline, replacement windows, and
windows plus wall insulation, each evaluated with RC and EnergyPlus over 8,760
hours: six evaluations of one synthetic teaching building in Gothenburg 2023
weather. epsm_studies owns this example and publishes it with each release as

    epsm-studies-teaching-example-renovation-paired-<version>.zip

with a matching `.sha256` file. Studio downloads it and reads JSON and CSV only;
it does not import Python or regenerate the study.

## Contents

- `teaching-example.json`: format `epsm-studies-teaching-example/1`, the archive,
  study and plan IDs, the date the source was verified, the package versions and
  revisions that produced it, the EnergyPlus version, the stated assumptions,
  entry points and a size and SHA-256 for every file.
- `examples/renovation-paired/index.json`, `preview.json` and `spec.json`: the
  study and workflow documents and case identities Studio displays.
- `examples/renovation-paired/cases/`: one file per evaluation.
- `examples/renovation-paired/downloads/`: the retained results tables
  (`summary.csv`, `design.csv`, `coverage.csv`, `attempts.csv`,
  `hourly-*.csv`, `assessments.json`, `metadata.json`, `data-dictionary.json`)
  and `archive.zip`, the complete retained archive. Extract it and use
  `StudyResults.open()` to inspect it independently.
- `provenance.json`, `outputs.json` and `NOTICE.txt`.

These are retained results of a synthetic teaching building, not measured-building
evidence, and the difference between RC and EnergyPlus does not establish
prediction accuracy.

## Building the asset

`package.py` runs nothing. It takes a verified fixture tree, checks every file
against its `MANIFEST.json`, opens the retained archive with `StudyResults.open`
and confirms it is the study named in `provenance.json`, then writes the zip:

```sh
python examples/teaching_example/package.py --source <fixture tree> \
    --output dist --version 0.6.0
```

Attach the zip and its `.sha256` to the epsm_studies GitHub release.
