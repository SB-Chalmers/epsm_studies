"""Compare envelope first, heat pump first and a staged pathway for two buildings.

Run from the repository root with epsm (and epsm_rc) installed:

    python examples/package_comparison/run.py --weather goteborg.epw --output outputs/packages

Buildings come from footprints and Data archetypes; every choice that changes the
results is fixed in the protocol, which is saved with the comparison.
"""

import argparse
from pathlib import Path

import epsm
from shapely.geometry import box

from epsm_studies import PackageComparison

BUILDINGS = [
    {
        "footprint": box(0, 0, 12, 9),
        "category": "single_family",
        "construction_year": 1975,
        "storeys": 2,
        "storey_height_m": 2.7,
        "identifier": "house-1975",
    },
    {
        "footprint": box(0, 0, 30, 12),
        "category": "multi_family",
        "construction_year": 1955,
        "storeys": 3,
        "storey_height_m": 2.8,
        "identifier": "block-1955",
    },
]


def protocol():
    """The comparison: three packages over 50 years at a 3 % real discount rate."""
    envelope = epsm.RenovationPackage.standard("envelope")
    heat_pump = epsm.RenovationPackage.standard("heat_pump")
    staged = epsm.StagedPackage(
        "Envelope 2027, heat pump 2035", [(2027, envelope), (2035, heat_pump)]
    )
    return PackageComparison(
        "envelope-heat-pump-or-staged",
        "For a 1975 house and a 1955 block, which package saves most carbon per "
        "krona over 2027-2076: envelope, heat pump, or envelope then heat pump?",
        [envelope, heat_pump, staged],
        engine="rc",
        period=(2027, 2076),
        discount_rate=0.03,
        # Illustrative constant factors (kg CO2e/kWh) and prices (SEK/kWh);
        # replace them with the study's sourced values or a Data scenario name.
        factors={"district_heat": 0.056, "electricity": 0.037},
        prices={"district_heat": 1.1, "electricity": 1.8},
        sources={"buildings": "Data archetypes from example footprints"},
    )


def _shown(value, unit):
    return "missing" if value is None else f"{value:.1f} {unit}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--weather", required=True, help="Annual EPW file")
    parser.add_argument("--output", required=True, help="New folder for the results")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)
    output = Path(args.output)
    portfolio = epsm.Portfolio.from_archetypes(BUILDINGS, weather=args.weather)
    comparison = protocol()
    results = comparison.evaluate(
        portfolio, workers=args.workers, directory=output / "runs"
    )
    results.export(output / "results.json")
    compared = comparison.compare(results)
    compared.export(output / "comparison")
    print(compared)
    for row in compared.summary:
        print(
            f"{row['package']} / stage {row['stage']}: "
            f"energy saved {_shown(row['energy_saving_kwh_m2'], 'kWh/m² per year')} "
            f"({row['energy_saving_kwh_m2_buildings']} buildings), "
            f"carbon saved {_shown(row['carbon_saving_kgco2e_m2'], 'kg CO2e/m²')} "
            f"({row['carbon_saving_kgco2e_m2_buildings']} buildings)"
        )
        for reason in row["left_out"]:
            print(f"    left out: {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
