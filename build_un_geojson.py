#!/usr/bin/env python3
"""Build a GeoJSON of the 195 UN member and observer states from Natural Earth.

Each UN state's geometry includes its dependencies (Natural Earth's SOV_A3
link). Land that belongs to no UN state (Taiwan, Kosovo, Antarctica, ...) is
kept as separate features with UN_STATUS "none".
"""

import argparse
import json
from pathlib import Path

import geopandas as gpd
import shapely

from un_states import UN_MEMBERS, UN_OBSERVERS, UN_STATES


ROOT = Path(__file__).resolve().parent
RESOLUTIONS = ("10m", "50m", "110m")
# Resolutions too coarse to contain every UN state (110m lacks 29 small ones).
PARTIAL_RESOLUTIONS = frozenset({"110m"})
EQUAL_AREA_CRS = "EPSG:6933"
COPIED_PROPERTIES = (
    "ADM0_A3", "NAME", "NAME_LONG", "ADMIN", "TYPE",
    "CONTINENT", "REGION_UN", "SUBREGION",
    # Natural Earth's label point for the main feature, e.g. Denmark proper
    # rather than Denmark + Greenland. Used as the label and pan-to position.
    "LABEL_X", "LABEL_Y",
)


def assign_groups(countries: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add a `group` column: the UN state ISO3 code, or ADM0_A3 for other land."""
    countries = countries.copy()
    iso = countries["ISO_A3_EH"]
    # SOV_A3 of each UN state's own feature, e.g. FR1 -> FRA, GB1 -> GBR.
    # Taken only from features whose ISO code is a UN state, so Palestine
    # (SOV_A3 IS1) never becomes the sovereign of anything.
    own = countries[iso.isin(UN_STATES) & (countries["TYPE"] != "Dependency")]
    sovereign_iso = {}
    for sov, code in zip(own["SOV_A3"], own["ISO_A3_EH"]):
        if code == "PSE":
            continue
        sovereign_iso.setdefault(sov, code)

    def group(row) -> str:
        if row["ISO_A3_EH"] in UN_STATES:
            return row["ISO_A3_EH"]
        if row["SOV_A3"] in sovereign_iso:
            return sovereign_iso[row["SOV_A3"]]
        return row["ADM0_A3"]

    countries["group"] = countries.apply(group, axis=1)
    return countries


def build(countries: gpd.GeoDataFrame, require_all: bool = True) -> gpd.GeoDataFrame:
    """Group `countries` into UN states and other land.

    With `require_all` (the default) every one of the 195 UN states must be
    present; otherwise missing states are allowed but none may appear twice.
    """
    countries = assign_groups(countries.to_crs("EPSG:4326"))
    countries["_area"] = countries.to_crs(EQUAL_AREA_CRS).area

    records = []
    for key, parts in countries.groupby("group", sort=False):
        is_un = key in UN_STATES
        own = parts[(parts["ISO_A3_EH"] == key) & (parts["TYPE"] != "Dependency")]
        main = (own if len(own) else parts).sort_values("_area").iloc[-1]
        geometry = shapely.union_all(shapely.make_valid(parts.geometry.values))
        record = {name: main[name] for name in COPIED_PROPERTIES}
        record.update(
            ISO_A3=key if is_un else (
                main["ISO_A3_EH"] if main["ISO_A3_EH"] != "-99" else None
            ),
            UN_STATUS=(
                "member" if key in UN_MEMBERS
                else "observer" if key in UN_OBSERVERS
                else "none"
            ),
            PARTS=sorted(parts["ADMIN"]),
            geometry=geometry,
        )
        records.append(record)

    result = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326")
    # Keep only polygonal parts (union can leave stray points or lines) and
    # wind exterior rings clockwise, as d3-geo expects (not RFC 7946 order).
    result["geometry"] = [
        shapely.orient_polygons(_polygonal(g), exterior_cw=True)
        for g in result.geometry
    ]
    result = result.sort_values(["UN_STATUS", "NAME"], ignore_index=True)

    un = result[result["UN_STATUS"] != "none"]
    if un["ISO_A3"].duplicated().any():
        raise ValueError(f"duplicate UN states: {sorted(un.loc[un['ISO_A3'].duplicated(), 'ISO_A3'])}")
    missing = UN_STATES - set(un["ISO_A3"])
    if require_all and missing:
        raise ValueError(f"expected the 195 UN states once each; missing: {sorted(missing)}")
    return result


def _polygonal(geometry):
    if geometry.geom_type in ("Polygon", "MultiPolygon"):
        return geometry
    polygons = [
        part for part in shapely.get_parts(geometry)
        if part.geom_type in ("Polygon", "MultiPolygon")
    ]
    return shapely.union_all(polygons)


def write_geojson(frame: gpd.GeoDataFrame, path: Path) -> None:
    path.write_text(
        json.dumps(json.loads(frame.to_json(na="null", drop_id=True)), ensure_ascii=False),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resolution", choices=(*RESOLUTIONS, "all"), default="all",
        help="Natural Earth resolution to build (default: all)",
    )
    args = parser.parse_args()

    resolutions = RESOLUTIONS if args.resolution == "all" else (args.resolution,)
    for res in resolutions:
        source = ROOT / f"data/{res}/ne_{res}_admin_0_countries.shp"
        output = ROOT / f"data/{res}/un_countries.json"
        result = build(gpd.read_file(source), require_all=res not in PARTIAL_RESOLUTIONS)
        write_geojson(result, output)
        counts = result["UN_STATUS"].value_counts().to_dict()
        print(f"{res}: wrote {len(result)} features {counts} to {output}")


if __name__ == "__main__":
    main()
