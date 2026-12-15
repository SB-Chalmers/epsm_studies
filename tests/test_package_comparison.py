"""Package comparison protocols and their per-m² and portfolio comparisons."""

import csv
import json

import pytest

from epsm_studies import PackageComparison, compare_packages

ENVELOPE = {
    "kind": "package",
    "name": "Envelope",
    "measures": [["insulate_wall.stone_wool_100"], ["replace_window.u_0_90"]],
}
HEAT_PUMP = {
    "kind": "package",
    "name": "Heat pump",
    "measures": [["install_heat_pump.air_water"]],
}
STAGED = {
    "kind": "staged",
    "name": "Envelope, then heat pump",
    "stages": [
        {"year": 2027, "package": ENVELOPE},
        {"year": 2035, "package": HEAT_PUMP},
    ],
}


def _row(building, package, stage, area, kwh, carbon, cost, missing=()):
    return {
        "building": building,
        "package": package,
        "stage": stage,
        "stage_name": package if stage < 2 else "Heat pump",
        "year": 2027 if stage < 2 else 2035,
        "status": "complete" if not missing else "incomplete",
        "reference_area_m2": area,
        "delivered_kwh": kwh,
        "carbon_total_kgco2e": carbon,
        "global_cost": cost,
        "missing": tuple(missing),
    }


ROWS = [
    _row("house", "Baseline", 0, 100.0, 15000.0, 40000.0, 900000.0),
    _row("house", "Envelope", 1, 100.0, 10000.0, 30000.0, 950000.0),
    _row("house", "Envelope, then heat pump", 1, 100.0, 10000.0, 30000.0, 950000.0),
    _row("house", "Envelope, then heat pump", 2, 100.0, 4000.0, 20000.0, 880000.0),
    _row("block", "Baseline", 0, 300.0, 36000.0, 90000.0, 2400000.0),
    _row("block", "Envelope", 1, 300.0, 27000.0, 75000.0, 2550000.0),
    _row("block", "Envelope, then heat pump", 1, 300.0, 27000.0, 75000.0, 2550000.0),
    _row(
        "block",
        "Envelope, then heat pump",
        2,
        300.0,
        12000.0,
        None,
        None,
        missing=("climate factor for electricity is missing",),
    ),
]


def test_protocol_has_one_identity_and_reads_back(tmp_path):
    protocol = PackageComparison(
        "envelope-or-staged",
        "Does staging a heat pump after the envelope pay off?",
        [ENVELOPE, STAGED],
        period=(2027, 2076),
        discount_rate=0.03,
        sources={"catalogue": "epsm_data 0.9.0"},
    )
    assert protocol.package_names == ("Envelope", "Envelope, then heat pump")
    assert protocol.evaluate_options == {"period": (2027, 2076), "discount_rate": 0.03}
    path = protocol.save(tmp_path / "protocol.json")
    assert PackageComparison.open(path) == protocol
    other = PackageComparison(
        "envelope-or-staged",
        "Does staging a heat pump after the envelope pay off?",
        [ENVELOPE, STAGED],
        period=(2027, 2076),
        discount_rate=0.0,
    )
    assert other.id != protocol.id
    with pytest.raises(ValueError, match="immutable"):
        other.save(path)
    assert "Next: .evaluate(portfolio)" in repr(protocol)


def test_protocol_refuses_unclear_choices():
    with pytest.raises(TypeError, match="workers"):
        PackageComparison("p", "q?", [ENVELOPE], workers=2)
    with pytest.raises(ValueError, match="unique"):
        PackageComparison("p", "q?", [ENVELOPE, ENVELOPE])
    with pytest.raises(TypeError, match="JSON"):
        PackageComparison("p", "q?", [ENVELOPE], prices={"electricity": object()})


def test_rows_are_compared_with_their_own_baseline_per_m2():
    result = compare_packages(ROWS)
    house = [row for row in result.rows if row["building"] == "house"]
    envelope = house[0]
    assert envelope["energy_saving_kwh_m2"] == pytest.approx(50.0)
    assert envelope["carbon_saving_kgco2e_m2"] == pytest.approx(100.0)
    assert envelope["extra_global_cost_m2"] == pytest.approx(500.0)
    # 500 SEK/m² for 100 kg/m² saved is 5000 SEK per tonne.
    assert envelope["abatement_cost_per_tco2e"] == pytest.approx(5000.0)
    staged = house[2]
    assert staged["extra_global_cost_m2"] == pytest.approx(-200.0)
    assert staged["abatement_cost_per_tco2e"] == pytest.approx(-1000.0)


def test_missing_values_stay_missing_and_are_left_out_of_sums():
    result = compare_packages(ROWS)
    block_stage_two = result.rows[-1]
    assert block_stage_two["carbon_saving_kgco2e_m2"] is None
    assert block_stage_two["complete"] is False
    assert "climate impact of this row is missing" in block_stage_two["missing"]
    assert "climate factor for electricity is missing" in block_stage_two["missing"]
    summary = {(row["package"], row["stage"]): row for row in result.summary}
    envelope = summary[("Envelope", 1)]
    assert envelope["complete_buildings"] == 2
    assert envelope["carbon_saving_kgco2e_m2_buildings"] == 2
    # (100 m² × 100 + 300 m² × 50) / 400 m²
    assert envelope["carbon_saving_kgco2e_m2"] == pytest.approx(62.5)
    staged = summary[("Envelope, then heat pump", 2)]
    assert staged["complete_buildings"] == 1
    assert staged["left_out"] == ("block: climate impact of this row is missing",)
    assert staged["carbon_saving_kgco2e_m2"] == pytest.approx(200.0)
    assert staged["carbon_saving_kgco2e_m2_buildings"] == 1
    # Energy is known for both buildings: (100 × 110 + 300 × 80) / 400.
    assert staged["energy_saving_kwh_m2_buildings"] == 2
    assert staged["energy_saving_kwh_m2"] == pytest.approx(87.5)


def test_best_and_export(tmp_path):
    protocol = PackageComparison("p", "Which package?", [ENVELOPE, STAGED])
    result = protocol.compare(ROWS)
    assert result.best()["stage"] == 2
    assert result.best("abatement_cost_per_tco2e")["package"] == (
        "Envelope, then heat pump"
    )
    folder = result.export(tmp_path / "comparison")
    with (folder / "comparison.csv").open(encoding="utf-8") as stream:
        last = list(csv.DictReader(stream))[-1]
    assert last["carbon_saving_kgco2e_m2"] == ""
    saved = json.loads((folder / "comparison.json").read_text())
    assert saved["protocol_id"] == protocol.id
    assert (folder / "protocol.json").exists()
    with pytest.raises(FileExistsError):
        result.export(folder)


def test_results_json_export_and_unknown_packages(tmp_path):
    path = tmp_path / "results.json"
    path.write_text(
        json.dumps({"format": "epsm-portfolio-results-1", "settings": {}, "rows": ROWS})
    )
    assert len(compare_packages(path, packages=["Envelope"]).rows) == 2
    with pytest.raises(ValueError, match="not in the results"):
        compare_packages(ROWS, packages=["Solar"])
    with pytest.raises(ValueError, match="no baseline"):
        compare_packages(ROWS[1:2])


def test_protocol_runs_with_epsm_and_rc(tmp_path):
    epsm = pytest.importorskip("epsm")
    epsm_core = pytest.importorskip("epsm_core")
    pytest.importorskip("epsm_rc")
    pytest.importorskip("epsm.portfolio")
    from importlib.resources import files

    from shapely.geometry import box

    weather = epsm_core.Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")
    portfolio = epsm.Portfolio.from_archetypes(
        [
            {
                "footprint": box(0, 0, 12, 9),
                "category": "single_family",
                "construction_year": 1975,
                "storeys": 2,
                "storey_height_m": 2.7,
                "identifier": "house",
            }
        ],
        weather=weather,
    )
    envelope = epsm.RenovationPackage.standard("envelope")
    heat_pump = epsm.RenovationPackage.standard("heat_pump")
    staged = epsm.StagedPackage(
        "Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)]
    )
    protocol = PackageComparison(
        "p",
        "Which package?",
        [envelope, staged],
        period=(2027, 2076),
        factors={"district_heat": 0.056, "electricity": 0.037},
        prices={"district_heat": 1.1, "electricity": 1.8},
    )
    assert protocol.packages() == [envelope, staged]
    result = protocol.compare(protocol.evaluate(portfolio, directory=tmp_path / "runs"))
    assert [row["package"] for row in result.summary] == [
        "Envelope",
        "Envelope, then heat pump",
        "Envelope, then heat pump",
    ]
    assert all(row["energy_saving_kwh_m2"] > 0 for row in result.summary)
    for row in result.rows:
        # Carbon and cost are values, or missing with the reason; never zero.
        for name in ("carbon_saving_kgco2e_m2", "extra_global_cost_m2"):
            assert row[name] is not None or row["missing"]


def test_results_have_the_shared_table_plot_and_dataframe_shape():
    pytest.importorskip("matplotlib").use("Agg")
    pandas = pytest.importorskip("pandas")
    result = PackageComparison("p", "Which package?", [ENVELOPE, STAGED]).compare(ROWS)
    summary = result.table()
    assert summary == [dict(row) for row in result.summary]
    summary[0]["package"] = "changed"
    assert result.summary[0]["package"] != "changed"
    assert len(result.table("buildings")) == len(result.rows)
    with pytest.raises(ValueError, match="kind"):
        result.table("other")
    frame = result.to_dataframe()
    assert isinstance(frame, pandas.DataFrame) and len(frame) == len(result.summary)
    assert list(result.to_dataframe("buildings").columns)[:2] == ["building", "package"]
    for indicator in ("carbon_saving_kgco2e_m2", "energy_saving_kwh_m2"):
        ax = result.plot(indicator)
        known = sum(row[indicator] is not None for row in result.summary)
        assert len(ax.patches) == known
        assert len(ax.texts) == len(result.summary) - known
    with pytest.raises(ValueError, match="Unknown indicator"):
        result.plot("package")
    assert "\n" not in repr(result) and len(repr(result)) <= 160
