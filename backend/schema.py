"""Run-level production contract shared by publication, validation and API."""

import csv
import math
import re
from pathlib import Path

NAMES = ("1-propanol", "2-propanol")
SEEDS = (101, 202, 303)
PRESET = "research_production"
IDENTITY = ("molecule_id", "seed", "preset", "source", "status", "provenance")
ML_FEATURES = (
    "water_count",
    "hydrogen_bonds",
    "rdf_peak",
    "rdf_peak_r_angstrom",
    "hbond_residence_ps",
    "dipole_cos_theta_shell1",
    "tetrahedral_order_q_shell1",
)
EXTRA_FEATURES = (
    "shell1_polar_waters",
    "shell1_nonpolar_waters",
    "shell2_waters",
    "rdf_carbon_peak",
    "hbonds_donor",
    "hbonds_acceptor",
    "water_count_std",
    "hbonds_std",
    "rdf_min1_r_angstrom",
)
DESCRIPTORS = ML_FEATURES + EXTRA_FEATURES
EXTENDED = IDENTITY + DESCRIPTORS
EXPECTED = {(m, s) for m in NAMES for s in SEEDS}
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_features(row):
    values = {}
    for name in DESCRIPTORS:
        text = row[name]
        require(
            re.fullmatch(
                r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", text, re.ASCII
            ),
            f"{name} must be numeric",
        )
        value = float(text)
        low, high = {
            "dipole_cos_theta_shell1": (-1, 1),
            "tetrahedral_order_q_shell1": (-3, 1),
            "rdf_peak_r_angstrom": (0, 10),
            "rdf_min1_r_angstrom": (0, 10),
        }.get(name, (0, math.inf))
        require(
            math.isfinite(value) and low <= value <= high,
            f"{name} outside allowed range",
        )
        values[name] = value
    for total, a, b in [
        ("water_count", "shell1_polar_waters", "shell1_nonpolar_waters"),
        ("hydrogen_bonds", "hbonds_donor", "hbonds_acceptor"),
    ]:
        require(
            math.isclose(values[total], values[a] + values[b], abs_tol=1e-8),
            f"Inconsistent {total} components",
        )
    require(
        0 < values["rdf_peak_r_angstrom"] <= values["rdf_min1_r_angstrom"],
        "Inconsistent RDF radii",
    )
    return values


def validate_csv(path):
    """Return indexed records after validating the entire final CSV, never partial data."""
    records = {}
    hashes = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        require(
            reader.fieldnames == list(EXTENDED),
            "Expected the ordered 22-column production header",
        )
        for row in reader:
            try:
                require(
                    None not in row and None not in row.values(), "Wrong field count"
                )
                require(row["seed"] in {str(s) for s in SEEDS}, "Unexpected seed")
                key = row["molecule_id"], int(row["seed"])
                require(
                    key in EXPECTED and key not in records,
                    f"Unexpected or duplicate run {key}",
                )
                require(
                    (row["preset"], row["source"], row["status"])
                    == (PRESET, "simulation", "verified"),
                    "Expected verified research_production simulation",
                )
                digest = row["provenance"]
                require(
                    re.fullmatch("sha256:[0-9a-f]{64}", digest)
                    and digest not in hashes,
                    "Invalid or repeated trajectory SHA-256",
                )
                hashes.add(digest)
                records[key] = {"sha256": digest[7:], "features": read_features(row)}
            except ValueError as exc:
                raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    require(
        records.keys() == EXPECTED, f"Missing runs {sorted(EXPECTED - records.keys())}"
    )
    return records
