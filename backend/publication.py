"""Check the compact publication independently of any raw trajectory download."""

import json
import math
from functools import lru_cache
from statistics import mean, stdev

from backend.schema import (
    DESCRIPTORS,
    EXPECTED,
    ML_FEATURES,
    NAMES,
    PRESET,
    ROOT,
    SEEDS,
    require,
    validate_csv,
)

SITES = ("g_polar_oxygen", "g_nonpolar_carbon", "g_heavy_total")


def same_value(actual, expected):
    """Match a JSON result to a calculation, allowing floating-point roundoff."""
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(same_value(actual[k], v) for k, v in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(same_value(a, b) for a, b in zip(actual, expected))
        )
    if isinstance(expected, float):
        return (
            type(actual) in (float, int)
            and math.isfinite(actual)
            and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-10)
        )
    return type(actual) is type(expected) and actual == expected


@lru_cache(maxsize=4)
def replay(inputs):
    # Recompute only when the ordered run identity or one of the seven inputs changes.
    from ml.evaluate import evaluate

    return evaluate(
        [
            {
                "molecule": m,
                "seed": s,
                "sha256": d,
                "features": dict(zip(ML_FEATURES, values)),
            }
            for m, s, d, values in inputs
        ]
    )


def check_rdf(run):
    bins = run["rdf"]
    require(isinstance(bins, list) and len(bins) == 200, "Incomplete RDF")
    for i, b in enumerate(bins):
        require(
            isinstance(b, dict)
            and set(b) == {"r_angstrom", *SITES}
            and all(
                type(v) in (int, float) and math.isfinite(v) and v >= 0
                for v in b.values()
            )
            and abs(b["r_angstrom"] - (i + 0.5) * 0.05) < 1e-4,
            f"Bad RDF bin {i}",
        )
    peak = max(range(len(bins)), key=lambda i: bins[i][SITES[0]])
    minimum = min(bins[peak : peak + 40], key=lambda b: b[SITES[0]])
    f = run["features"]
    require(
        math.isclose(bins[peak][SITES[0]], f["rdf_peak"], abs_tol=1e-6)
        and math.isclose(
            max(b[SITES[1]] for b in bins), f["rdf_carbon_peak"], abs_tol=1e-6
        )
        and abs(bins[peak]["r_angstrom"] - f["rdf_peak_r_angstrom"]) < 1e-4
        and abs(minimum["r_angstrom"] - f["rdf_min1_r_angstrom"]) < 1e-4,
        "RDF and fingerprint disagree",
    )


def load_publication(
    csv_path, json_path, config_path=ROOT / "simulation/simulation_config.json"
):
    data = json.loads(json_path.read_text(encoding="utf8"))
    records = validate_csv(csv_path)
    cfg = json.loads(config_path.read_text(encoding="utf8"))
    protocol = cfg["presets"][PRESET]
    require(
        protocol["is_production_scientific_data"] is True
        and protocol["replicate_seeds"] == list(SEEDS),
        "Protocol mismatch",
    )
    runs = data["runs"]
    require(
        isinstance(runs, list)
        and len(runs) == len(EXPECTED)
        and {(r["molecule"], r["seed"]) for r in runs} == EXPECTED,
        "Incomplete publication",
    )
    for r in runs:
        m, s = r["molecule"], r["seed"]
        rec = records[m, s]
        p = r["provenance"]
        require(
            type(s) is int
            and rec["sha256"] == r["sha256"]
            and same_value(r["features"], rec["features"]),
            "CSV and run disagree",
        )
        require(
            p["status"] == "completed"
            and p["molecule_id"] == m
            and p["seed"] == s
            and p["preset"] == PRESET
            and p["is_production_scientific_data"] is True
            and same_value(p["preset_parameters"], protocol)
            and same_value(p["scientific_parameters"], cfg["scientific_parameters"]),
            "Invalid production provenance",
        )
        check_rdf(r)
    stats = {m: {} for m in NAMES}
    for m in NAMES:
        for k in DESCRIPTORS:
            vals = [r["features"][k] for r in runs if r["molecule"] == m]
            sd = stdev(vals)
            stats[m][k] = {
                "mean": mean(vals),
                "sd": sd,
                "se": sd / math.sqrt(len(vals)),
            }
    require(same_value(data["stats"], stats), "Invalid summary statistics")
    result = {"runs": runs, "stats": stats, "ml": None, "ml_status": "missing"}
    json.dumps(result, allow_nan=False)
    if data.get("ml") is not None:
        try:
            inputs = tuple(
                (
                    r["molecule"],
                    r["seed"],
                    r["sha256"],
                    tuple(r["features"][k] for k in ML_FEATURES),
                )
                for r in runs
            )
            expected = replay(inputs)
            require(
                same_value(data["ml"], expected),
                "Evaluation does not match grouped replay",
            )
            result.update(ml=data["ml"], ml_status="verified")
        except (ValueError, ArithmeticError, TypeError, ImportError, RuntimeError):
            # Keep validated hydration data available when only the report fails.
            result["ml_status"] = "invalid"
    return result
