"""Protocols comparing renovation packages on energy, climate impact and cost.

A ``PackageComparison`` fixes the question, the packages (staged ones included) and
the assessment choices that ``epsm.Portfolio.evaluate`` takes, as a ``PaperStudy``
with its own identity. EPSM calculates; this module only compares rows it was given.
``compare_packages`` puts every package and stage of each building next to that
building's baseline, per square metre, and sums the portfolio over the buildings
whose values are complete. A value that is missing stays missing: it is never zero,
and the buildings left out of a sum are named.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .study import PaperStudy

__all__ = ["PackageComparison", "PackageComparisonResult", "compare_packages"]

KIND = "epsm-package-comparison/1"
BASELINE = "Baseline"

#: ``Portfolio.evaluate`` keywords a protocol fixes.
EVALUATE_OPTIONS = (
    "engine",
    "period",
    "prices",
    "factors",
    "discount_rate",
    "replacements",
    "currency",
    "design_outdoor_temperature_c",
    "assessment",
)

#: Columns of ``PackageComparisonResult.rows``, with their meaning.
COLUMNS = {
    "building": "Building identifier",
    "package": "Package name",
    "stage": "1, 2, ... in the order the stages are carried out",
    "stage_name": "Package applied in this stage",
    "year": "Calendar year of the stage",
    "status": "Status of the EPSM row",
    "reference_area_m2": "Floor area the per-m² values use",
    "delivered_kwh_m2": "Delivered energy per year and m²",
    "energy_saving_kwh_m2": "Baseline delivered energy minus this state's, per year and m²",
    "carbon_total_kgco2e_m2": "Climate impact over the period per m²",
    "carbon_saving_kgco2e_m2": "Baseline climate impact minus this row's, per m²",
    "global_cost_m2": "Global cost over the period per m²",
    "extra_global_cost_m2": "This row's global cost minus the baseline's, per m²",
    "abatement_cost_per_tco2e": (
        "Extra global cost per tonne CO2e saved; blank unless carbon is saved"
    ),
    "complete": "True when energy, carbon and cost are all known for row and baseline",
    "missing": "Why a value is missing, one reason per entry",
}

#: Columns of ``PackageComparisonResult.summary``.
SUMMARY_COLUMNS = {
    "package": "Package name",
    "stage": "Stage number",
    "stage_name": "Package applied in this stage",
    "buildings": "Buildings with this package and stage",
    "complete_buildings": "Buildings whose values enter the sums",
    "left_out": "Buildings with any value missing, with the first reason",
    "energy_saving_kwh_m2": "Area-weighted energy saving per year and m²",
    "energy_saving_kwh_m2_buildings": "Buildings whose energy saving is known",
    "carbon_saving_kgco2e_m2": "Area-weighted climate impact saving over the period per m²",
    "carbon_saving_kgco2e_m2_buildings": "Buildings whose climate impact saving is known",
    "extra_global_cost_m2": "Area-weighted extra global cost per m²",
    "extra_global_cost_m2_buildings": "Buildings whose extra global cost is known",
    "abatement_cost_per_tco2e": (
        "Summed extra global cost per summed tonne CO2e saved, over buildings "
        "where both are known"
    ),
}

#: Comparison columns averaged over the buildings, weighted by floor area.
_SUMMED = ("energy_saving_kwh_m2", "carbon_saving_kgco2e_m2", "extra_global_cost_m2")


def _package_dict(package):
    """JSON form of a package; the same form as ``epsm_workflows.portfolio``."""
    if isinstance(package, dict):
        if package.get("kind") not in {"package", "staged"}:
            raise ValueError("A package mapping needs kind 'package' or 'staged'")
        return json.loads(json.dumps(package))
    stages = getattr(package, "stages", None)
    if hasattr(package, "years") and stages is not None:
        return {
            "kind": "staged",
            "name": package.name,
            "stages": [
                {"year": year, "package": _package_dict(part)} for year, part in stages
            ],
        }
    measures = getattr(package, "measures", None)
    if measures is None:
        raise TypeError(
            "packages are epsm RenovationPackage or StagedPackage objects, "
            f"not {type(package).__name__}"
        )
    written = []
    for step in measures:
        if not isinstance(step, tuple):
            raise TypeError(
                f"Measure {getattr(step, 'measure_id', step)!r} is an authored "
                "measure; a protocol records catalogue IDs only"
            )
        written.append(list(step))
    return {
        "kind": "package",
        "name": package.name,
        "measures": written,
        "description": getattr(package, "description", ""),
        "package_id": getattr(package, "package_id", None),
    }


def _package_object(value):
    from epsm import RenovationPackage, StagedPackage

    if value["kind"] == "staged":
        return StagedPackage(
            value["name"],
            [
                (stage["year"], _package_object(stage["package"]))
                for stage in value["stages"]
            ],
        )
    return RenovationPackage(
        value["name"],
        [tuple(step) for step in value["measures"]],
        description=value.get("description", ""),
        package_id=value.get("package_id"),
    )


@dataclass(frozen=True)
class PackageComparison:
    """A protocol comparing renovation packages for a set of buildings.

    Parameters
    ----------
    name : str
        Short protocol name.
    question : str
        The research question the comparison answers.
    packages : sequence
        ``epsm.RenovationPackage`` or ``epsm.StagedPackage`` objects, or their
        JSON form. Names must be unique; measures are catalogue IDs.
    sources : mapping, optional
        References to the inputs, such as the portfolio, weather and catalogue
        release.
    **evaluate
        The ``Portfolio.evaluate`` choices the comparison fixes: ``engine``,
        ``period``, ``prices``, ``factors``, ``discount_rate``,
        ``replacements``, ``currency``, ``design_outdoor_temperature_c`` and
        ``assessment``. JSON values only, so the protocol has one identity.

    Examples
    --------
    >>> comparison = PackageComparison(
    ...     "envelope-or-heat-pump-first",
    ...     "Is envelope first or heat pump first better over 50 years?",
    ...     [{"kind": "package", "name": "Envelope",
    ...       "measures": [["insulate_wall.stone_wool_100"]]}],
    ...     period=(2027, 2076), discount_rate=0.03)
    >>> comparison.package_names
    ('Envelope',)
    >>> comparison.evaluate_options["discount_rate"]
    0.03
    """

    study: PaperStudy

    def __init__(self, name, question, packages, *, sources=None, **evaluate):
        unknown = sorted(set(evaluate) - set(EVALUATE_OPTIONS))
        if unknown:
            raise TypeError(f"Unsupported evaluate choices: {', '.join(unknown)}")
        if "period" in evaluate and isinstance(evaluate["period"], tuple):
            evaluate["period"] = list(evaluate["period"])
        written = [_package_dict(package) for package in packages]
        if not written:
            raise ValueError("A package comparison needs at least one package")
        names = [package["name"] for package in written]
        if len(set(names)) != len(names) or BASELINE in names:
            raise ValueError(
                f"Package names must be unique and not {BASELINE!r}; got {', '.join(names)}"
            )
        try:
            study = PaperStudy(
                name,
                question,
                configuration={"kind": KIND, "packages": written, "evaluate": evaluate},
                sources=dict(sources or {}),
            )
        except (TypeError, ValueError) as error:
            raise TypeError(f"Protocol choices must be JSON values: {error}") from None
        object.__setattr__(self, "study", study)

    @classmethod
    def from_study(cls, study):
        """Read a comparison back from its ``PaperStudy``."""
        configuration = study.configuration
        if configuration.get("kind") != KIND:
            raise ValueError(f"{study.name!r} is not a package comparison protocol")
        return cls(
            study.name,
            study.question,
            configuration["packages"],
            sources=study.sources,
            **configuration["evaluate"],
        )

    @classmethod
    def open(cls, path):
        """Read a protocol saved with ``save``."""
        return cls.from_study(PaperStudy.from_dict(json.loads(Path(path).read_text())))

    def save(self, path):
        """Write the protocol once; a different protocol cannot overwrite it."""
        return self.study.save(path)

    @property
    def id(self):
        """Identity of the question, packages and choices."""
        return self.study.id

    @property
    def package_names(self):
        """Package names, in protocol order."""
        return tuple(
            package["name"] for package in self.study.configuration["packages"]
        )

    @property
    def evaluate_options(self):
        """An independent copy of the ``Portfolio.evaluate`` choices."""
        options = self.study.configuration["evaluate"]
        if isinstance(options.get("period"), list):
            options["period"] = tuple(options["period"])
        return options

    def packages(self):
        """The packages as epsm objects; needs epsm."""
        return [
            _package_object(value) for value in self.study.configuration["packages"]
        ]

    def evaluate(self, portfolio, **run):
        """Evaluate ``portfolio`` with this protocol's packages and choices.

        Parameters
        ----------
        portfolio : epsm.Portfolio
            The buildings and weather.
        **run
            Choices that do not change results, passed on: ``workers``,
            ``directory`` and ``engine_options``.

        Returns
        -------
        epsm.portfolio_results.PortfolioResults
        """
        allowed = {"workers", "directory", "engine_options"}
        if set(run) - allowed:
            raise TypeError(
                f"evaluate takes only {', '.join(sorted(allowed))}; results "
                "choices belong to the protocol"
            )
        return portfolio.evaluate(self.packages(), **self.evaluate_options, **run)

    def compare(self, results):
        """Compare evaluated results; see ``compare_packages``."""
        return compare_packages(results, packages=self.package_names, protocol=self)

    def __repr__(self):
        return (
            f"PackageComparison({self.study.name!r}, {len(self.package_names)} packages; "
            "Next: .evaluate(portfolio), then .compare(results))"
        )


def _rows(results):
    if isinstance(results, (str, Path)):
        value = json.loads(Path(results).read_text(encoding="utf-8"))
        if value.get("format") != "epsm-portfolio-results-1":
            raise ValueError(f"{results} is not an EPSM portfolio results JSON export")
        return value["rows"], value.get("settings", {})
    rows = getattr(results, "rows", None)
    if rows is None:
        rows = [dict(row) for row in results]
    return rows, dict(getattr(results, "settings", {}) or {})


def _number(value):
    return (
        value
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        else None
    )


def _per_area(value, area):
    return None if value is None or not area else value / area


def _difference(first, second):
    return None if first is None or second is None else first - second


@dataclass(frozen=True)
class PackageComparisonResult:
    """Packages and stages next to each building's baseline, and portfolio sums.

    Attributes
    ----------
    rows : tuple of dict
        One row per building, package and stage; see ``COLUMNS``.
    summary : tuple of dict
        One row per package and stage over the buildings; see ``SUMMARY_COLUMNS``.
    settings : dict
        The EPSM results settings (engine, period, currency, weather).
    protocol : PackageComparison or None
        The protocol the results answer, when known.
    """

    rows: tuple
    summary: tuple
    settings: dict
    protocol: PackageComparison | None = None

    def best(self, indicator="carbon_saving_kgco2e_m2"):
        """The summary row with the largest saving, or lowest abatement cost.

        Rows without a value are skipped. Returns None when no row has one.
        """
        if indicator not in SUMMARY_COLUMNS:
            raise ValueError(f"Unknown indicator {indicator!r}")
        known = [row for row in self.summary if _number(row[indicator]) is not None]
        if not known:
            return None
        lowest = indicator in {"abatement_cost_per_tco2e", "extra_global_cost_m2"}
        return (min if lowest else max)(known, key=lambda row: row[indicator])

    def table(self, kind="summary"):
        """Return the rows as a list of dictionaries.

        Parameters
        ----------
        kind : {"summary", "buildings"}
            ``"summary"`` gives one row per package and stage over the
            buildings; ``"buildings"`` gives one row per building, package
            and stage. Missing values are ``None``.
        """
        if kind not in {"summary", "buildings"}:
            raise ValueError("kind must be 'summary' or 'buildings'")
        return [dict(row) for row in (self.summary if kind == "summary" else self.rows)]

    def to_dataframe(self, kind="summary"):
        """Return :meth:`table` as a pandas DataFrame; needs pandas."""
        import pandas

        columns = SUMMARY_COLUMNS if kind == "summary" else COLUMNS
        return pandas.DataFrame(self.table(kind), columns=list(columns))

    def plot(self, indicator="carbon_saving_kgco2e_m2", *, ax=None):
        """Draw one indicator per package and stage as bars; needs matplotlib.

        A package stage without a known value gets no bar and the label
        "not known", so a missing value is never drawn as zero.

        Parameters
        ----------
        indicator : str
            A numeric summary column, such as ``"carbon_saving_kgco2e_m2"``,
            ``"energy_saving_kwh_m2"`` or ``"extra_global_cost_m2"``.
        ax : matplotlib.axes.Axes, optional
            Axes to draw on. A new figure is made when omitted.

        Returns
        -------
        matplotlib.axes.Axes
        """
        if indicator not in SUMMARY_COLUMNS or indicator in {"package", "stage_name", "left_out"}:
            raise ValueError(f"Unknown indicator {indicator!r}")
        import matplotlib.pyplot as plt

        if ax is None:
            _, ax = plt.subplots(figsize=(max(4.0, 0.7 * len(self.summary) + 2), 3.5))
        labels = []
        for position, row in enumerate(self.summary):
            labels.append(f"{row['package']}, stage {row['stage']}")
            value = _number(row[indicator])
            if value is None:
                ax.text(position, 0, "not known", rotation=90, ha="center", va="bottom", color="0.4")
            else:
                ax.bar(position, value, color="#4c78a8")
        ax.axhline(0, color="0.3", linewidth=0.8)
        ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
        ax.set_ylabel(SUMMARY_COLUMNS[indicator])
        return ax

    def export(self, directory):
        """Write ``comparison.csv``, ``summary.csv`` and ``comparison.json``.

        The folder must not exist yet: a recorded comparison is never replaced.
        A saved protocol is written beside them as ``protocol.json``. Missing
        values are empty cells, never zero.

        Returns
        -------
        pathlib.Path
            The folder written.
        """
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=False)
        for name, rows, columns in (
            ("comparison.csv", self.rows, COLUMNS),
            ("summary.csv", self.summary, SUMMARY_COLUMNS),
        ):
            with (directory / name).open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(columns))
                writer.writeheader()
                for row in rows:
                    writer.writerow(
                        {
                            key: "; ".join(value)
                            if isinstance(value, (list, tuple))
                            else ("" if value is None else value)
                            for key, value in row.items()
                        }
                    )
        (directory / "comparison.json").write_text(
            json.dumps(
                {
                    "format": "epsm-package-comparison-results-1",
                    "protocol_id": None if self.protocol is None else self.protocol.id,
                    "settings": self.settings,
                    "columns": COLUMNS,
                    "summary_columns": SUMMARY_COLUMNS,
                    "rows": self.rows,
                    "summary": self.summary,
                },
                indent=2,
                allow_nan=False,
                default=list,
            )
            + "\n",
            encoding="utf-8",
        )
        if self.protocol is not None:
            self.protocol.save(directory / "protocol.json")
        return directory

    def __repr__(self):
        buildings = len({row["building"] for row in self.rows})
        return (
            f"PackageComparisonResult({buildings} buildings, {len(self.summary)} "
            "package stages; Next: .table(), .plot() or .export(folder))"
        )


def compare_packages(results, *, packages=None, protocol=None):
    """Compare packages and stages with each building's baseline.

    Parameters
    ----------
    results : epsm.portfolio_results.PortfolioResults, iterable of dict, or path
        Rows from ``Portfolio.evaluate``, or its JSON export.
    packages : sequence of str, optional
        Package names to compare, in this order. Every package in the results
        by default.
    protocol : PackageComparison, optional
        Recorded with the result and written by ``export``.

    Returns
    -------
    PackageComparisonResult

    Raises
    ------
    ValueError
        A building has no baseline row, or a named package is not in the results.

    Notes
    -----
    Values per m² use each row's ``reference_area_m2``. Savings are baseline
    minus row; extra global cost is row minus baseline, so a negative value means
    the package pays for itself over the period. The abatement cost is the extra
    global cost per tonne CO2e saved and is left blank unless carbon is saved.
    Portfolio values weight by floor area. Each uses the buildings where that
    value and its baseline are known, and says how many; a building with any
    value missing is listed in ``left_out`` with the first reason.
    """
    rows, settings = _rows(results)
    baselines = {row["building"]: row for row in rows if row["package"] == BASELINE}
    present = list(
        dict.fromkeys(r["package"] for r in rows if r["package"] != BASELINE)
    )
    chosen = list(packages) if packages is not None else present
    unknown = [name for name in chosen if name not in present]
    if unknown:
        raise ValueError(f"Packages not in the results: {', '.join(unknown)}")
    compared = []
    for row in rows:
        if row["package"] not in chosen:
            continue
        building = row["building"]
        if building not in baselines:
            raise ValueError(f"Building {building!r} has no baseline row")
        base = baselines[building]
        area = _number(row.get("reference_area_m2"))
        base_area = _number(base.get("reference_area_m2")) or area
        delivered = _per_area(_number(row.get("delivered_kwh")), area)
        base_delivered = _per_area(_number(base.get("delivered_kwh")), base_area)
        carbon = _per_area(_number(row.get("carbon_total_kgco2e")), area)
        base_carbon = _per_area(_number(base.get("carbon_total_kgco2e")), base_area)
        cost = _per_area(_number(row.get("global_cost")), area)
        base_cost = _per_area(_number(base.get("global_cost")), base_area)
        carbon_saving = _difference(base_carbon, carbon)
        extra_cost = _difference(cost, base_cost)
        gaps = []
        for label, value, reference in (
            ("delivered energy", delivered, base_delivered),
            ("climate impact", carbon, base_carbon),
            ("global cost", cost, base_cost),
        ):
            if value is None:
                gaps.append(f"{label} of this row is missing")
            if reference is None:
                gaps.append(f"{label} of the baseline is missing")
        if area is None:
            gaps.append("floor area of this row is missing")
        compared.append(
            {
                "building": building,
                "package": row["package"],
                "stage": row.get("stage"),
                "stage_name": row.get("stage_name"),
                "year": row.get("year"),
                "status": row.get("status"),
                "reference_area_m2": area,
                "delivered_kwh_m2": delivered,
                "energy_saving_kwh_m2": _difference(base_delivered, delivered),
                "carbon_total_kgco2e_m2": carbon,
                "carbon_saving_kgco2e_m2": carbon_saving,
                "global_cost_m2": cost,
                "extra_global_cost_m2": extra_cost,
                "abatement_cost_per_tco2e": (
                    extra_cost / carbon_saving * 1000
                    if extra_cost is not None and carbon_saving and carbon_saving > 0
                    else None
                ),
                "complete": not gaps,
                "missing": tuple(dict.fromkeys([*gaps, *(row.get("missing") or ())])),
            }
        )
    order = {name: index for index, name in enumerate(chosen)}
    groups = {}
    for row in compared:
        groups.setdefault((row["package"], row["stage"]), []).append(row)
    summary = []
    for (package, stage), members in sorted(
        groups.items(), key=lambda item: (order[item[0][0]], item[0][1] or 0)
    ):
        entry = {
            "package": package,
            "stage": stage,
            "stage_name": members[0]["stage_name"],
            "buildings": len(members),
            "complete_buildings": sum(row["complete"] for row in members),
            "left_out": tuple(
                f"{row['building']}: {row['missing'][0]}"
                for row in members
                if not row["complete"]
            ),
        }
        for name in _SUMMED:
            known = [
                row
                for row in members
                if row[name] is not None and row["reference_area_m2"] is not None
            ]
            area = sum(row["reference_area_m2"] for row in known)
            entry[f"{name}_buildings"] = len(known)
            entry[name] = (
                sum(row[name] * row["reference_area_m2"] for row in known) / area
                if area
                else None
            )
        both = [
            row
            for row in members
            if row["carbon_saving_kgco2e_m2"] is not None
            and row["extra_global_cost_m2"] is not None
        ]
        carbon = sum(
            r["carbon_saving_kgco2e_m2"] * r["reference_area_m2"] for r in both
        )
        cost = sum(r["extra_global_cost_m2"] * r["reference_area_m2"] for r in both)
        entry["abatement_cost_per_tco2e"] = (
            cost / carbon * 1000 if both and carbon > 0 else None
        )
        summary.append(entry)
    return PackageComparisonResult(
        tuple(compared), tuple(summary), settings, protocol=protocol
    )
