import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point


SCRIPT = Path(__file__).resolve().parent / "export_countries.py"


class ExportCountriesTests(unittest.TestCase):
    def test_exports_attributes_without_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "countries.shp"
            output = root / "countries.csv"
            gpd.GeoDataFrame(
                {"NAME": ["Fiji", "Côte d'Ivoire"], "CODE": ["242", "384"]},
                geometry=[Point(1, 2), Point(3, 4)],
                crs="EPSG:4326",
            ).to_file(source, encoding="UTF-8")

            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(source), str(output)],
                check=True, capture_output=True, text=True, cwd=root,
            )

            with output.open(encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file)
                self.assertEqual(reader.fieldnames, ["NAME", "CODE"])
                self.assertEqual(list(reader), [
                    {"NAME": "Fiji", "CODE": "242"},
                    {"NAME": "Côte d'Ivoire", "CODE": "384"},
                ])
            self.assertIn("Exported 2 records", result.stdout)

    def test_rejects_input_as_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "countries.shp"
            source.write_bytes(b"not overwritten")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(source), str(source)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be different files", result.stderr)
            self.assertEqual(source.read_bytes(), b"not overwritten")


if __name__ == "__main__":
    unittest.main()
