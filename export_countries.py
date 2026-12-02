#!/usr/bin/env python3
"""Export shapefile attributes, without geometry, to a UTF-8 CSV."""

import argparse
from pathlib import Path

import geopandas as gpd


ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data/10m/ne_10m_admin_0_countries.shp"
DEFAULT_OUTPUT = ROOT / "data/10m/countries.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "shapefile", nargs="?", type=Path, default=DEFAULT_INPUT,
        help="input shapefile (default: data/10m/ne_10m_admin_0_countries.shp)",
    )
    parser.add_argument(
        "csv", nargs="?", type=Path, default=DEFAULT_OUTPUT,
        help="output CSV file (default: data/10m/countries.csv)",
    )
    args = parser.parse_args()

    if args.shapefile.resolve() == args.csv.resolve():
        parser.error("input shapefile and output CSV must be different files")

    countries = gpd.read_file(args.shapefile)
    countries.drop(columns=countries.geometry.name).to_csv(
        args.csv, index=False, encoding="utf-8"
    )
    print(f"Exported {len(countries)} records to {args.csv}")


if __name__ == "__main__":
    main()
