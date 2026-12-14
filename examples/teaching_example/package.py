"""Package the verified teaching example study as one versioned release asset.

The asset is a zip that EPSM Studio downloads and shows without importing Python.
It holds the retained ``renovation-paired`` study: baseline, replacement windows,
and windows plus wall insulation, each evaluated with RC and EnergyPlus (six
evaluations). Nothing is run here. The source is a verified fixture tree with a
``MANIFEST.json`` of checksums, ``provenance.json`` and ``examples/<id>/``; every
file is checked against the manifest before it is packed, and the retained
archive inside it must open with ``StudyResults.open``.

    python examples/teaching_example/package.py --source <fixture tree> \
        --output dist --version 0.6.0

The zip contains ``teaching-example.json`` (identities, package versions and a
checksum for every file) beside the copied files. A ``.sha256`` file is written
next to it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

FORMAT = "epsm-studies-teaching-example/1"
EXAMPLE = "renovation-paired"
TOP_LEVEL = ("provenance.json", "outputs.json", "NOTICE.txt")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verified_files(source, example=EXAMPLE):
    """Relative paths of the example's files, each checked against MANIFEST.json."""
    source = Path(source)
    manifest = json.loads((source / "MANIFEST.json").read_text(encoding="utf-8"))
    listed = manifest["files"]
    prefix = f"examples/{example}/"
    wanted = sorted(p for p in listed if p.startswith(prefix) or p in TOP_LEVEL)
    if not any(p.startswith(prefix) for p in wanted):
        raise ValueError(f"MANIFEST.json lists no files for example {example!r}")
    for relative in wanted:
        if PurePosixPath(relative).is_absolute() or ".." in PurePosixPath(relative).parts:
            raise ValueError(f"Unsafe path in MANIFEST.json: {relative}")
        path = source / relative
        expected = listed[relative]
        if not path.is_file():
            raise ValueError(f"Missing file listed in MANIFEST.json: {relative}")
        if path.stat().st_size != expected["bytes"] or sha256(path) != expected["sha256"]:
            raise ValueError(f"Checksum differs from MANIFEST.json: {relative}")
    return manifest, wanted


def check_archive_opens(archive_zip):
    """Open the retained study archive with the public reader; return its summary."""
    from epsm_studies import StudyResults

    with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(archive_zip) as archive:
        for name in archive.namelist():
            if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts:
                raise ValueError(f"Unsafe path in archive: {name}")
        archive.extractall(folder)
        roots = [p for p in Path(folder).iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise ValueError("The retained archive must hold one study folder")
        results = StudyResults.open(roots[0])
        coverage = results.coverage()
        if not coverage["complete"]:
            raise ValueError("The retained study is incomplete")
        return {"name": results.spec.name, "id": results.id, "planId": results.plan_id,
                "cases": coverage["total"], "succeeded": coverage["succeeded"]}


def package(source, output, version, *, example=EXAMPLE, check_archive=True):
    """Write the asset zip and its checksum file; return the zip path."""
    source, output = Path(source), Path(output)
    manifest, files = verified_files(source, example)
    provenance = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    examples = json.loads((source / "examples.json").read_text(encoding="utf-8"))
    entry = next((e for e in examples if e["id"] == example), None)
    if entry is None:
        raise ValueError(f"examples.json has no entry {example!r}")
    archive = source / f"examples/{example}/downloads/archive.zip"
    opened = check_archive_opens(archive) if check_archive else None
    if opened is not None and opened["id"] != provenance["archiveId"]:
        raise ValueError("The retained archive is not the study named in provenance.json")
    record = {
        "format": FORMAT,
        "version": version,
        "id": example,
        "title": entry["title"],
        "description": entry["description"],
        "archiveId": provenance["archiveId"],
        "studyId": provenance["studyId"],
        "planId": provenance["planId"],
        "verified": provenance["originalVerification"],
        "packages": {
            name: {"version": p["version"], "revision": p["revision"]}
            for name, p in sorted(provenance["packages"].items())
        },
        "energyplus": provenance.get("energyplus"),
        "assumptions": provenance["assumptions"],
        "retainedArchive": opened,
        "sourceManifestSha256": sha256(source / "MANIFEST.json"),
        "entryPoints": {
            "index": f"examples/{example}/index.json",
            "preview": f"examples/{example}/preview.json",
            "spec": f"examples/{example}/spec.json",
            "downloads": f"examples/{example}/downloads/",
        },
        "files": {p: manifest["files"][p] for p in files},
    }
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"epsm-studies-teaching-example-{example}-{version}.zip"
    if target.exists():
        raise FileExistsError(f"{target} exists; assets are not overwritten")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr(
            "teaching-example.json", json.dumps(record, indent=2, sort_keys=True) + "\n"
        )
        for relative in files:
            bundle.write(source / relative, relative)
    (output / f"{target.name}.sha256").write_text(f"{sha256(target)}  {target.name}\n")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True, help="verified fixture tree with MANIFEST.json")
    parser.add_argument("--output", type=Path, required=True, help="folder for the zip and its .sha256")
    parser.add_argument("--version", required=True, help="epsm_studies release version, e.g. 0.6.0")
    parser.add_argument("--example", default=EXAMPLE)
    args = parser.parse_args(argv)
    print(package(args.source, args.output, args.version, example=args.example))


if __name__ == "__main__":
    main()
