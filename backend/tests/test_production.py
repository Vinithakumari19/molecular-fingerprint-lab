from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from rdkit import Chem

from backend.app import app, registry
from ml.evaluate import folds, read_run, NAMES

client = TestClient(app)


def test_structure_sources():
    for name in registry.molecule_ids:
        response = client.get(f"/molecules/{name}/structure")
        assert response.status_code == 200
        result = response.json()
        mol = Chem.MolFromMolBlock(result["sdf"])
        assert mol.GetConformer().Is3D()
        expected = Chem.MolFromSmiles(registry.get_molecule(name).smiles)
        assert mol.GetNumAtoms() == expected.GetNumAtoms()
        assert mol.GetNumBonds() == expected.GetNumBonds()
        assert mol.HasSubstructMatch(expected, useChirality=True)
        assert ("input SDF" in result["source"]) == (name in NAMES)
    assert client.get("/molecules/unknown/structure").status_code == 404


def test_empty_corrupt(tmp_path):
    with patch("backend.app.HYDRATION_DATA_PATH", tmp_path / "hydration_features.csv"):
        assert client.get("/benchmark").json()["runs"] == []
        (tmp_path / "benchmark.json").write_text("{")
        assert client.get("/benchmark").status_code == 503


def test_missing_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_run(tmp_path, NAMES[0], 101)
    with pytest.raises(ValueError):
        folds([])


def test_publication():
    if not Path("data/benchmark.json").exists():
        pytest.skip("No production publication")
    response = client.get("/benchmark")
    assert response.status_code == 200
    result = response.json()
    runs = result["runs"]
    assert len(runs) == 6
    assert client.get("/compare").json()["status"] == "success"
    assert (
        client.get("/compare?molecule_a=methanol").json()["status"]
        == "data_not_available"
    )
    for train, test in folds(runs):
        assert len(train) == 4 and len(test) == 2
        assert not {runs[i]["seed"] for i in train} & {runs[i]["seed"] for i in test}
        assert {runs[i]["molecule"] for i in test} == set(NAMES)
    assert len(result["ml"]["scores"]) == 3
    for model in result["ml"]["scores"]:
        assert sum(map(sum, model["matrix"])) == 6
        assert len(model["predictions"]) == 6
    runs[0]["sha256"] = runs[1]["sha256"]
    with pytest.raises(ValueError):
        folds(runs)


def test_published_metrics_and_integrity(tmp_path):
    import json
    import shutil
    from ml.evaluate import evaluate

    source = Path("data/benchmark.json")
    if not source.exists():
        pytest.skip("No production publication")
    payload = json.loads(source.read_text())
    assert evaluate(payload["runs"]) == payload["ml"]
    shutil.copyfile("data/hydration_features.csv", tmp_path / "hydration_features.csv")
    payload["runs"][0]["features"]["water_count"] += 1
    (tmp_path / "benchmark.json").write_text(json.dumps(payload))
    with patch("backend.app.HYDRATION_DATA_PATH", tmp_path / "hydration_features.csv"):
        assert client.get("/benchmark").status_code == 503
