"""Reproducible OpenMM + OpenFF explicit-solvent hydration MD workflow.

Stages:
  1. Solute validation & parameterization (prepare_molecule.py)
  2. TIP3P periodic water-box construction & OpenFF Sage 2.1.0 assignment
  3. Energy minimization
  4. NVT equilibration (298.15 K)
  5. NPT equilibration (298.15 K, 1.0 bar)
  6. Production MD trajectory generation
  7. Provenance metadata export (keeping trajectories out of Git)
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from export_metadata import finish_chunk, write_state_pdb
from prepare_molecule import (
    DEFAULT_CONFIG_PATH,
    load_simulation_config,
    prepare_and_validate_molecule,
)

SIMULATION_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_ROOT = SIMULATION_DIR / "outputs"


def _import_md_stack():
    """Import OpenMM and OpenFF runtime libraries."""
    try:
        import openmm
        from openmm import app, unit
        from openff.toolkit import ForceField, Molecule, Topology
        from openff.interchange import Interchange
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "OpenMM, OpenFF Toolkit, and OpenFF Interchange must be installed to run MD. "
            "Use the Google Colab notebook or a Linux conda-forge environment."
        ) from exc
    return openmm, app, unit, ForceField, Molecule, Topology, Interchange


def collect_software_versions() -> Dict[str, str]:
    """Record exact installed versions of key scientific packages."""
    versions: Dict[str, str] = {"python": platform.python_version()}
    for module_name in ("openmm", "openff.toolkit", "openff.interchange", "mdtraj", "rdkit", "numpy"):
        try:
            top_pkg = module_name.split(".")[0]
            mod = __import__(module_name, fromlist=["__version__"])
            ver = getattr(mod, "__version__", None)
            if ver is None and top_pkg != module_name:
                ver = getattr(__import__(top_pkg), "__version__", "unknown")
            versions[module_name] = str(ver or "unknown")
        except Exception:
            versions[module_name] = "not_installed"
    return versions


def select_openmm_platform(openmm_mod: Any, preferred: Optional[str] = None):
    """Select the fastest available OpenMM compute platform with CPU fallback."""
    available = [
        openmm_mod.Platform.getPlatform(i).getName()
        for i in range(openmm_mod.Platform.getNumPlatforms())
    ]

    if preferred and preferred not in available:
        raise RuntimeError(f"Requested platform {preferred} unavailable: {available}")
    if preferred and preferred in available:
        return openmm_mod.Platform.getPlatformByName(preferred), available

    for candidate in ("CUDA", "OpenCL", "CPU", "Reference"):
        if candidate in available:
            return openmm_mod.Platform.getPlatformByName(candidate), available

    raise RuntimeError(f"No usable OpenMM platform found. Available: {available}")


def build_solvated_interchange(
    prepared_solute: Any,
    box_padding_nm: float,
    sci_params: Dict[str, Any],
):
    """Solvate validated solute in TIP3P water and parameterize with OpenFF Sage."""
    _, app, unit, ForceField, Molecule, Topology, Interchange = _import_md_stack()

    solute_off = prepared_solute.off_molecule
    solute_top = Topology.from_molecules([solute_off])
    omm_solute_top = solute_top.to_openmm()
    omm_solute_pos = solute_off.conformers[0].to_openmm()

    modeller = app.Modeller(omm_solute_top, omm_solute_pos)
    water_template_ff = app.ForceField(sci_params["modeller_water_xml"])
    # Modeller queries the solute LJ radii before adding waters.
    vacuum = Interchange.from_smirnoff(force_field=ForceField(sci_params["force_field"]),
        topology=solute_top, charge_from_molecules=[solute_off]).to_openmm(combine_nonbonded_forces=True)
    water_template_ff.createSystem = lambda *args, **kwargs: vacuum
    import numpy as np
    xyz = np.asarray(omm_solute_pos.value_in_unit(unit.nanometer))
    side = np.linalg.norm(np.ptp(xyz, axis=0)) + 2 * box_padding_nm
    modeller.addSolvent(
        water_template_ff,
        model=sci_params["water_model"],
        boxSize=unit.Quantity([side]*3, unit.nanometer),
    )

    water_off = Molecule.from_smiles("O")
    water_off.name = "HOH"

    solvated_off_top = Topology.from_openmm(
        modeller.getTopology(),
        unique_molecules=[solute_off, water_off],
    )

    off_ff = ForceField(sci_params["force_field"])
    interchange = Interchange.from_smirnoff(
        force_field=off_ff,
        topology=solvated_off_top,
        charge_from_molecules=[solute_off],
    )

    omm_system = interchange.to_openmm(combine_nonbonded_forces=True)
    import openmm
    nb = next(f for f in omm_system.getForces() if isinstance(f, openmm.NonbondedForce))
    nb.setNonbondedMethod(nb.PME)
    nb.setCutoffDistance(sci_params["nonbonded_cutoff_nm"]*unit.nanometer)
    omm_topology = modeller.getTopology()
    omm_positions = modeller.getPositions()

    if not omm_system.usesPeriodicBoundaryConditions():
        raise RuntimeError("Constructed OpenMM system does not use periodic boundary conditions.")

    water_count = sum(1 for res in omm_topology.residues() if res.name in ("HOH", "WAT", "SOL"))
    return omm_system, omm_topology, omm_positions, water_count


def run_hydration_simulation(
    molecule_id: str,
    preset_name: str = "smoke_test",
    seed_override: Optional[int] = None,
    preferred_platform: Optional[str] = None,
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Dict[str, Any]:
    """Execute the full 7-stage explicit-solvent MD workflow for one molecule."""
    config = load_simulation_config(config_path)
    sci = config["scientific_parameters"]
    presets = config["presets"]
    if preset_name not in presets:
        raise KeyError(f"Unknown preset '{preset_name}'. Available: {list(presets.keys())}")

    preset = presets[preset_name]
    seeds = [seed_override] if seed_override is not None else list(preset["replicate_seeds"])

    openmm, app, unit, *_ = _import_md_stack()
    platform_obj, available_platforms = select_openmm_platform(openmm, preferred=preferred_platform)
    software_versions = collect_software_versions()

    prepared = prepare_and_validate_molecule(molecule_id, config_path=config_path)
    run_summaries = []

    for seed in seeds:
        run_dir = output_root / molecule_id / preset_name / f"seed_{seed}"
        run_dir.mkdir(parents=True, exist_ok=True)
        provenance_path = run_dir / "provenance.json"
        import random, hashlib
        random.seed(seed)
        marker = run_dir / "resume.json"
        key = hashlib.sha256(config_path.read_bytes() + prepared.sdf_path.read_bytes() + str(seed).encode()).hexdigest()
        if provenance_path.exists():
            old = json.loads(provenance_path.read_text())
            if old.get("status") == "completed":
                if old.get("input_sha256") != key:
                    raise ValueError("Existing run has different inputs")
                run_summaries.append(old)
                continue
        start_time = time.time()

        provenance: Dict[str, Any] = {
            "molecule_id": molecule_id,
            "molecule_name": prepared.name,
            "formula": prepared.formula,
            "canonical_smiles": prepared.canonical_smiles,
            "preset": preset_name,
            "is_production_scientific_data": bool(preset["is_production_scientific_data"]),
            "seed": int(seed),
            "input_sha256": key,
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "host_os": platform.platform(),
            "software_versions": software_versions,
            "scientific_parameters": sci,
            "preset_parameters": preset,
            "openmm_platform_selected": platform_obj.getName(),
            "openmm_platforms_available": available_platforms,
            "status": "running",
        }

        try:
            provenance["charges_e"] = prepared.off_molecule.partial_charges.magnitude.tolist()
            system, topology, positions, water_count = build_solvated_interchange(
                prepared_solute=prepared,
                box_padding_nm=float(preset["box_padding_nm"]),
                sci_params=sci,
            )
            provenance["solvated_water_molecules"] = water_count
            provenance["total_atoms"] = topology.getNumAtoms()

            integrator = openmm.LangevinMiddleIntegrator(
                float(sci["temperature_k"]) * unit.kelvin,
                float(sci["langevin_friction_per_ps"]) / unit.picosecond,
                float(sci["timestep_fs"]) * unit.femtoseconds,
            )
            integrator.setRandomNumberSeed(int(seed))

            simulation = app.Simulation(topology, system, integrator, platform_obj)
            simulation.context.setPositions(positions)

            # Stage 3: Energy minimization
            pre_min_e = simulation.context.getState(getEnergy=True).getPotentialEnergy()
            simulation.minimizeEnergy()
            post_min_e = simulation.context.getState(getEnergy=True).getPotentialEnergy()
            provenance["energy_pre_min_kj_mol"] = float(
                pre_min_e.value_in_unit(unit.kilojoules_per_mole)
            )
            provenance["energy_post_min_kj_mol"] = float(
                post_min_e.value_in_unit(unit.kilojoules_per_mole)
            )

            # Stage 4: NVT equilibration
            simulation.context.setVelocitiesToTemperature(
                float(sci["temperature_k"]) * unit.kelvin, int(seed)
            )
            simulation.step(int(preset["nvt_steps"]))

            # Stage 5: NPT equilibration (add barostat and reinitialize context)
            barostat = openmm.MonteCarloBarostat(
                float(sci["pressure_bar"]) * unit.bar,
                float(sci["temperature_k"]) * unit.kelvin,
                int(sci["barostat_frequency_steps"]),
            )
            barostat.setRandomNumberSeed(int(seed))
            system.addForce(barostat)
            simulation.context.reinitialize(preserveState=True)
            simulation.step(int(preset["npt_steps"]))

            # Save equilibrated starting structure PDB for MDTraj topology
            equil_pdb_path = run_dir / "equilibrated.pdb"
            if not marker.exists():
                equil_state = simulation.context.getState(getPositions=True, enforcePeriodicBox=True)
                provenance["equilibrated_box_nm"] = write_state_pdb(
                    app.PDBFile, simulation.topology, equil_state, equil_pdb_path, unit
                )

            # Stage 6: Production MD
            dcd_path = run_dir / "production.dcd"
            state_csv_path = run_dir / "md_state.csv"
            done = 0
            interval = preset["dcd_report_interval"]
            first = preset["nvt_steps"] + preset["npt_steps"] + interval
            if marker.exists():
                record = json.loads(marker.read_text())
                if not equil_pdb_path.exists() or "equilibrated_box_nm" not in record["provenance"]:
                    raise ValueError("Missing original equilibration metadata. Preserve this run and use its original runner.")
                if record["key"] != key:
                    raise RuntimeError("Checkpoint inputs changed")
                done = record["steps"]
                simulation.loadCheckpoint(str(run_dir / record["checkpoint"]))
                assert simulation.currentStep == preset["nvt_steps"] + preset["npt_steps"] + done
                for path, size in zip((dcd_path,state_csv_path),record["sizes"]):
                    if path.stat().st_size < size:
                        raise IOError("Incomplete checkpoint files")
                    with path.open("r+b") as handle:
                        handle.truncate(size)
                        if path == dcd_path:
                            handle.write(bytes.fromhex(record["header"]))
                provenance.update(record["provenance"])
            while done < preset["production_steps"]:
                chunk = min(50000, preset["production_steps"] - done)
                dcd = app.DCDReporter(str(dcd_path), preset["dcd_report_interval"], append=bool(done))
                with state_csv_path.open("a" if done else "w") as log:
                    stats = app.StateDataReporter(log, preset["state_report_interval"],
                        step=True,time=True,potentialEnergy=True,kineticEnergy=True,
                        temperature=True,density=True,volume=True,append=bool(done))
                    simulation.reporters = [dcd,stats]
                    simulation.step(chunk)
                    simulation.reporters.clear()
                dcd._out.close()
                done += chunk
                # Reopening DCDReporter combines a new starting step with the
                # cumulative frame count. Save a consistent header for restart.
                finish_chunk(dcd_path, first, interval, done // interval,
                             sci["timestep_fs"], simulation.currentStep)
                name = f"restart-{done}.chk"
                simulation.saveCheckpoint(str(run_dir / name))
                tmp = marker.with_suffix(".tmp")
                with dcd_path.open("rb") as fh:
                    header = fh.read(276).hex()
                tmp.write_text(json.dumps(dict(key=key,steps=done,checkpoint=name,
                    sizes=[dcd_path.stat().st_size,state_csv_path.stat().st_size],
                    header=header,provenance=provenance)))
                tmp.replace(marker)
                print(molecule_id,seed,done,flush=True)
            final_pdb_path = run_dir / "final.pdb"
            final_state = simulation.context.getState(getPositions=True, enforcePeriodicBox=True)
            provenance["final_box_nm"] = write_state_pdb(
                app.PDBFile, simulation.topology, final_state, final_pdb_path, unit
            )
            provenance["elapsed_seconds"] = round(time.time() - start_time, 2)
            provenance["completed_utc"] = datetime.now(timezone.utc).isoformat()
            provenance["outputs"] = {
                "equilibrated_pdb": str(equil_pdb_path),
                "final_pdb": str(final_pdb_path),
                "trajectory_dcd": str(dcd_path),
                "state_csv": str(state_csv_path),
            }
            provenance["status"] = "completed"
        except Exception as exc:
            provenance["elapsed_seconds"] = round(time.time() - start_time, 2)
            provenance["status"] = "failed"
            provenance["error"] = f"{type(exc).__name__}: {exc}"
            with provenance_path.open("w", encoding="utf-8") as handle:
                json.dump(provenance, handle, indent=2)
            raise

        with provenance_path.open("w", encoding="utf-8") as handle:
            json.dump(provenance, handle, indent=2)
        run_summaries.append(provenance)

    return {"molecule_id": molecule_id, "preset": preset_name, "runs": run_summaries}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run explicit-solvent OpenMM hydration MD for a registered solute."
    )
    parser.add_argument(
        "--molecule",
        required=True,
        choices=["1-propanol", "2-propanol"],
        help="Molecule ID to simulate.",
    )
    parser.add_argument(
        "--preset",
        default="smoke_test",
        choices=["smoke_test", "research_production"],
        help="Simulation preset (smoke_test is for pipeline validation only).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional single random seed override.",
    )
    parser.add_argument(
        "--platform",
        default=None,
        choices=["CUDA", "OpenCL", "CPU", "Reference"],
        help="Optional OpenMM platform override (defaults to fastest available).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to simulation_config.json.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT,
        help="Root output directory (ignored by Git).",
    )
    args = parser.parse_args()

    result = run_hydration_simulation(
        molecule_id=args.molecule,
        preset_name=args.preset,
        seed_override=args.seed,
        preferred_platform=args.platform,
        config_path=args.config,
        output_root=args.output_dir,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
