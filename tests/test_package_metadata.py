"""Package metadata a release relies on."""

import tomllib
from pathlib import Path

from epsm_studies import __version__

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_version_is_static_and_matches_the_package():
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    assert "version" not in project.get("dynamic", [])
    assert project["version"] == __version__


def test_metadata_has_what_an_index_page_needs():
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    assert project["readme"] == "README.md"
    assert project["license"] == "MIT"
    assert {"Repository", "Issues"} <= set(project["urls"])


def test_package_help_names_things_that_exist():
    import epsm_studies

    text = epsm_studies.__doc__
    assert "First steps" in text and "docs/guide.md" in text
    for name in ("PackageComparison", "Study", "StudyResults"):
        assert name in text and hasattr(epsm_studies, name)
    for method in ("evaluate", "compare"):
        assert hasattr(epsm_studies.PackageComparison, method)
    for method in ("table", "plot", "best", "export"):
        assert hasattr(epsm_studies.packages.PackageComparisonResult, method)
