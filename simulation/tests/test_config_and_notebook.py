"""Tests for configuration validation and Colab notebook structure."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import nbformat
import pytest

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from config_validation import (
    ConfigValidationError,
    load_and_validate_config,
    validate_simulation_config,
)


def test_default_simulation_config_validates():
    cfg = load_and_validate_config(SIM_DIR / "simulation_config.json")
    sci = cfg["scientific_parameters"]
    assert sci["force_field"] == "openff-2.1.0.offxml"
    assert sci["water_model"] == "tip3p"
    assert sci["partial_charge_method"] == "am1bcc"
    assert sci["temperature_k"] == 298.15
    assert sci["pressure_bar"] == 1.0
    assert sci["timestep_fs"] == 2.0
    assert sci["nonbonded_cutoff_nm"] == 0.9

    prod = cfg["presets"]["research_production"]
    assert prod["is_production_scientific_data"] is True
    assert prod["nvt_equilibration_ps"] == 100.0
    assert prod["npt_equilibration_ps"] == 250.0
    assert prod["production_ps"] == 3000.0
    assert prod["replicate_seeds"] == [101, 202, 303]

    smoke = cfg["presets"]["smoke_test"]
    assert smoke["is_production_scientific_data"] is False


@pytest.mark.parametrize(
    "mutator",
    [
        lambda c: c["scientific_parameters"].update({"force_field": "gaff2.offxml"}),
        lambda c: c["scientific_parameters"].update({"water_model": "opc"}),
        lambda c: c["scientific_parameters"].update({"partial_charge_method": "gasteiger"}),
        lambda c: c["scientific_parameters"].update({"temperature_k": True}),
        lambda c: c["scientific_parameters"].update({"timestep_fs": -1.0}),
        lambda c: c["presets"]["smoke_test"].update({"is_production_scientific_data": True}),
        lambda c: c["presets"]["research_production"].update({"replicate_seeds": [101, 101]}),
        lambda c: c["presets"]["research_production"].update({"production_ps": 100.0}),
        lambda c: c["feature_extraction"].update({"second_shell_cutoff_nm": 0.2}),
    ],
)
def test_invalid_configs_are_rejected(mutator):
    cfg = copy.deepcopy(load_and_validate_config(SIM_DIR / "simulation_config.json"))
    mutator(cfg)
    with pytest.raises(ConfigValidationError):
        validate_simulation_config(cfg)


def test_colab_notebook_structure_and_relative_paths():
    nb_path = SIM_DIR / "molecular_fingerprint_benchmark.ipynb"
    nb = nbformat.read(nb_path, as_version=4)
    nbformat.validate(nb)

    full_source = "\n".join(cell.source for cell in nb.cells)
    assert "C:\\\\" not in full_source and "C:\\" not in full_source
    for required_heading in (
        "Project Introduction",
        "Runtime Requirements",
        "Dependency Installation",
        "Package & Hardware Verification",
        "Repository Download",
        "SDF Loading",
        "Molecular Preparation",
        "TIP3P Solvation",
        "Smoke-Test Execution",
        "Feature Extraction",
        "Data Visualization",
        "Troubleshooting",
        "Scientific Limitations",
    ):
        assert required_heading in full_source
    assert json.loads(nb_path.read_text(encoding="utf-8"))["nbformat"] == 4
