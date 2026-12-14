import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "examples/teaching_example/package.py"
spec = importlib.util.spec_from_file_location("teaching_example_package", SCRIPT)
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)


def fixture_tree(root):
    files = {
        "examples/renovation-paired/index.json": b"{}",
        "examples/renovation-paired/downloads/summary.csv": b"case,kwh\n",
        "provenance.json": json.dumps({
            "archiveId": "a" * 64, "studyId": "s" * 64, "planId": "p" * 64,
            "originalVerification": "2026-10-21", "assumptions": ["Teaching building"],
            "packages": {"epsm": {"version": "0.4.0", "revision": "abc"}},
        }).encode(),
        "examples/other/index.json": b"{}",
    }
    for relative, data in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(data)
    (root / "examples.json").write_text(json.dumps(
        [{"id": "renovation-paired", "title": "Paired", "description": "Six evaluations"}]))
    manifest = {"files": {r: {"bytes": len(d), "sha256": hashlib.sha256(d).hexdigest()}
                          for r, d in files.items()}}
    (root / "MANIFEST.json").write_text(json.dumps(manifest))
    return root


def test_asset_holds_the_example_its_identities_and_checksums(tmp_path):
    source = fixture_tree(tmp_path / "source")
    target = packager.package(source, tmp_path / "dist", "0.6.0", check_archive=False)
    assert target.name == "epsm-studies-teaching-example-renovation-paired-0.6.0.zip"
    with zipfile.ZipFile(target) as bundle:
        record = json.loads(bundle.read("teaching-example.json"))
        names = set(bundle.namelist())
    assert record["format"] == "epsm-studies-teaching-example/1"
    assert record["archiveId"] == "a" * 64 and record["packages"]["epsm"]["version"] == "0.4.0"
    assert "examples/other/index.json" not in names
    assert set(record["files"]) == names - {"teaching-example.json"}
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    assert (tmp_path / "dist" / f"{target.name}.sha256").read_text().startswith(digest)
    with pytest.raises(FileExistsError):
        packager.package(source, tmp_path / "dist", "0.6.0", check_archive=False)


def test_a_changed_file_is_refused(tmp_path):
    source = fixture_tree(tmp_path / "source")
    (source / "examples/renovation-paired/index.json").write_bytes(b"{ }")
    with pytest.raises(ValueError, match="Checksum"):
        packager.package(source, tmp_path / "dist", "0.6.0", check_archive=False)
