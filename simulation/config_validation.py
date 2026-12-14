"""Strict schema, type, physical-unit, and scientific-consistency validation
for simulation_config.json.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "simulation_config.json"


class ConfigValidationError(ValueError):
    """Raised when simulation_config.json contains missing, invalid, or contradictory settings."""


def _is_real_number(value: Any) -> bool:
    """Return True for int/float values excluding booleans and non-finite floats."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def _is_strict_int(value: Any) -> bool:
    """Return True for integer values excluding booleans."""
    return isinstance(value, int) and not isinstance(value, bool)


def _require_keys(mapping: Dict[str, Any], required: Iterable[str], context: str) -> None:
    if not isinstance(mapping, dict):
        raise ConfigValidationError(f"{context} must be a JSON object/dict.")
    missing = [key for key in required if key not in mapping]
    if missing:
        raise ConfigValidationError(f"Missing required keys in {context}: {missing}")


def validate_simulation_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate keys, types, physical units, and preset isolation in simulation_config.json."""
    _require_keys(
        config,
        ("schema_version", "scientific_parameters", "molecules", "presets", "feature_extraction"),
        "root config",
    )

    sci = config["scientific_parameters"]
    _require_keys(
        sci,
        (
            "force_field",
            "force_field_name",
            "water_model",
            "modeller_water_xml",
            "partial_charge_method",
            "temperature_k",
            "pressure_bar",
            "periodic_boundary_conditions",
            "electrostatics",
            "nonbonded_cutoff_nm",
            "vdw_switch_width_nm",
            "long_range_dispersion_correction",
            "timestep_fs",
            "constraints",
            "langevin_friction_per_ps",
            "barostat_frequency_steps",
        ),
        "scientific_parameters",
    )

    if sci["force_field"] != "openff-2.1.0.offxml":
        raise ConfigValidationError(
            f"Unsupported force_field '{sci['force_field']}'. Expected 'openff-2.1.0.offxml' (OpenFF Sage 2.1.0)."
        )
    if sci["water_model"] != "tip3p":
        raise ConfigValidationError(
            f"Unsupported water_model '{sci['water_model']}'. Expected 'tip3p'."
        )
    if sci["partial_charge_method"] != "am1bcc":
        raise ConfigValidationError(
            f"Unsupported partial_charge_method '{sci['partial_charge_method']}'. Expected 'am1bcc'."
        )
    if not isinstance(sci["periodic_boundary_conditions"], bool) or not sci["periodic_boundary_conditions"]:
        raise ConfigValidationError("periodic_boundary_conditions must be boolean true.")
    if sci["electrostatics"] != "PME":
        raise ConfigValidationError(
            f"Unsupported electrostatics '{sci['electrostatics']}'. Expected 'PME' for periodic TIP3P hydration."
        )
    if sci["constraints"] != "HBonds":
        raise ConfigValidationError(
            f"Unsupported constraints '{sci['constraints']}'. Expected 'HBonds' for 2 fs integration."
        )
    if not isinstance(sci["long_range_dispersion_correction"], bool):
        raise ConfigValidationError("long_range_dispersion_correction must be a boolean.")

    positive_floats = (
        ("temperature_k", 0.0, 2000.0),
        ("pressure_bar", 0.0, 10000.0),
        ("nonbonded_cutoff_nm", 0.4, 3.0),
        ("vdw_switch_width_nm", 0.0, 1.0),
        ("timestep_fs", 0.1, 4.0),
        ("langevin_friction_per_ps", 0.01, 100.0),
    )
    for key, low, high in positive_floats:
        val = sci[key]
        if not _is_real_number(val) or not (low < float(val) <= high):
            raise ConfigValidationError(
                f"scientific_parameters.{key} must be a finite number in ({low}, {high}], got {val!r}."
            )

    if float(sci["vdw_switch_width_nm"]) >= float(sci["nonbonded_cutoff_nm"]):
        raise ConfigValidationError("vdw_switch_width_nm must be smaller than nonbonded_cutoff_nm.")

    if not _is_strict_int(sci["barostat_frequency_steps"]) or sci["barostat_frequency_steps"] <= 0:
        raise ConfigValidationError("barostat_frequency_steps must be a positive integer.")

    # Molecules validation
    molecules = config["molecules"]
    _require_keys(molecules, ("1-propanol", "2-propanol"), "molecules")
    for mol_id, spec in molecules.items():
        ctx = f"molecules.{mol_id}"
        _require_keys(
            spec,
            (
                "name",
                "sdf_path",
                "expected_formula",
                "expected_smiles",
                "expected_atom_count",
                "expected_hydrogen_count",
            ),
            ctx,
        )
        if not isinstance(spec["name"], str) or not spec["name"].strip():
            raise ConfigValidationError(f"{ctx}.name must be a non-empty string.")
        if not isinstance(spec["sdf_path"], str) or not spec["sdf_path"].strip():
            raise ConfigValidationError(f"{ctx}.sdf_path must be a non-empty string.")
        if not _is_strict_int(spec["expected_atom_count"]) or spec["expected_atom_count"] <= 0:
            raise ConfigValidationError(f"{ctx}.expected_atom_count must be a positive integer.")
        if not _is_strict_int(spec["expected_hydrogen_count"]) or spec["expected_hydrogen_count"] < 0:
            raise ConfigValidationError(f"{ctx}.expected_hydrogen_count must be a non-negative integer.")
        if spec["expected_hydrogen_count"] > spec["expected_atom_count"]:
            raise ConfigValidationError(f"{ctx}.expected_hydrogen_count exceeds expected_atom_count.")

    # Presets validation & strict smoke_test vs research_production separation
    presets = config["presets"]
    _require_keys(presets, ("smoke_test", "research_production"), "presets")
    timestep_ps = float(sci["timestep_fs"]) * 1e-3

    for preset_name, preset in presets.items():
        ctx = f"presets.{preset_name}"
        _require_keys(
            preset,
            (
                "description",
                "is_production_scientific_data",
                "box_padding_nm",
                "nvt_steps",
                "npt_steps",
                "production_steps",
                "dcd_report_interval",
                "state_report_interval",
                "replicate_seeds",
            ),
            ctx,
        )
        if not isinstance(preset["is_production_scientific_data"], bool):
            raise ConfigValidationError(f"{ctx}.is_production_scientific_data must be a boolean.")
        if not _is_real_number(preset["box_padding_nm"]) or float(preset["box_padding_nm"]) <= 0.0:
            raise ConfigValidationError(f"{ctx}.box_padding_nm must be > 0.")

        for step_key in ("nvt_steps", "npt_steps", "production_steps", "dcd_report_interval", "state_report_interval"):
            if not _is_strict_int(preset[step_key]) or preset[step_key] <= 0:
                raise ConfigValidationError(f"{ctx}.{step_key} must be a positive integer.")

        if preset["dcd_report_interval"] > preset["production_steps"]:
            raise ConfigValidationError(
                f"{ctx}.dcd_report_interval ({preset['dcd_report_interval']}) exceeds production_steps ({preset['production_steps']})."
            )

        # Consistency between explicit ps fields (if present) and step counts
        for ps_key, step_key in (
            ("nvt_equilibration_ps", "nvt_steps"),
            ("npt_equilibration_ps", "npt_steps"),
            ("production_ps", "production_steps"),
        ):
            if ps_key in preset:
                if not _is_real_number(preset[ps_key]) or float(preset[ps_key]) <= 0.0:
                    raise ConfigValidationError(f"{ctx}.{ps_key} must be > 0.")
                expected_ps = preset[step_key] * timestep_ps
                if abs(float(preset[ps_key]) - expected_ps) > 1e-6:
                    raise ConfigValidationError(
                        f"{ctx}.{ps_key}={preset[ps_key]} contradicts {step_key}*timestep_fs={expected_ps:.6f} ps."
                    )

        seeds = preset["replicate_seeds"]
        if not isinstance(seeds, list) or len(seeds) == 0 or not all(_is_strict_int(s) and s >= 0 for s in seeds):
            raise ConfigValidationError(f"{ctx}.replicate_seeds must be a non-empty list of non-negative integers.")
        if len(set(seeds)) != len(seeds):
            raise ConfigValidationError(f"{ctx}.replicate_seeds must not contain duplicate seeds: {seeds}")

    if presets["smoke_test"]["is_production_scientific_data"] is not False:
        raise ConfigValidationError("presets.smoke_test.is_production_scientific_data must be false.")
    if presets["research_production"]["is_production_scientific_data"] is not True:
        raise ConfigValidationError("presets.research_production.is_production_scientific_data must be true.")

    # Verify required research-production parameters cannot silently drift
    prod = presets["research_production"]
    if float(sci["temperature_k"]) != 298.15:
        raise ConfigValidationError("Expected research temperature_k == 298.15 K.")
    if float(sci["pressure_bar"]) != 1.0:
        raise ConfigValidationError("Expected research pressure_bar == 1.0 bar.")
    if float(sci["timestep_fs"]) != 2.0:
        raise ConfigValidationError("Expected research timestep_fs == 2.0 fs.")
    if prod["nvt_steps"] != 50000 or prod["npt_steps"] != 125000 or prod["production_steps"] != 1500000:
        raise ConfigValidationError(
            "research_production step counts must correspond to 100 ps NVT, 250 ps NPT, and 3 ns production at 2 fs."
        )
    if prod["replicate_seeds"] != [101, 202, 303]:
        raise ConfigValidationError("research_production replicate_seeds must be [101, 202, 303].")

    # Feature extraction config
    fe = config["feature_extraction"]
    _require_keys(
        fe,
        (
            "rdf_r_min_nm",
            "rdf_r_max_nm",
            "rdf_bin_width_nm",
            "first_shell_cutoff_nm",
            "second_shell_cutoff_nm",
            "hbond_donor_acceptor_cutoff_nm",
            "hbond_dha_min_angle_deg",
            "hbond_residence_max_lag_frames",
        ),
        "feature_extraction",
    )
    if not _is_real_number(fe["rdf_r_min_nm"]) or float(fe["rdf_r_min_nm"]) < 0.0:
        raise ConfigValidationError("feature_extraction.rdf_r_min_nm must be >= 0.")
    if not _is_real_number(fe["rdf_r_max_nm"]) or float(fe["rdf_r_max_nm"]) <= float(fe["rdf_r_min_nm"]):
        raise ConfigValidationError("feature_extraction.rdf_r_max_nm must be > rdf_r_min_nm.")
    if not _is_real_number(fe["rdf_bin_width_nm"]) or float(fe["rdf_bin_width_nm"]) <= 0.0:
        raise ConfigValidationError("feature_extraction.rdf_bin_width_nm must be > 0.")
    if not _is_real_number(fe["first_shell_cutoff_nm"]) or float(fe["first_shell_cutoff_nm"]) <= 0.0:
        raise ConfigValidationError("feature_extraction.first_shell_cutoff_nm must be > 0.")
    if not _is_real_number(fe["second_shell_cutoff_nm"]) or float(fe["second_shell_cutoff_nm"]) <= float(fe["first_shell_cutoff_nm"]):
        raise ConfigValidationError("feature_extraction.second_shell_cutoff_nm must be > first_shell_cutoff_nm.")
    if not _is_real_number(fe["hbond_donor_acceptor_cutoff_nm"]) or float(fe["hbond_donor_acceptor_cutoff_nm"]) <= 0.0:
        raise ConfigValidationError("feature_extraction.hbond_donor_acceptor_cutoff_nm must be > 0.")
    if not _is_real_number(fe["hbond_dha_min_angle_deg"]) or not (0.0 < float(fe["hbond_dha_min_angle_deg"]) <= 180.0):
        raise ConfigValidationError("feature_extraction.hbond_dha_min_angle_deg must be in (0, 180].")
    if not _is_strict_int(fe["hbond_residence_max_lag_frames"]) or fe["hbond_residence_max_lag_frames"] <= 0:
        raise ConfigValidationError("feature_extraction.hbond_residence_max_lag_frames must be a positive integer.")

    return config


def load_and_validate_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load simulation_config.json and validate its schema, units, and scientific invariants."""
    if not config_path.exists():
        raise FileNotFoundError(f"Simulation config file not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return validate_simulation_config(raw)
