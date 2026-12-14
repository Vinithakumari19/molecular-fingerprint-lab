"""Integration tests for OpenFF Sage 2.1.0 + TIP3P + OpenMM engine and provenance."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import openmm
from openmm import app, unit
from openff.toolkit import Molecule
import pytest

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from config_validation import load_and_validate_config
from prepare_molecule import PreparedSolute, compute_file_sha256
from run_simulation import (
    _close_simulation_reporters,
    _verify_trajectory_readability,
    build_solvated_interchange,
    run_hydration_simulation,
    select_openmm_platform,
)
from extract_features import extract_features_from_trajectory


def _make_synthetic_charge_prepared_solute(molecule_id: str) -> PreparedSolute:
    """Create a PreparedSolute with synthetic Gasteiger charges strictly for unit-testing
    OpenFF Sage 2.1.0 + TIP3P + OpenMM mechanics when AmberTools is absent.
    Never used for scientific output or production runs.
    """
    cfg = load_and_validate_config(SIM_DIR / "simulation_config.json")
    spec = cfg["molecules"][molecule_id]
    sdf_path = SIM_DIR.parent / spec["sdf_path"]
    off_mol = Molecule.from_file(str(sdf_path), file_format="SDF")
    off_mol.name = molecule_id
    off_mol.assign_partial_charges("gasteiger")
    return PreparedSolute(
        molecule_id=molecule_id,
        name=spec["name"],
        sdf_path=sdf_path,
        sdf_sha256=compute_file_sha256(sdf_path),
        formula=spec["expected_formula"],
        canonical_smiles=spec["expected_smiles"],
        atom_count=12,
        hydrogen_count=8,
        total_partial_charge=float(sum(off_mol.partial_charges.magnitude)),
        partial_charge_method="synthetic_test_gasteiger_not_am1bcc",
        force_field=cfg["scientific_parameters"]["force_field"],
        off_molecule=off_mol,
        validation_report={"synthetic_test": True},
    )


def test_tip3p_openff_solvation_openmm_minimization_dynamics_and_features(tmp_path):
    cfg = load_and_validate_config(SIM_DIR / "simulation_config.json")
    sci = cfg["scientific_parameters"]
    prep = _make_synthetic_charge_prepared_solute("1-propanol")

    system, topology, positions, water_count, sys_val = build_solvated_interchange(
        prepared_solute=prep,
        box_padding_nm=1.0,
        sci_params=sci,
    )
    assert water_count > 100
    assert sys_val["nonbonded_method"] == "PME"
    assert sys_val["cutoff_nm"] == 0.9
    assert abs(sys_val["total_system_charge_e"]) < 1e-4
    assert sys_val["tip3p_verified"]["q_O"] == pytest.approx(-0.834, abs=1e-3)
    assert sys_val["tip3p_verified"]["q_H"] == pytest.approx(0.417, abs=1e-3)

    # Run very short OpenMM minimization + NVT + NPT + 4-frame DCD in tmp_path
    platform_obj, _ = select_openmm_platform(openmm, preferred="CPU")
    integrator = openmm.LangevinMiddleIntegrator(
        298.15 * unit.kelvin, 1.0 / unit.picosecond, 2.0 * unit.femtoseconds
    )
    integrator.setRandomNumberSeed(42)
    sim = app.Simulation(topology, system, integrator, platform_obj)
    sim.context.setPositions(positions)

    e_before = sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(
        unit.kilojoules_per_mole
    )
    sim.minimizeEnergy(maxIterations=100)
    e_after = sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(
        unit.kilojoules_per_mole
    )
    assert e_after <= e_before

    sim.context.setVelocitiesToTemperature(298.15 * unit.kelvin, 42)
    sim.step(20)

    barostat = openmm.MonteCarloBarostat(1.0 * unit.bar, 298.15 * unit.kelvin, 10)
    barostat.setRandomNumberSeed(42)
    system.addForce(barostat)
    sim.context.reinitialize(preserveState=True)
    sim.step(20)

    pdb_path = tmp_path / "equilibrated.pdb"
    state = sim.context.getState(getPositions=True, enforcePeriodicBox=True)
    with pdb_path.open("w", encoding="utf-8") as handle:
        app.PDBFile.writeFile(sim.topology, state.getPositions(), handle)

    dcd_path = tmp_path / "production.dcd"
    sim.reporters.append(app.DCDReporter(str(dcd_path), 10))
    sim.step(40)
    _close_simulation_reporters(sim)
    del sim

    traj_check = _verify_trajectory_readability(
        dcd_path=dcd_path,
        topology_path=pdb_path,
        expected_frames=4,
        expected_atoms=topology.getNumAtoms(),
    )
    assert traj_check["n_frames"] == 4
    assert traj_check["coordinates_finite"] is True

    prov_path = tmp_path / "provenance.json"
    prov_path.write_text(
        json.dumps(
            {
                "molecule_id": "1-propanol",
                "preset": "synthetic_unit_test",
                "is_production_scientific_data": False,
                "seed": 42,
                "total_atoms": topology.getNumAtoms(),
                "force_field": "OpenFF Sage 2.1.0",
                "scientific_parameters": sci,
                "preset_parameters": {"dcd_report_interval": 10},
            }
        ),
        encoding="utf-8",
    )

    fe_out = tmp_path / "features"
    res = extract_features_from_trajectory(
        molecule_id="1-propanol",
        trajectory_path=dcd_path,
        topology_path=pdb_path,
        provenance_path=prov_path,
        output_dir=fe_out,
    )
    assert res["summary"]["n_frames"] == 4
    assert res["summary"]["frame_interval_ps"] == pytest.approx(0.02, abs=1e-6)
    assert (fe_out / "1-propanol_rdf.csv").exists()
    assert (fe_out / "1-propanol_per_frame_metrics.csv").exists()
    assert (fe_out / "1-propanol_rdf.png").exists()


def test_full_smoke_test_with_am1bcc_or_explicit_failure(tmp_path):
    amber_available = bool(shutil.which("sqm") and shutil.which("antechamber"))
    if amber_available:
        res = run_hydration_simulation(
            molecule_id="1-propanol",
            preset_name="smoke_test",
            output_root=tmp_path,
        )
        run = res["runs"][0]
        assert run["status"] == "completed"
        assert Path(run["outputs"]["trajectory_dcd"]).exists()
    else:
        with pytest.raises(RuntimeError, match="Refusing silent fallback"):
            run_hydration_simulation(
                molecule_id="1-propanol",
                preset_name="smoke_test",
                output_root=tmp_path,
            )
        status_file = tmp_path / "smoke_test" / "1-propanol" / "seed_42" / "execution_status.json"
        assert status_file.exists()
        status_data = json.loads(status_file.read_text(encoding="utf-8"))
        assert status_data["overall_status"] == "FAIL"
        assert status_data["stages"][0]["stage"] == "molecular_preparation"
