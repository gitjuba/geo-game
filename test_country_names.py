import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def codes(path):
    return {f["properties"]["ADM0_A3"] for f in load(path)["features"]}


class CountryNamesTests:
    """Checks for data/names_<LANGUAGE>.json; mixed into one TestCase per language."""

    LANGUAGE = None

    @classmethod
    def setUpClass(cls):
        cls.names = load(f"data/names_{cls.LANGUAGE}.json")
        cls.codes_50m = codes("data/50m/un_countries.json")
        cls.codes_110m = codes("data/110m/un_countries.json")

    def test_values_are_nonblank_trimmed_name_lists(self):
        for code, names in self.names.items():
            with self.subTest(code=code):
                self.assertIsInstance(names, list)
                self.assertTrue(names)
                for name in names:
                    self.assertIsInstance(name, str)
                    self.assertTrue(name)
                    self.assertEqual(name, name.strip())

    def test_every_answerable_country_has_a_name(self):
        self.assertEqual(self.codes_50m - self.names.keys(), set())

    def test_every_key_is_a_known_code(self):
        self.assertEqual(self.names.keys() - self.codes_50m - self.codes_110m, set())

    def test_no_name_is_shared_by_two_countries(self):
        owners = {}
        for code, names in self.names.items():
            for name in names:
                key = name.casefold()
                with self.subTest(name=name):
                    self.assertIn(owners.setdefault(key, code), (code,))


class EnglishNamesTests(CountryNamesTests, unittest.TestCase):
    LANGUAGE = "en"


class FinnishNamesTests(CountryNamesTests, unittest.TestCase):
    LANGUAGE = "fi"


if __name__ == "__main__":
    unittest.main()
