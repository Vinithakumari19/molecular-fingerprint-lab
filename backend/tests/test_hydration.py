"""HTTP comparison tests using temporary synthetic fixtures."""

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.analysis import COLUMNS, load_hydration_data
from backend.app import app


class TestHydration(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "hydration.csv"
        self.enterContext(patch("backend.app.HYDRATION_DATA_PATH", self.path))
        self.client = TestClient(app)

    def write_rows(self, rows):
        with self.path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS)
            writer.writerows(rows)

    def results(self):
        return [
            [molecule, seed, "research_production", "simulation", "verified",
             "test-provenance.json", value, 0, 1]
            for molecule in ("ethanol", "methanol")
            for seed, value in ((101, 0), (202, 3), (303, 6))
        ]

    def compare(self):
        response = self.client.get("/compare?molecule_a=ethanol&molecule_b=methanol")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_missing_file_one_seed_sample_failed_and_missing_features(self):
        self.assertEqual(self.compare()["status"], "data_not_available")
        rows = self.results()
        self.write_rows([rows[0], rows[3]])
        self.assertEqual(self.compare()["status"], "data_not_available")
        for source, status, values in (
            ("sample", "completed", [9, 0, 1]),
            ("simulation", "failed", ["", "", ""]),
            ("simulation", "completed", ["", 0, 1]),
        ):
            with self.subTest(source=source, status=status):
                row = rows[-1][:3] + [source, status, "", *values]
                self.write_rows(rows[:-1] + [row])
                self.assertEqual(self.compare()["status"], "data_not_available")
        data = load_hydration_data(self.path, {"ethanol", "methanol"})
        values = data[("methanol", "research_production", "simulation", 303)][1]
        self.assertIsNone(values["water_count"])
        self.assertEqual(values["hydrogen_bonds"], 0)

    def test_averages_all_required_seeds_and_preserves_zero(self):
        self.write_rows(self.results())
        body = self.compare()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["comparison"]["water_count"], {"ethanol": 3, "methanol": 3})
        self.assertEqual(body["comparison"]["hydrogen_bonds"], {"ethanol": 0, "methanol": 0})

    def test_wrong_preset_and_extra_seeds_cannot_replace_required_seeds(self):
        rows = self.results()
        other_preset = rows[-1].copy()
        other_preset[2] = "smoke_test"
        extra_seed = rows[-1].copy()
        extra_seed[1] = 404
        self.write_rows(rows[:-1] + [other_preset, extra_seed])
        self.assertEqual(self.compare()["status"], "data_not_available")
        self.write_rows(rows + [other_preset, extra_seed])
        self.assertEqual(self.compare()["comparison"]["water_count"]["methanol"], 3)

    def test_rejects_duplicates_invalid_values_and_unproven_verification(self):
        rows = self.results()
        fixtures = [rows + [rows[0]]]
        for column, value in ((0, "unknown"), (1, "1.5"), (5, ""), (6, "nan"),
                              (6, "inf"), (6, "-1"), (6, "")):
            invalid = rows[0].copy()
            invalid[column] = value
            fixtures.append([invalid, *rows[1:]])
        for fixture in fixtures:
            with self.subTest(row=fixture[0]):
                self.write_rows(fixture)
                self.assertEqual(self.compare()["status"], "error")
