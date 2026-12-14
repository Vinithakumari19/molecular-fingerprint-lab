"""Mutation tests on throwaway copies of the compact publication."""

import csv
import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.schema import EXTENDED, ROOT, validate_csv
from ml.evaluate import FEATURES, folds

client = TestClient(app)


@pytest.fixture
def pair(tmp_path, monkeypatch):
    path = tmp_path / "hydration_features.csv"
    path.write_bytes((ROOT / "data" / path.name).read_bytes())
    report = tmp_path / "benchmark.json"
    report.write_bytes((ROOT / "data" / report.name).read_bytes())
    monkeypatch.setattr("backend.app.HYDRATION_DATA_PATH", path)
    return path, report


@pytest.mark.parametrize(
    "field,value",
    [
        ("seed", "42"),
        ("seed", "101.0"),
        ("molecule_id", "methanol"),
        ("preset", "smoke_test"),
        ("source", "sample"),
        ("status", "completed"),
        ("provenance", "verified.json"),
        ("dipole_cos_theta_shell1", "-1.1"),
        ("tetrahedral_order_q_shell1", "1.2"),
        ("shell2_waters", "NaN"),
        ("hbonds_std", "inf"),
        ("water_count", ""),
        ("water_count_std", "-1"),
        ("hbonds_acceptor", "0"),
        ("rdf_peak_r_angstrom", "11"),
        ("rdf_min1_r_angstrom", "1"),
        ("shell1_polar_waters", "1_2"),
    ],
)
def test_invalid_csv(pair, field, value):
    path, _ = pair
    rows = list(csv.reader(path.read_text().splitlines()))
    rows[1][EXTENDED.index(field)] = value
    with path.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    with pytest.raises(ValueError, match="line 2"):
        validate_csv(path)
    assert client.get("/benchmark").status_code == 503
    assert client.get("/compare").json()["status"] == "error"


@pytest.mark.parametrize(
    "mutation", ["short", "duplicate", "digest", "order", "extra", "quote", "missing"]
)
def test_bad_table(pair, mutation):
    path, _ = pair
    lines = path.read_text().splitlines()
    if mutation == "short":
        lines.pop()
    if mutation == "duplicate":
        lines.append(lines[1])
    if mutation == "digest":
        lines[2] = lines[2].replace(lines[2].split(",")[5], lines[1].split(",")[5])
    if mutation == "order":
        lines[0] = lines[0].replace("molecule_id,seed", "seed,molecule_id")
    if mutation == "extra":
        lines[1] += ","
    if mutation == "quote":
        lines[1] = '"' + lines[1]
    path.write_text("\n".join(lines))
    if mutation == "missing":
        path.unlink()
    with pytest.raises((ValueError, csv.Error, FileNotFoundError)):
        validate_csv(path)
    assert client.get("/benchmark").status_code == 503


@pytest.mark.parametrize(
    "mutation",
    [
        "no report",
        "wrong type",
        "empty scores",
        "accuracy",
        "f1",
        "predictions",
        "matrix",
        "importance",
        "pca",
        "variance",
        "labels",
    ],
)
def test_ml_invalid_does_not_hide_hydration(pair, mutation):
    _, path = pair
    payload = json.loads(path.read_text())
    ml = payload["ml"]
    if mutation == "no report":
        del payload["ml"]
    if mutation == "wrong type":
        payload["ml"] = []
    if mutation == "empty scores":
        ml["scores"] = []
    if mutation == "accuracy":
        ml["scores"][0]["accuracy"] = -1
    if mutation == "f1":
        ml["scores"][1]["macroF1"] = float("nan")
    if mutation == "predictions":
        ml["scores"][0]["predictions"].reverse()
    if mutation == "matrix":
        ml["scores"][0]["matrix"] = [[6, 0], [0, 0]]
    if mutation == "importance":
        ml["importance"] = {}
    if mutation == "pca":
        ml["points"][0]["x"] += 1
    if mutation == "variance":
        ml["variance"] = [1, 1]
    if mutation == "labels":
        ml["classes"].reverse()
    path.write_text(json.dumps(payload))
    result = client.get("/benchmark").json()
    assert len(result["runs"]) == 6 and result["ml"] is None
    assert result["ml_status"] == ("missing" if mutation == "no report" else "invalid")


@pytest.mark.parametrize(
    "mutation",
    [
        "flag",
        "preset",
        "temperature",
        "bins",
        "radius",
        "negative",
        "wrong peak",
        "se",
        "sha",
        "duplicate",
    ],
)
def test_corrupt_publication(pair, mutation):
    _, path = pair
    data = json.loads(path.read_text())
    run = data["runs"][0]
    if mutation == "flag":
        run["provenance"]["is_production_scientific_data"] = False
    if mutation == "preset":
        run["provenance"]["preset"] = "smoke_test"
    if mutation == "temperature":
        run["provenance"]["scientific_parameters"]["temperature_k"] += 1
    if mutation == "bins":
        run["rdf"].pop()
    if mutation == "radius":
        run["rdf"][0]["r_angstrom"] = float("nan")
    if mutation == "negative":
        run["rdf"][1]["g_heavy_total"] = -1
    if mutation == "wrong peak":
        run["rdf"][1]["g_polar_oxygen"] = 25
    if mutation == "se":
        data["stats"]["1-propanol"]["rdf_peak"]["se"] += 1
    if mutation == "sha":
        run["sha256"] = "a" * 64
    if mutation == "duplicate":
        data["runs"][1] = run
    path.write_text(json.dumps(data))
    assert client.get("/benchmark").status_code == 503


def test_leakage_and_reversed_pair(pair):
    payload = client.get("/benchmark").json()
    assert payload["ml_status"] == "verified"
    assert len(FEATURES) == 7 and set(FEATURES) == set(EXTENDED[6:13])
    runs = payload["runs"]
    tests = []
    for train, test in folds(runs):
        tests.extend(test)
        for field in ("seed", "sha256"):
            assert {runs[i][field] for i in train}.isdisjoint(
                runs[i][field] for i in test
            )
    assert sorted(tests) == list(range(len(runs)))
    result = client.get("/compare?molecule_a=2-propanol&molecule_b=1-propanol").json()
    for k, row in result["comparison"].items():
        assert row == {m: stats[k]["mean"] for m, stats in payload["stats"].items()}


def test_validator_cli(pair):
    path, _ = pair
    for expected in (0, 1):
        p = subprocess.run(
            [sys.executable, "-m", "backend.validate_csv", str(path)],
            capture_output=True,
            check=False,
        )
        assert p.returncode == expected
        path.write_text("invalid")
