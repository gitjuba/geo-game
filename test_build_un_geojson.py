import json
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.geometry import box, shape

import build_un_geojson as builder
from un_states import UN_MEMBERS, UN_OBSERVERS, UN_STATES


ROOT = Path(__file__).resolve().parent


def row(admin, iso, adm0, sov, type_, geometry):
    return {
        "ADMIN": admin, "NAME": admin, "NAME_LONG": admin, "ISO_A3_EH": iso,
        "ADM0_A3": adm0, "SOV_A3": sov, "TYPE": type_, "CONTINENT": "",
        "REGION_UN": "", "SUBREGION": "",
        "LABEL_X": geometry.centroid.x, "LABEL_Y": geometry.centroid.y,
        "geometry": geometry,
    }


class UnStatesTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(UN_MEMBERS), 193)
        self.assertEqual(UN_OBSERVERS, {"VAT", "PSE"})
        self.assertEqual(len(UN_STATES), 195)


class AssignGroupsTests(unittest.TestCase):
    def setUp(self):
        self.frame = gpd.GeoDataFrame([
            row("Israel", "ISR", "ISR", "IS1", "Disputed", box(0, 0, 1, 1)),
            row("Palestine", "PSE", "PSX", "IS1", "Indeterminate", box(1, 0, 2, 1)),
            row("France", "FRA", "FRA", "FR1", "Country", box(10, 10, 12, 12)),
            row("New Caledonia", "NCL", "NCL", "FR1", "Dependency", box(20, 20, 21, 21)),
            row("Clipperton Island", "FRA", "CLP", "FR1", "Dependency", box(30, 30, 30.1, 30.1)),
            row("South Sudan", "SSD", "SDS", "SDS", "Sovereign country", box(5, 5, 6, 6)),
            row("Kosovo", "-99", "KOS", "KOS", "Disputed", box(40, 40, 41, 41)),
        ], crs="EPSG:4326")

    def test_groups(self):
        groups = dict(zip(
            self.frame["ADMIN"], builder.assign_groups(self.frame)["group"]
        ))
        self.assertEqual(groups, {
            "Israel": "ISR", "Palestine": "PSE", "France": "FRA",
            "New Caledonia": "FRA", "Clipperton Island": "FRA",
            "South Sudan": "SSD", "Kosovo": "KOS",
        })


class LabelPointTests(unittest.TestCase):
    def test_label_taken_from_main_feature_not_dependency(self):
        frame = gpd.GeoDataFrame([
            row("Denmark", "DNK", "DNK", "DN1", "Country", box(8, 54, 13, 58)),
            row("Greenland", "GRL", "GRL", "DN1", "Dependency", box(-60, 60, -20, 83)),
        ], crs="EPSG:4326")
        result = builder.build(frame, require_all=False)
        self.assertEqual(len(result), 1)
        self.assertEqual((result.at[0, "LABEL_X"], result.at[0, "LABEL_Y"]), (10.5, 56.0))


class RequireAllTests(unittest.TestCase):
    def setUp(self):
        self.frame = gpd.GeoDataFrame([
            row("Israel", "ISR", "ISR", "IS1", "Disputed", box(0, 0, 1, 1)),
            row("Somaliland", "-99", "SOL", "SOL", "Sovereign country", box(2, 0, 3, 1)),
        ], crs="EPSG:4326")

    def test_missing_states_rejected_by_default(self):
        with self.assertRaises(ValueError):
            builder.build(self.frame)

    def test_missing_states_allowed_when_not_required(self):
        result = builder.build(self.frame, require_all=False)
        self.assertEqual(
            dict(zip(result["ADM0_A3"], result["UN_STATUS"])),
            {"ISR": "member", "SOL": "none"},
        )


class GlobeLayersTests(unittest.TestCase):
    """The 50m and 110m files the globe switches between must agree."""

    def test_110m_features_match_50m(self):
        def load(res):
            data = json.loads((ROOT / f"data/{res}/un_countries.json").read_text(encoding="utf-8"))
            return {f["properties"]["ADM0_A3"]: f["properties"]["UN_STATUS"] for f in data["features"]}

        coarse, fine = load("110m"), load("50m")
        self.assertEqual(len(coarse), 172)
        for code, status in coarse.items():
            with self.subTest(code=code):
                self.assertEqual(fine.get(code), status)

    def test_label_points_match_and_lie_in_main_territory(self):
        def load(res):
            data = json.loads((ROOT / f"data/{res}/un_countries.json").read_text(encoding="utf-8"))
            return {
                f["properties"]["ADM0_A3"]: (f["properties"]["LABEL_X"], f["properties"]["LABEL_Y"])
                for f in data["features"]
            }

        coarse, fine = load("110m"), load("50m")
        for code, point in coarse.items():
            with self.subTest(code=code):
                self.assertEqual(fine[code], point)
        # Denmark's label is in Denmark proper, not on Greenland.
        x, y = fine["DNK"]
        self.assertTrue(8 < x < 13 and 54 < y < 58, (x, y))


@unittest.skipUnless(
    (ROOT / "data/10m/ne_10m_admin_0_countries.shp").exists(),
    "Natural Earth 10m data not present",
)
class NaturalEarth10mTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = gpd.read_file(ROOT / "data/10m/ne_10m_admin_0_countries.shp")
        cls.result = builder.build(cls.source)
        cls.by_key = {
            (r.ISO_A3 if r.UN_STATUS != "none" else r.ADM0_A3): r
            for r in cls.result.itertuples()
        }

    def test_un_states_once_each(self):
        un = self.result[self.result["UN_STATUS"] != "none"]
        self.assertEqual(len(un), 195)
        self.assertEqual(set(un["ISO_A3"]), UN_STATES)
        self.assertEqual((un["UN_STATUS"] == "observer").sum(), 2)

    def test_dependencies_merged(self):
        self.assertIn("Greenland", self.by_key["DNK"].PARTS)
        self.assertIn("Faroe Islands", self.by_key["DNK"].PARTS)
        self.assertIn("French Polynesia", self.by_key["FRA"].PARTS)
        self.assertIn("Brazilian Island", self.by_key["BRA"].PARTS)
        self.assertEqual(self.by_key["PSE"].PARTS, ["Palestine"])
        self.assertEqual(self.by_key["ISR"].PARTS, ["Israel"])
        self.assertEqual(self.by_key["SSD"].NAME, "S. Sudan")

    def test_other_land_kept_separately(self):
        others = self.result[self.result["UN_STATUS"] == "none"]
        self.assertTrue({"TWN", "KOS", "ATA", "SOL", "CYN", "SAH"} <= set(others["ADM0_A3"]))
        self.assertEqual(len(self.result), len(set(builder.assign_groups(self.source)["group"])))

    def test_every_source_feature_used_once(self):
        parts = [p for ps in self.result["PARTS"] for p in ps]
        self.assertCountEqual(parts, list(self.source["ADMIN"]))

    def test_area_preserved(self):
        grouped = builder.assign_groups(self.source)
        source_area = grouped.to_crs(builder.EQUAL_AREA_CRS).area.groupby(grouped["group"]).sum()
        result_area = self.result.to_crs(builder.EQUAL_AREA_CRS).area
        for r, area in zip(self.result.itertuples(), result_area):
            key = r.ISO_A3 if r.UN_STATUS != "none" else r.ADM0_A3
            self.assertAlmostEqual(area, source_area[key], delta=1e-4 * source_area[key] + 1e3, msg=key)

    def test_geojson_output_d3_winding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "out.json"
            builder.write_geojson(self.result, path)
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["features"]), len(self.result))
        for feature in data["features"]:
            geometry = shape(feature["geometry"])
            self.assertIn(geometry.geom_type, ("Polygon", "MultiPolygon"))
            for polygon in shapely.get_parts(geometry):
                self.assertFalse(polygon.exterior.is_ccw, feature["properties"]["NAME"])


if __name__ == "__main__":
    unittest.main()
