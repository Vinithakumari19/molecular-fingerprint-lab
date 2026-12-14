"""Read and compare independently verified hydration simulation results."""

import csv
import json
import math
from statistics import mean

from backend.schema import EXTENDED, IDENTITY, ML_FEATURES, PRESET, validate_csv

FEATURES = ML_FEATURES[:3]
COLUMNS = IDENTITY + FEATURES
SOURCES = {"sample", "simulation"}
STATUSES = {"not_run", "failed", "completed", "verified"}


def load_hydration_data(file_path, molecule_ids):
    """Validate the CSV and index results by molecule, preset, source and seed."""
    results = {}
    with open(file_path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames == list(EXTENDED):
            records = validate_csv(file_path)
            if not all(m in molecule_ids for m, _ in records):
                raise ValueError("Unknown molecule in production CSV")
            return {
                (m, PRESET, "simulation", seed): ("verified", record["features"])
                for (m, seed), record in records.items()
            }
        if reader.fieldnames != list(COLUMNS):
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
    if not isinstance(definition, dict) or not definition:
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
