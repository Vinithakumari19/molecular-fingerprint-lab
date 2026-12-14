"""Tests for SDF validation, geometry checks, OpenFF coverage, and AM1-BCC handling."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
from rdkit import Chem

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from prepare_molecule import (
    compute_file_sha256,
    prepare_and_validate_molecule,
    run_preparation_report,
    validate_sdf_with_rdkit,
)


EXPECTED_SHA256 = {
    "1-propanol.sdf": "a21f37d51d2e0dbc6ef30cdf5401d3c4717c790f2732a57ba84209ba97436312",
    "2-propanol.sdf": "e18d75c103434211aa5604a02467b7dfd180059edc84dff4807706468db26d27",
}


def test_original_sdfs_untouched_and_valid():
    for filename, expected_sha in EXPECTED_SHA256.items():
        sdf_path = SIM_DIR / filename
        assert sdf_path.exists()
        assert compute_file_sha256(sdf_path) == expected_sha

    s1, c1 = validate_sdf_with_rdkit(
        SIM_DIR / "1-propanol.sdf",
        expected_formula="C3H8O",
        expected_smiles="CCCO",
        expected_atom_count=12,
        expected_hydrogen_count=8,
        expected_bond_count=11,
        alcohol_class="primary",
    )
    assert s1["canonical_smiles"] == "CCCO"
    assert all(v["status"] == "PASS" for v in c1.values())

    s2, c2 = validate_sdf_with_rdkit(
        SIM_DIR / "2-propanol.sdf",
        expected_formula="C3H8O",
        expected_smiles="CC(C)O",
        expected_atom_count=12,
        expected_hydrogen_count=8,
        expected_bond_count=11,
        alcohol_class="secondary",
    )
    assert s2["canonical_smiles"] == "CC(C)O"
    assert all(v["status"] == "PASS" for v in c2.values())


def test_isomer_swap_is_rejected():
    with pytest.raises(ValueError, match="Identity verification failed"):
        validate_sdf_with_rdkit(
            SIM_DIR / "1-propanol.sdf",
            expected_formula="C3H8O",
            expected_smiles="CC(C)O",
            expected_atom_count=12,
            expected_hydrogen_count=8,
            expected_bond_count=11,
            alcohol_class="secondary",
        )


def test_missing_hydrogens_detected_without_modifying_input(tmp_path):
    no_h_sdf = tmp_path / "no_h.sdf"
    mol = Chem.RemoveHs(next(Chem.SDMolSupplier(str(SIM_DIR / "1-propanol.sdf"), removeHs=False)))
    writer = Chem.SDWriter(str(no_h_sdf))
    writer.write(mol)
    writer.close()
    orig_sha = compute_file_sha256(no_h_sdf)

    derived_sdf = tmp_path / "derived_with_hs.sdf"
    with pytest.raises(ValueError, match="Hydrogen validation failed"):
        validate_sdf_with_rdkit(
            no_h_sdf,
            expected_formula="C3H8O",
            expected_smiles="CCCO",
            expected_atom_count=4,
            expected_hydrogen_count=8,
            expected_bond_count=3,
            derived_sdf_out=derived_sdf,
        )

    # Original input untouched; derived structure saved separately with 12 atoms
    assert compute_file_sha256(no_h_sdf) == orig_sha
    assert derived_sdf.exists()
    derived_mol = next(Chem.SDMolSupplier(str(derived_sdf), removeHs=False))
    assert derived_mol.GetNumAtoms() == 12


def test_close_contact_clash_rejected(tmp_path):
    mol = next(Chem.SDMolSupplier(str(SIM_DIR / "1-propanol.sdf"), removeHs=False))
    conf = mol.GetConformer(0)
    # Force two non-bonded atoms (0 and 3) to clash within 0.3 A
    p0 = conf.GetAtomPosition(0)
    conf.SetAtomPosition(3, (p0.x + 0.3, p0.y, p0.z))
    clash_sdf = tmp_path / "clash.sdf"
    writer = Chem.SDWriter(str(clash_sdf))
    writer.write(mol)
    writer.close()

    with pytest.raises(ValueError, match="close non-bonded clash"):
        validate_sdf_with_rdkit(
            clash_sdf,
            expected_formula="C3H8O",
            expected_smiles="CCCO",
            expected_atom_count=12,
            expected_hydrogen_count=8,
            expected_bond_count=11,
            alcohol_class="primary",
        )


def test_openff_coverage_and_explicit_am1bcc_failure_without_ambertools(tmp_path):
    prepared, report = run_preparation_report(
        "1-propanol", report_dir=tmp_path, strict=False
    )
    assert report["checks"]["structure_loading"]["status"] == "PASS"
    assert report["checks"]["molecular_identity"]["status"] == "PASS"
    assert report["checks"]["connectivity_and_alcohol_class"]["status"] == "PASS"
    assert report["checks"]["explicit_hydrogens"]["status"] == "PASS"
    assert report["checks"]["geometry_and_contacts"]["status"] == "PASS"
    assert report["checks"]["openff_sage_parameter_coverage"]["status"] == "PASS"

    amber_available = bool(shutil.which("sqm") and shutil.which("antechamber"))
    if amber_available:
        assert report["checks"]["am1bcc_charge_assignment"]["status"] == "PASS"
        assert report["checks"]["openmm_interchange_conversion"]["status"] == "PASS"
        assert prepared is not None
        assert abs(prepared.total_partial_charge) < 1e-4
    else:
        assert report["checks"]["am1bcc_charge_assignment"]["status"] == "FAIL"
        assert report["checks"]["openmm_interchange_conversion"]["status"] == "NOT RUN"
        assert prepared is None
        with pytest.raises(RuntimeError, match="Refusing silent fallback"):
            prepare_and_validate_molecule("1-propanol", report_dir=tmp_path)


def test_am1bcc_live_execution_when_ambertools_installed(tmp_path):
    if not (shutil.which("sqm") and shutil.which("antechamber")):
        pytest.skip("AmberTools (sqm/antechamber) unavailable on this host OS; AM1-BCC skipped.")

    for mol_id in ("1-propanol", "2-propanol"):
        prep = prepare_and_validate_molecule(mol_id, report_dir=tmp_path)
        assert prep.atom_count == 12
        assert abs(prep.total_partial_charge) < 1e-4
