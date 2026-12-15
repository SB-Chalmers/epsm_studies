"""docs/package-comparison.md runs as written."""

import re
import shutil
from importlib.resources import files
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[1] / "docs" / "package-comparison.md"
BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)


def test_page_runs(tmp_path, monkeypatch):
    pytest.importorskip("epsm")
    pytest.importorskip("epsm_rc")
    pytest.importorskip("epsm.portfolio")
    shutil.copy(files("epsm_rc") / "data/epw/goteborg.epw", tmp_path / "gothenburg.epw")
    monkeypatch.chdir(tmp_path)
    namespace = {"__name__": "page"}
    for block in BLOCK.findall(PAGE.read_text(encoding="utf-8")):
        exec(compile(block, str(PAGE), "exec"), namespace)  # noqa: S102 - the page is ours
    compared = namespace["compared"]
    assert {row["package"] for row in compared.summary} == {
        "Envelope", "Envelope, then heat pump"}
    assert (tmp_path / "outputs" / "packages" / "comparison" / "summary.csv").is_file()
    assert (tmp_path / "outputs" / "packages" / "protocol.json").is_file()


def test_page_links_resolve():
    text = PAGE.read_text(encoding="utf-8")
    for target in re.findall(r"\]\(((?!https?:)[^)#]+)", text):
        assert (PAGE.parent / target).exists(), target
