"""Offline checks of the catalogue validation runners (no database or EnergyPlus)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ceiling  # noqa: E402
import uddevalla_three_state as shared  # noqa: E402


def test_pruning_keeps_inputs_and_error_logs_at_any_depth(tmp_path):
    run = tmp_path / "run"
    (run / "retry-1").mkdir(parents=True)
    for name in ("building.json", "receipt.json", "eplusout.sql", "error.txt"):
        (run / name).write_text("x")
    (run / "retry-1" / "eplusout.err").write_text("x")
    (run / "retry-1" / "eplusout.eso").write_text("x")
    shared.prune_outputs(run)
    kept = sorted(str(p.relative_to(run)) for p in run.rglob("*") if p.is_file())
    assert kept == ["building.json", "error.txt", "receipt.json", "retry-1/eplusout.err"]
    shared.prune_outputs(None)  # a run that failed before its folder existed


def test_ceiling_refuses_oracles_on_another_basis(monkeypatch):
    ceiling.check_same_basis(["current", "levels", "scaled"])
    monkeypatch.setitem(ceiling.BASIS, "levels", "per_m2_atemp")
    with pytest.raises(ValueError, match="levels"):
        ceiling.check_same_basis(["current", "levels"])

