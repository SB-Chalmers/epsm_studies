import subprocess
import sys
import tarfile

import pytest

from epsm_studies.provenance import (
    DirtyCheckoutError,
    archive_outputs,
    check_unchanged,
    code_provenance,
)


def git(path, *args):
    subprocess.run(
        ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    package = root / "src" / "provenance_probe"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("VALUE = 1\n")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "start")
    monkeypatch.syspath_prepend(str(root / "src"))
    yield root, package
    sys.modules.pop("provenance_probe", None)


def test_clean_checkout_records_its_commit(checkout):
    root, _ = checkout
    record = code_provenance(["provenance_probe", "not_an_installed_package"])
    probe = record["provenance_probe"]
    assert probe["checkout"] == str(root.resolve())
    assert len(probe["commit"]) == 40 and probe["dirty"] == []
    assert record["not_an_installed_package"] == {"installed": False, "version": None}
    assert check_unchanged(record) == []


def test_dirty_checkout_is_refused_or_its_full_diff_saved(checkout, tmp_path):
    _, package = checkout
    (package / "__init__.py").write_text("VALUE = 2\n")
    (package / "extra.py").write_text("NEW = True\n")
    with pytest.raises(DirtyCheckoutError, match="provenance_probe"):
        code_provenance(["provenance_probe"])
    with pytest.raises(ValueError, match="diffs folder"):
        code_provenance(["provenance_probe"], allow_dirty=True)
    record = code_provenance(
        ["provenance_probe"], diffs=tmp_path / "diffs", allow_dirty=True
    )
    patch = (tmp_path / "diffs" / "provenance_probe.patch").read_text()
    assert "+VALUE = 2" in patch and "+NEW = True" in patch
    assert record["provenance_probe"]["diff_sha256"]
    assert check_unchanged(record) == []
    (package / "__init__.py").write_text("VALUE = 3\n")
    assert check_unchanged(record) == ["provenance_probe: uncommitted changes differ"]


def test_moved_checkout_is_reported(checkout):
    root, package = checkout
    record = code_provenance(["provenance_probe"])
    (package / "__init__.py").write_text("VALUE = 4\n")
    git(root, "commit", "-q", "-am", "move")
    assert check_unchanged(record) == ["provenance_probe: commit changed"]


def test_outputs_are_archived_once_with_a_checksum(tmp_path):
    run = tmp_path / "run-1"
    run.mkdir()
    (run / "eplusout.err").write_text("ok")
    saved = archive_outputs(run, tmp_path / "archive")
    with tarfile.open(saved["path"]) as archive:
        assert "run-1/eplusout.err" in archive.getnames()
    assert len(saved["sha256"]) == 64
    with pytest.raises(FileExistsError):
        archive_outputs(run, tmp_path / "archive")
