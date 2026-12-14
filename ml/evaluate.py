"""Build the public dataset only from six locally verified production runs."""

import csv
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from backend.schema import (
    EXTENDED,
    EXTRA_FEATURES,
    ML_FEATURES,
    NAMES,
    PRESET,
    ROOT,
    SEEDS,
)

FEATURES = list(ML_FEATURES)
EXTRA = list(EXTRA_FEATURES)


def read_run(folder, molecule, seed):
    d = folder / molecule / PRESET / f"seed_{seed}"
    hashes = json.loads((d / "verified.json").read_text())
    for name in [
        "production.dcd",
        "equilibrated.pdb",
        "md_state.csv",
        "final.pdb",
        "provenance.json",
        f"{molecule}_features.json",
        f"{molecule}_rdf.csv",
    ]:
        with (d / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != hashes[name]:
                raise ValueError(f"Changed file {d / name}")
    p = json.loads((d / "provenance.json").read_text())
    f = json.loads((d / f"{molecule}_features.json").read_text())
    config = json.loads(
        (ROOT / "simulation/simulation_config.json").read_text(encoding="utf8")
    )
    if not (
        p["status"] == "completed"
        and p["preset"] == f["preset"] == PRESET
        and p["seed"] == f["replicate_id"] == seed
        and p["molecule_id"] == f["molecule_id"] == molecule
        and p["scientific_parameters"] == config["scientific_parameters"]
        and p["preset_parameters"] == config["presets"][PRESET]
        and f["n_frames"] == 3000
        and p["is_production_scientific_data"] is True
        and f["is_production_scientific_data"] is True
    ):
        raise ValueError(f"Protocol mismatch {d}")
    with (d / f"{molecule}_rdf.csv").open() as stream:
        rdf = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    if len(rdf) != 200 or not np.isfinite([f[k] for k in FEATURES + EXTRA]).all():
        raise ValueError("Incomplete fingerprint")
    p["outputs"] = {
        k: f"{molecule}/{PRESET}/seed_{seed}/" + Path(v).name
        for k, v in p["outputs"].items()
    }
    return {
        "molecule": molecule,
        "seed": seed,
        "sha256": hashes["production.dcd"],
        "provenance": p,
        "features": {k: f[k] for k in FEATURES + EXTRA},
        "rdf": rdf,
    }


def folds(runs):
    pairs = [(r["molecule"], r["seed"]) for r in runs]
    if (
        len(pairs) != 6
        or set(pairs) != {(m, s) for m in NAMES for s in SEEDS}
        or len({r["sha256"] for r in runs}) != 6
    ):
        raise ValueError("Need six unique production trajectories")
    groups = np.array([r["seed"] for r in runs])
    return list(LeaveOneGroupOut().split(groups, groups=groups))


def evaluate(runs):
    splits = folds(runs)
    x = np.array([[r["features"][k] for k in FEATURES] for r in runs])
    y = np.array([NAMES.index(r["molecule"]) for r in runs])
    scores = []
    weights = []
    for name, model in [
        ("Logistic regression", LogisticRegression()),
        ("Random forest", RandomForestClassifier(n_estimators=300, random_state=42)),
        ("Linear SVM", SVC(kernel="linear")),
    ]:
        pred = np.full_like(y, -1)
        for train, test in splits:
            pipe = make_pipeline(StandardScaler(), model).fit(x[train], y[train])
            pred[test] = pipe.predict(x[test])
            if name == "Random forest":
                weights.append(model.feature_importances_)
        scores.append(
            {
                "name": name,
                "accuracy": accuracy_score(y, pred),
                "macroF1": f1_score(y, pred, average="macro"),
                "matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
                "predictions": pred.tolist(),
            }
        )
    pca = PCA(n_components=2)
    coords = pca.fit_transform(StandardScaler().fit_transform(x))
    return {
        "scores": scores,
        "classes": list(NAMES),
        "importance": dict(zip(FEATURES, np.mean(weights, axis=0).tolist())),
        "variance": pca.explained_variance_ratio_.tolist(),
        "points": [
            {"molecule": r["molecule"], "seed": r["seed"], "x": float(a), "y": float(b)}
            for r, (a, b) in zip(runs, coords)
        ],
    }


def publish(folder, destination):
    """Validate both staged files before replacing either public artifact."""
    from backend.publication import load_publication

    destination.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=destination) as temp:
        stage = Path(temp)
        scores = _generate(folder, stage)
        files = [stage / name for name in ("hydration_features.csv", "benchmark.json")]
        if load_publication(*files)["ml_status"] != "verified":
            raise ValueError("Evaluation replay failed")
        for path in files:
            path.replace(destination / path.name)
        print(json.dumps(scores, indent=1))


def _generate(folder, destination):
    runs = [read_run(folder, m, s) for m in NAMES for s in SEEDS]
    result = evaluate(runs)
    stats = {}
    for m in NAMES:
        stats[m] = {}
        for k in FEATURES + EXTRA:
            values = [r["features"][k] for r in runs if r["molecule"] == m]
            sd = float(np.std(values, ddof=1))
            stats[m][k] = {"mean": float(np.mean(values)), "sd": sd, "se": sd / 3**0.5}
    payload = json.dumps(
        {"runs": runs, "stats": stats, "ml": result}, allow_nan=False, indent=1
    )
    destination.mkdir(exist_ok=True, parents=True)
    with (destination / "hydration_features.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(EXTENDED)
        for r in runs:
            writer.writerow(
                [
                    r["molecule"],
                    r["seed"],
                    PRESET,
                    "simulation",
                    "verified",
                    "sha256:" + r["sha256"],
                    *r["features"].values(),
                ]
            )
    (destination / "benchmark.json").write_text(payload)
    return result["scores"]


if __name__ == "__main__":
    publish(
        Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "simulation/outputs",
        Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data",
    )
