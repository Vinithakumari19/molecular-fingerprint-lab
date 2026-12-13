"""Unit and endpoint tests for the scalable molecule registry."""

import json
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app import (
    app,
    compare_molecules,
    get_categories,
    get_molecule,
    get_molecules,
    health_check,
    home,
)
from backend.registry import MoleculeRegistry


class TestMoleculeRegistry(unittest.TestCase):
    """Tests for data loading, schema validation, and registry scalability."""

    EXPECTED_IDS = {
        "methanol",
        "ethanol",
        "1-propanol",
        "2-propanol",
        "formic-acid",
        "acetic-acid",
        "aspirin",
        "caffeine",
        "paracetamol",
        "glucose",
        "fructose",
        "glycine",
        "alanine",
    }

    def test_default_catalogue_loads_all_required_molecules(self) -> None:
        registry = MoleculeRegistry()
        molecules = registry.list_molecules()
        loaded_ids = {mol.id for mol in molecules}
        self.assertEqual(loaded_ids, self.EXPECTED_IDS)

        for mol in molecules:
            self.assertTrue(mol.name)
            self.assertTrue(mol.category)
            self.assertTrue(mol.formula)
            self.assertGreater(mol.molecular_weight, 0)
            self.assertTrue(mol.smiles)
            self.assertTrue(mol.description)

    def test_duplicate_molecule_ids_are_rejected(self) -> None:
        payload = {
            "molecules": [
                {
                    "id": "water",
                    "name": "Water",
                    "category": "solvent",
                    "formula": "H2O",
                    "molecular_weight": 18.015,
                    "smiles": "O",
                    "description": "Solvent molecule.",
                },
                {
                    "id": "water",
                    "name": "Water Duplicate",
                    "category": "solvent",
                    "formula": "H2O",
                    "molecular_weight": 18.015,
                    "smiles": "O",
                    "description": "Duplicate entry.",
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            catalog_path = Path(tmpdir) / "molecules.json"
            catalog_path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValidationError):
                MoleculeRegistry(catalog_path=catalog_path)

    def test_invalid_formula_or_weight_is_rejected(self) -> None:
        payload = {
            "molecules": [
                {
                    "id": "bad-mol",
                    "name": "Bad Molecule",
                    "category": "alcohol",
                    "formula": "not_a_formula",
                    "molecular_weight": -5.0,
                    "smiles": "C",
                    "description": "Invalid record.",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            catalog_path = Path(tmpdir) / "molecules.json"
            catalog_path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValidationError):
                MoleculeRegistry(catalog_path=catalog_path)

    def test_new_molecule_and_category_work_without_code_changes(self) -> None:
        payload = {
            "molecules": [
                {
                    "id": "urea",
                    "name": "Urea",
                    "category": "amide_osmolyte",
                    "formula": "CH4N2O",
                    "molecular_weight": 60.06,
                    "smiles": "C(=O)(N)N",
                    "description": "Small osmolyte added only in JSON.",
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            catalog_path = Path(tmpdir) / "molecules.json"
            catalog_path.write_text(json.dumps(payload), encoding="utf-8")
            registry = MoleculeRegistry(catalog_path=catalog_path)
            self.assertEqual(registry.molecule_count, 1)
            self.assertTrue(registry.has_category("amide_osmolyte"))
            categories = registry.list_categories()
            self.assertEqual(categories[0].name, "Amide Osmolyte")


class TestFastAPIEndpoints(unittest.TestCase):
    """Tests for FastAPI route registration, validation, and responses."""

    def test_openapi_routes_and_constraints_registered(self) -> None:
        schema = app.openapi()
        paths = set(schema["paths"].keys())
        self.assertTrue(
            {"/", "/health", "/molecules", "/molecules/{molecule_id}", "/categories", "/compare"}.issubset(
                paths
            )
        )
        mol_id_param = schema["paths"]["/molecules/{molecule_id}"]["get"]["parameters"][0]
        self.assertEqual(mol_id_param["name"], "molecule_id")
        self.assertIn("pattern", mol_id_param["schema"])

    def test_home_and_health_endpoints(self) -> None:
        root_resp = home()
        self.assertEqual(root_resp["status"], "running")

        health_resp = health_check()
        self.assertEqual(health_resp["status"], "healthy")
        self.assertEqual(health_resp["molecules_loaded"], 13)
        self.assertEqual(health_resp["categories_count"], 5)

    def test_list_molecules_and_filters(self) -> None:
        all_resp = get_molecules(category=None, search=None)
        self.assertEqual(all_resp["count"], 13)
        self.assertEqual(len(all_resp["molecules"]), 13)

        alcohol_resp = get_molecules(category="alcohol", search=None)
        self.assertEqual(alcohol_resp["count"], 4)
        self.assertEqual(
            {mol.id for mol in alcohol_resp["molecules"]},
            {"methanol", "ethanol", "1-propanol", "2-propanol"},
        )

        search_resp = get_molecules(category=None, search="propanol")
        self.assertEqual(search_resp["count"], 2)

    def test_unknown_category_raises_404(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            get_molecules(category="nonexistent", search=None)
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("not found", ctx.exception.detail.lower())

    def test_get_single_molecule_and_unknown_404(self) -> None:
        aspirin = get_molecule("Aspirin")
        self.assertEqual(aspirin.id, "aspirin")
        self.assertEqual(aspirin.formula, "C9H8O4")
        self.assertEqual(aspirin.category, "pharmaceutical")

        with self.assertRaises(HTTPException) as ctx:
            get_molecule("unknown-molecule")
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("not found", ctx.exception.detail.lower())

    def test_categories_endpoint(self) -> None:
        resp = get_categories()
        self.assertEqual(resp["count"], 5)
        total = sum(cat.molecule_count for cat in resp["categories"])
        self.assertEqual(total, 13)

    def test_compare_endpoint_is_preserved(self) -> None:
        from unittest.mock import patch
        from pathlib import Path
        with patch("backend.app.HYDRATION_DATA_PATH",Path("missing-fixture.csv")):
            resp = compare_molecules()
        self.assertEqual(resp["status"], "data_not_available")
        self.assertNotIn("comparison", resp)

    def test_frontend_http_contract(self):
        client = TestClient(app)
        for path, key in (("/", "status"), ("/health", "status"),
                          ("/molecules?category=sugar", "molecules"),
                          ("/molecules/aspirin", "id"), ("/categories", "categories"),
                          ("/compare", "status")):
            with self.subTest(path=path):
                response = client.get(path, headers={"Origin": "http://localhost:5173"})
                self.assertEqual(response.status_code, 200)
                self.assertIn(key, response.json())
                self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:5173")
        for path, status in (("/molecules/bad_id", 422), ("/molecules/missing", 404),
                             ("/molecules?category=unknown", 404),
                             ("/compare?molecule_a=missing", 404),
                             ("/compare?molecule_a=2-propanol", 422)):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, status)
                self.assertIsInstance(response.json()["detail"], str)


if __name__ == "__main__":
    unittest.main()
