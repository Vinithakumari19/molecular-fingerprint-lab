"""Read and compare independently verified hydration simulation results."""

import csv
import json
import math
from statistics import mean

FEATURES = ("water_count", "hydrogen_bonds", "rdf_peak")
COLUMNS = ("molecule_id", "seed", "preset", "source", "status", "provenance", *FEATURES)
EXTENDED = (
    *COLUMNS,
    "rdf_peak_r_angstrom",
    "hbond_residence_ps",
    "dipole_cos_theta_shell1",
    "tetrahedral_order_q_shell1",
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
SOURCES = {"sample", "simulation"}
STATUSES = {"not_run", "failed", "completed", "verified"}


def load_hydration_data(file_path, molecule_ids):
    """Validate the CSV and index results by molecule, preset, source and seed."""
    results = {}
    with open(file_path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames not in (list(COLUMNS), list(EXTENDED)):
            raise ValueError("Unexpected hydration CSV header.")
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("Wrong number of fields.")
                molecule = row["molecule_id"]
                if molecule not in molecule_ids:
                    raise ValueError(f"Unknown molecule ID: {molecule!r}.")
                seed = int(row["seed"])
                if seed <= 0:
                    raise ValueError("Seed must be a positive integer.")
                preset, source, status = (
                    row[key] for key in ("preset", "source", "status")
                )
                if (
                    not preset.strip()
                    or source not in SOURCES
                    or status not in STATUSES
                ):
                    raise ValueError("Invalid preset, source, or status.")
                values = {
                    feature: float(row[feature]) if row[feature].strip() else None
                    for feature in FEATURES
                }
                present = [value for value in values.values() if value is not None]
                if any(not math.isfinite(value) or value < 0 for value in present):
                    raise ValueError(
                        "Hydration features must be finite and nonnegative."
                    )
                if status in {"not_run", "failed"} and present:
                    raise ValueError(
                        "Unrun and failed simulations must have blank features."
                    )
                if status == "verified" and (
                    source != "simulation"
                    or not row["provenance"].strip()
                    or len(present) != len(FEATURES)
                ):
                    raise ValueError(
                        "Verified rows require simulation provenance and every feature."
                    )
                for field in reader.fieldnames[len(COLUMNS) :]:
                    val = float(row[field])
                    low, high = {
                        "dipole_cos_theta_shell1": (-1, 1),
                        "tetrahedral_order_q_shell1": (-3, 1),
                    }.get(field, (0, math.inf))
                    if (
                        not math.isfinite(val)
                        or not low <= val <= high
                        or status != "verified"
                    ):
                        raise ValueError("Invalid extended feature")
                key = (molecule, preset, source, seed)
                if key in results:
                    raise ValueError("Duplicate molecule, preset, source and seed.")
                results[key] = (status, values)
            except ValueError as error:
                raise ValueError(
                    f"Hydration CSV line {reader.line_num}: {error}"
                ) from error
    return results


def research_seeds(config_path, preset):
    """Read the required seeds from the simulation team's configuration."""
    with open(config_path, encoding="utf-8") as handle:
        config = json.load(handle)
    presets = config.get("presets") if isinstance(config, dict) else None
    definition = presets.get(preset) if isinstance(presets, dict) else None
    if not isinstance(definition, dict):
        raise ValueError("Research preset is missing or invalid.")
    seeds = definition.get("replicate_seeds", [])
    if (
        definition.get("is_production_scientific_data") is not True
        or not isinstance(seeds, list)
        or any(type(seed) is not int or seed <= 0 for seed in seeds)
        or len(seeds) < 2
        or len(seeds) != len(set(seeds))
    ):
        raise ValueError("Research preset must specify distinct independent seeds.")
    return seeds


def compare_hydration_data(data, molecule_ids, preset, seeds):
    """Average each feature over the required verified seeds for each molecule."""
    by_molecule = {}
    for molecule in molecule_ids:
        rows = [data.get((molecule, preset, "simulation", seed)) for seed in seeds]
        if any(row is None or row[0] != "verified" for row in rows):
            return None
        by_molecule[molecule] = [row[1] for row in rows]
    return {
        feature: {
            molecule: mean(row[feature] for row in rows)
            for molecule, rows in by_molecule.items()
        }
        for feature in FEATURES
    }
