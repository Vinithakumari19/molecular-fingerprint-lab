"""Reproducible OpenMM + OpenFF explicit-solvent hydration MD workflow.

Stages:
  1. Solute validation & AM1-BCC parameterization (prepare_molecule.py)
  2. TIP3P periodic water-box construction & OpenFF Sage 2.1.0 assignment
  3. OpenMM system & TIP3P parameter validation
  4. Energy minimization
  5. NVT equilibration (298.15 K)
  6. NPT equilibration (298.15 K, 1.0 bar)
  7. Production MD trajectory generation
  8. Trajectory readability check & provenance export (keeping trajectories out of Git)
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import platform
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from config_validation import DEFAULT_CONFIG_PATH, load_and_validate_config
from prepare_molecule import (
    PreparedSolute,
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
            "Use simulation/environment.yml on Linux/WSL2/Colab or simulation/requirements.txt."
        ) from exc
    return openmm, app, unit, ForceField, Molecule, Topology, Interchange


def collect_software_versions() -> Dict[str, str]:
    """Record exact installed versions of key scientific packages."""
    versions: Dict[str, str] = {"python": platform.python_version()}
    for module_name in (
        "openmm",
        "openff.toolkit",
        "openff.interchange",
        "mdtraj",
        "rdkit",
        "numpy",
        "scipy",
        "pandas",
        "matplotlib",
    ):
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

    if preferred:
        if preferred not in available:
            raise RuntimeError(
                f"Requested OpenMM platform '{preferred}' not available. Available: {available}"
            )
        return openmm_mod.Platform.getPlatformByName(preferred), available

    for candidate in ("CUDA", "OpenCL", "CPU", "Reference"):
        if candidate in available:
            return openmm_mod.Platform.getPlatformByName(candidate), available

    raise RuntimeError(f"No usable OpenMM platform found. Available: {available}")


def _extract_solute_vdw_radii_nm(
    solute_off: Any, force_field_file: str
) -> List[float]:
    """Compute per-atom vdW radius (0.5 * 2^(1/6) * sigma) from OpenFF Sage."""
    openmm, _, unit, ForceField, _, Topology, Interchange = _import_md_stack()
    ff = ForceField(force_field_file)
    top = Topology.from_molecules([solute_off])
    ic = Interchange.from_smirnoff(
        force_field=ff, topology=top, charge_from_molecules=[solute_off]
    )
    sys = ic.to_openmm()
    nonbonded = next(
        (f for f in sys.getForces() if isinstance(f, openmm.NonbondedForce)), None
    )
    if nonbonded is None:
        raise RuntimeError("Vacuum solute OpenMM system lacks a NonbondedForce.")

    two_sixth_half = 0.5 * (2.0 ** (1.0 / 6.0))
    radii_nm: List[float] = []
    for idx in range(sys.getNumParticles()):
        _, sigma, eps = nonbonded.getParticleParameters(idx)
        sigma_nm = float(sigma.value_in_unit(unit.nanometer))
        eps_kj = float(eps.value_in_unit(unit.kilojoules_per_mole))
        if eps_kj > 0.0 and sigma_nm > 0.0:
            radii_nm.append(two_sixth_half * sigma_nm)
        else:
            # Hydrogens with zero LJ epsilon still need a steric exclusion radius
            radii_nm.append(0.11)
    return radii_nm


def _combine_solute_and_filtered_waters(
    solute_top: Any,
    solute_pos_nm: np.ndarray,
    water_top: Any,
    water_pos_nm: np.ndarray,
    solute_radii_nm: List[float],
    box_length_nm: float,
    unit_mod: Any,
    app_mod: Any,
) -> Tuple[Any, Any, int, int]:
    """Merge centered solute and non-overlapping TIP3P waters into one OpenMM Topology."""
    from copy import deepcopy

    water_o_vdw_nm = 0.5 * (2.0 ** (1.0 / 6.0)) * 0.315075
    clash_buffer_nm = 0.02
    cutoffs_nm = np.asarray(solute_radii_nm, dtype=float) + water_o_vdw_nm + clash_buffer_nm

    new_top = app_mod.Topology()
    box_vectors = (
        app_mod.modeller.Vec3(box_length_nm, 0.0, 0.0),
        app_mod.modeller.Vec3(0.0, box_length_nm, 0.0),
        app_mod.modeller.Vec3(0.0, 0.0, box_length_nm),
    ) * unit_mod.nanometer
    new_top.setPeriodicBoxVectors(box_vectors)

    atom_map: Dict[Any, Any] = {}
    combined_positions_nm: List[np.ndarray] = []

    for chain in solute_top.chains():
        new_chain = new_top.addChain(chain.id)
        for res in chain.residues():
            new_res = new_top.addResidue(res.name, new_chain, res.id, res.insertionCode)
            for atom in res.atoms():
                new_atom = new_top.addAtom(
                    atom.name, atom.element, new_res, atom.id, atom.formalCharge
                )
                atom_map[atom] = new_atom
                combined_positions_nm.append(solute_pos_nm[atom.index].copy())
    for bond in solute_top.bonds():
        new_top.addBond(atom_map[bond[0]], atom_map[bond[1]], bond.type, bond.order)

    # Filter waters using minimum-image distances against all solute atoms
    water_chain = new_top.addChain()
    kept_waters = 0
    removed_waters = 0
    for res in water_top.residues():
        res_atoms = list(res.atoms())
        o_atoms = [a for a in res_atoms if a.element.symbol == "O"]
        if len(o_atoms) != 1 or len(res_atoms) != 3:
            continue
        ow_pos = water_pos_nm[o_atoms[0].index]
        deltas = solute_pos_nm - ow_pos[None, :]
        deltas -= box_length_nm * np.round(deltas / box_length_nm)
        dists = np.linalg.norm(deltas, axis=1)
        if np.any(dists < cutoffs_nm):
            removed_waters += 1
            continue

        new_res = new_top.addResidue(res.name, water_chain, res.id, res.insertionCode)
        res_map: Dict[Any, Any] = {}
        for atom in res_atoms:
            new_atom = new_top.addAtom(
                atom.name, atom.element, new_res, atom.id, atom.formalCharge
            )
            res_map[atom] = new_atom
            combined_positions_nm.append(water_pos_nm[atom.index].copy())
        # Add O-H bonds inside water residue
        o_atom = o_atoms[0]
        for h_atom in res_atoms:
            if h_atom is not o_atom:
                new_top.addBond(res_map[o_atom], res_map[h_atom])
        kept_waters += 1

    if kept_waters == 0:
        raise RuntimeError("Water box construction kept 0 water molecules.")

    pos_quantity = np.asarray(combined_positions_nm, dtype=float) * unit_mod.nanometer
    return new_top, pos_quantity, kept_waters, removed_waters


def validate_openmm_system(
    omm_system: Any,
    omm_topology: Any,
    solute_atom_count: int,
    water_count: int,
    sci_params: Dict[str, Any],
) -> Dict[str, Any]:
    """Verify PBC, PME cutoff, charge neutrality, constraints, and TIP3P parameters."""
    openmm, _, unit, *_ = _import_md_stack()

    if not omm_system.usesPeriodicBoundaryConditions():
        raise RuntimeError("Constructed OpenMM system does not use periodic boundary conditions.")

    expected_particles = solute_atom_count + 3 * water_count
    if omm_system.getNumParticles() != expected_particles or omm_topology.getNumAtoms() != expected_particles:
        raise RuntimeError(
            f"Atom count mismatch: system={omm_system.getNumParticles()}, "
            f"topology={omm_topology.getNumAtoms()}, expected={expected_particles}."
        )

    box_vecs = omm_system.getDefaultPeriodicBoxVectors()
    box_lengths_nm = [
        float(box_vecs[i][i].value_in_unit(unit.nanometer)) for i in range(3)
    ]
    cutoff_cfg_nm = float(sci_params["nonbonded_cutoff_nm"])
    if min(box_lengths_nm) <= 2.0 * cutoff_cfg_nm:
        raise RuntimeError(
            f"Periodic box lengths {box_lengths_nm} nm are too small for cutoff {cutoff_cfg_nm} nm."
        )

    nonbonded = next(
        (f for f in omm_system.getForces() if isinstance(f, openmm.NonbondedForce)), None
    )
    if nonbonded is None:
        raise RuntimeError("OpenMM System is missing NonbondedForce.")

    if nonbonded.getNonbondedMethod() != openmm.NonbondedForce.PME:
        raise RuntimeError(
            f"Expected NonbondedForce.PME, got method {nonbonded.getNonbondedMethod()}."
        )

    actual_cutoff_nm = float(nonbonded.getCutoffDistance().value_in_unit(unit.nanometer))
    if abs(actual_cutoff_nm - cutoff_cfg_nm) > 1e-4:
        raise RuntimeError(
            f"Nonbonded cutoff mismatch: OpenMM={actual_cutoff_nm} nm vs config={cutoff_cfg_nm} nm."
        )

    total_charge_e = 0.0
    for idx in range(omm_system.getNumParticles()):
        q, _, _ = nonbonded.getParticleParameters(idx)
        total_charge_e += float(q.value_in_unit(unit.elementary_charge))
    if abs(total_charge_e) > 1e-3:
        raise RuntimeError(f"System net charge is non-neutral: {total_charge_e:.6f} e.")

    # Verify TIP3P water parameters on the first water residue
    first_w = solute_atom_count
    q_o, sig_o, eps_o = nonbonded.getParticleParameters(first_w)
    q_h1, _, eps_h1 = nonbonded.getParticleParameters(first_w + 1)
    q_h2, _, eps_h2 = nonbonded.getParticleParameters(first_w + 2)

    q_o_val = float(q_o.value_in_unit(unit.elementary_charge))
    q_h1_val = float(q_h1.value_in_unit(unit.elementary_charge))
    q_h2_val = float(q_h2.value_in_unit(unit.elementary_charge))
    sig_o_nm = float(sig_o.value_in_unit(unit.nanometer))
    eps_o_kj = float(eps_o.value_in_unit(unit.kilojoules_per_mole))

    if abs(q_o_val - (-0.834)) > 1e-3 or abs(q_h1_val - 0.417) > 1e-3 or abs(q_h2_val - 0.417) > 1e-3:
        raise RuntimeError(
            f"Water charges do not match TIP3P: O={q_o_val}, H1={q_h1_val}, H2={q_h2_val}"
        )
    if abs(sig_o_nm - 0.31507) > 1e-3 or eps_o_kj <= 0.5:
        raise RuntimeError(
            f"Water LJ parameters do not match TIP3P: sigma={sig_o_nm} nm, eps={eps_o_kj} kJ/mol"
        )
    if float(eps_h1.value_in_unit(unit.kilojoules_per_mole)) != 0.0 or float(eps_h2.value_in_unit(unit.kilojoules_per_mole)) != 0.0:
        raise RuntimeError("TIP3P water hydrogens must have zero LJ epsilon.")

    return {
        "total_particles": expected_particles,
        "solute_atoms": solute_atom_count,
        "water_molecules": water_count,
        "box_lengths_nm": [round(x, 4) for x in box_lengths_nm],
        "nonbonded_method": "PME",
        "cutoff_nm": round(actual_cutoff_nm, 4),
        "dispersion_correction": bool(nonbonded.getUseDispersionCorrection()),
        "switching_function": bool(nonbonded.getUseSwitchingFunction()),
        "switching_distance_nm": round(
            float(nonbonded.getSwitchingDistance().value_in_unit(unit.nanometer)), 4
        )
        if nonbonded.getUseSwitchingFunction()
        else None,
        "num_constraints": int(omm_system.getNumConstraints()),
        "total_system_charge_e": round(total_charge_e, 6),
        "tip3p_verified": {
            "q_O": round(q_o_val, 4),
            "q_H": round(q_h1_val, 4),
            "sigma_O_nm": round(sig_o_nm, 6),
            "epsilon_O_kj_mol": round(eps_o_kj, 6),
        },
    }


def build_solvated_interchange(
    prepared_solute: PreparedSolute,
    box_padding_nm: float,
    sci_params: Dict[str, Any],
) -> Tuple[Any, Any, Any, int, Dict[str, Any]]:
    """Solvate validated solute in TIP3P water and parameterize with OpenFF Sage 2.1.0."""
    openmm, app, unit, ForceField, Molecule, Topology, Interchange = _import_md_stack()

    solute_off = prepared_solute.off_molecule
    solute_top = Topology.from_molecules([solute_off])
    omm_solute_top = solute_top.to_openmm()
    solute_pos_nm = np.asarray(
        solute_off.conformers[0].to_openmm().value_in_unit(unit.nanometer),
        dtype=float,
    )

    solute_center = 0.5 * (solute_pos_nm.min(axis=0) + solute_pos_nm.max(axis=0))
    solute_radius_nm = float(np.max(np.linalg.norm(solute_pos_nm - solute_center, axis=1)))
    min_pbc_box_nm = 2.5 * float(sci_params["nonbonded_cutoff_nm"])
    box_length_nm = max(2.0 * (solute_radius_nm + box_padding_nm), min_pbc_box_nm)

    # Center solute inside periodic cubic box [0, box_length_nm]^3
    box_center = np.array([0.5 * box_length_nm] * 3, dtype=float)
    centered_solute_pos_nm = solute_pos_nm - solute_center + box_center

    # Generate pure TIP3P solvent box without solute (avoids amber14/tip3p.xml UNK template error)
    water_modeller = app.Modeller(app.Topology(), [] * unit.nanometer)
    water_template_ff = app.ForceField(sci_params["modeller_water_xml"])
    water_modeller.addSolvent(
        water_template_ff,
        model=sci_params["water_model"],
        boxSize=(box_length_nm, box_length_nm, box_length_nm) * unit.nanometer,
    )
    water_pos_nm = np.asarray(
        water_modeller.getPositions().value_in_unit(unit.nanometer), dtype=float
    )

    solute_radii_nm = _extract_solute_vdw_radii_nm(solute_off, sci_params["force_field"])
    omm_topology, omm_positions, water_count, removed_waters = _combine_solute_and_filtered_waters(
        solute_top=omm_solute_top,
        solute_pos_nm=centered_solute_pos_nm,
        water_top=water_modeller.getTopology(),
        water_pos_nm=water_pos_nm,
        solute_radii_nm=solute_radii_nm,
        box_length_nm=box_length_nm,
        unit_mod=unit,
        app_mod=app,
    )

    water_off = Molecule.from_smiles("O")
    water_off.name = "HOH"

    solvated_off_top = Topology.from_openmm(
        omm_topology,
        unique_molecules=[solute_off, water_off],
    )

    off_ff = ForceField(sci_params["force_field"])
    interchange = Interchange.from_smirnoff(
        force_field=off_ff,
        topology=solvated_off_top,
        charge_from_molecules=[solute_off],
    )

    omm_system = interchange.to_openmm()
    sys_validation = validate_openmm_system(
        omm_system=omm_system,
        omm_topology=omm_topology,
        solute_atom_count=solute_off.n_atoms,
        water_count=water_count,
        sci_params=sci_params,
    )
    sys_validation["removed_clashing_waters"] = removed_waters

    return omm_system, omm_topology, omm_positions, water_count, sys_validation


def _close_simulation_reporters(simulation: Any) -> None:
    """Flush and close all OpenMM reporter file handles before reading DCD outputs."""
    for rep in list(simulation.reporters):
        for attr in ("_out", "_dcd"):
            handle = getattr(rep, attr, None)
            if handle is not None:
                close_fn = getattr(handle, "close", None)
                if callable(close_fn):
                    try:
                        close_fn()
                    except Exception:
                        pass
                # Also check nested _file on DCDFile
                inner = getattr(handle, "_file", None)
                if inner is not None and callable(getattr(inner, "close", None)):
                    try:
                        inner.close()
                    except Exception:
                        pass
    simulation.reporters.clear()


def _verify_trajectory_readability(
    dcd_path: Path,
    topology_path: Path,
    expected_frames: int,
    expected_atoms: int,
) -> Dict[str, Any]:
    """Load generated DCD trajectory with MDTraj and validate frame/atom integrity."""
    import mdtraj as md

    traj = md.load(str(dcd_path), top=str(topology_path))
    if traj.n_frames != expected_frames:
        raise RuntimeError(
            f"Trajectory frame mismatch: got {traj.n_frames}, expected {expected_frames}."
        )
    if traj.n_atoms != expected_atoms:
        raise RuntimeError(
            f"Trajectory atom mismatch: got {traj.n_atoms}, expected {expected_atoms}."
        )
    if not bool(np.all(np.isfinite(traj.xyz))):
        raise RuntimeError("Trajectory contains non-finite coordinates.")
    if traj.unitcell_lengths is None or not bool(np.all(np.isfinite(traj.unitcell_lengths))):
        raise RuntimeError("Trajectory is missing finite periodic box dimensions.")

    return {
        "n_frames": int(traj.n_frames),
        "n_atoms": int(traj.n_atoms),
        "box_lengths_first_frame_nm": [
            round(float(x), 4) for x in traj.unitcell_lengths[0]
        ],
        "coordinates_finite": True,
    }


def _configure_run_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger(f"md_sim_{log_path.parent.name}_{id(log_path)}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    return logger


def run_hydration_simulation(
    molecule_id: str,
    preset_name: str = "smoke_test",
    seed_override: Optional[int] = None,
    preferred_platform: Optional[str] = None,
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Dict[str, Any]:
    """Execute the explicit-solvent MD workflow for one molecule."""
    config = load_and_validate_config(config_path)
    sci = config["scientific_parameters"]
    presets = config["presets"]
    if preset_name not in presets:
        raise KeyError(f"Unknown preset '{preset_name}'. Available: {list(presets.keys())}")

    preset = presets[preset_name]
    seeds = [seed_override] if seed_override is not None else list(preset["replicate_seeds"])

    openmm, app, unit, *_ = _import_md_stack()
    platform_obj, available_platforms = select_openmm_platform(openmm, preferred=preferred_platform)
    software_versions = collect_software_versions()

    run_summaries: List[Dict[str, Any]] = []

    for seed in seeds:
        run_dir = output_root / preset_name / molecule_id / f"seed_{seed}"
        run_dir.mkdir(parents=True, exist_ok=True)
        provenance_path = run_dir / "provenance.json"
        status_path = run_dir / "execution_status.json"
        effective_cfg_path = run_dir / "effective_config.json"
        log_path = run_dir / "simulation.log"
        logger = _configure_run_logger(log_path)

        effective_config = {
            "molecule_id": molecule_id,
            "preset_name": preset_name,
            "seed": int(seed),
            "scientific_parameters": deepcopy(sci),
            "preset_parameters": deepcopy(preset),
        }
        with effective_cfg_path.open("w", encoding="utf-8") as handle:
            json.dump(effective_config, handle, indent=2)

        stages: List[Dict[str, Any]] = []

        def _record_stage(
            name: str, status: str, elapsed_s: float, error: Optional[str] = None, detail: Any = None
        ) -> None:
            stages.append(
                {
                    "stage": name,
                    "status": status,
                    "elapsed_seconds": round(elapsed_s, 3),
                    "error": error,
                    "detail": detail,
                }
            )

        start_time = time.time()
        total_steps = (
            int(preset["nvt_steps"]) + int(preset["npt_steps"]) + int(preset["production_steps"])
        )
        duration_ps = total_steps * float(sci["timestep_fs"]) * 1e-3

        provenance: Dict[str, Any] = {
            "molecule_id": molecule_id,
            "preset": preset_name,
            "is_production_scientific_data": bool(preset["is_production_scientific_data"]),
            "seed": int(seed),
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "host_os": platform.platform(),
            "software_versions": software_versions,
            "force_field": sci["force_field_name"],
            "force_field_file": sci["force_field"],
            "water_model": sci["water_model"],
            "partial_charge_method": sci["partial_charge_method"],
            "temperature_k": float(sci["temperature_k"]),
            "pressure_bar": float(sci["pressure_bar"]),
            "timestep_fs": float(sci["timestep_fs"]),
            "integrator": "LangevinMiddleIntegrator",
            "barostat": "MonteCarloBarostat",
            "nvt_steps": int(preset["nvt_steps"]),
            "npt_steps": int(preset["npt_steps"]),
            "production_steps": int(preset["production_steps"]),
            "total_steps": total_steps,
            "total_duration_ps": round(duration_ps, 3),
            "scientific_parameters": sci,
            "preset_parameters": preset,
            "openmm_platform_selected": platform_obj.getName(),
            "openmm_platforms_available": available_platforms,
            "status": "running",
        }

        current_stage = "molecular_preparation"
        t_stage = time.time()
        try:
            logger.info("Starting %s (%s) seed=%s", molecule_id, preset_name, seed)
            prepared = prepare_and_validate_molecule(
                molecule_id, config_path=config_path, report_dir=run_dir
            )
            provenance["molecule_name"] = prepared.name
            provenance["input_sdf_path"] = str(prepared.sdf_path)
            provenance["input_sdf_sha256"] = prepared.sdf_sha256
            provenance["formula"] = prepared.formula
            provenance["canonical_smiles"] = prepared.canonical_smiles
            provenance["total_partial_charge_e"] = round(prepared.total_partial_charge, 6)
            _record_stage("molecular_preparation", "PASS", time.time() - t_stage)

            current_stage = "solvation_and_system_construction"
            t_stage = time.time()
            system, topology, positions, water_count, sys_val = build_solvated_interchange(
                prepared_solute=prepared,
                box_padding_nm=float(preset["box_padding_nm"]),
                sci_params=sci,
            )
            provenance["solvated_water_molecules"] = water_count
            provenance["total_atoms"] = topology.getNumAtoms()
            provenance["system_validation"] = sys_val
            _record_stage(
                "solvation_and_system_construction",
                "PASS",
                time.time() - t_stage,
                detail=sys_val,
            )

            integrator = openmm.LangevinMiddleIntegrator(
                float(sci["temperature_k"]) * unit.kelvin,
                float(sci["langevin_friction_per_ps"]) / unit.picosecond,
                float(sci["timestep_fs"]) * unit.femtoseconds,
            )
            integrator.setRandomNumberSeed(int(seed))
            simulation = app.Simulation(topology, system, integrator, platform_obj)
            simulation.context.setPositions(positions)

            current_stage = "energy_minimization"
            t_stage = time.time()
            pre_min_e = simulation.context.getState(getEnergy=True).getPotentialEnergy()
            simulation.minimizeEnergy()
            post_min_e = simulation.context.getState(getEnergy=True).getPotentialEnergy()
            e_pre = float(pre_min_e.value_in_unit(unit.kilojoules_per_mole))
            e_post = float(post_min_e.value_in_unit(unit.kilojoules_per_mole))
            provenance["energy_pre_min_kj_mol"] = e_pre
            provenance["energy_post_min_kj_mol"] = e_post
            _record_stage(
                "energy_minimization",
                "PASS",
                time.time() - t_stage,
                detail={"pre_kj_mol": e_pre, "post_kj_mol": e_post},
            )

            current_stage = "nvt_equilibration"
            t_stage = time.time()
            simulation.context.setVelocitiesToTemperature(
                float(sci["temperature_k"]) * unit.kelvin, int(seed)
            )
            simulation.step(int(preset["nvt_steps"]))
            _record_stage("nvt_equilibration", "PASS", time.time() - t_stage)

            current_stage = "npt_equilibration"
            t_stage = time.time()
            barostat = openmm.MonteCarloBarostat(
                float(sci["pressure_bar"]) * unit.bar,
                float(sci["temperature_k"]) * unit.kelvin,
                int(sci["barostat_frequency_steps"]),
            )
            barostat.setRandomNumberSeed(int(seed))
            system.addForce(barostat)
            simulation.context.reinitialize(preserveState=True)
            simulation.step(int(preset["npt_steps"]))
            _record_stage("npt_equilibration", "PASS", time.time() - t_stage)

            equil_pdb_path = run_dir / "equilibrated.pdb"
            equil_state = simulation.context.getState(getPositions=True, enforcePeriodicBox=True)
            with equil_pdb_path.open("w", encoding="utf-8") as handle:
                app.PDBFile.writeFile(
                    simulation.topology, equil_state.getPositions(), handle
                )

            current_stage = "production_md"
            t_stage = time.time()
            dcd_path = run_dir / "production.dcd"
            state_csv_path = run_dir / "md_state.csv"
            simulation.reporters.append(
                app.DCDReporter(str(dcd_path), int(preset["dcd_report_interval"]))
            )
            simulation.reporters.append(
                app.StateDataReporter(
                    str(state_csv_path),
                    int(preset["state_report_interval"]),
                    step=True,
                    time=True,
                    potentialEnergy=True,
                    kineticEnergy=True,
                    temperature=True,
                    density=True,
                    volume=True,
                )
            )
            simulation.step(int(preset["production_steps"]))

            final_pdb_path = run_dir / "final.pdb"
            final_state = simulation.context.getState(getPositions=True, enforcePeriodicBox=True)
            with final_pdb_path.open("w", encoding="utf-8") as handle:
                app.PDBFile.writeFile(
                    simulation.topology, final_state.getPositions(), handle
                )
            _record_stage("production_md", "PASS", time.time() - t_stage)

            _close_simulation_reporters(simulation)

            current_stage = "trajectory_readability"
            t_stage = time.time()
            expected_frames = int(preset["production_steps"]) // int(preset["dcd_report_interval"])
            traj_check = _verify_trajectory_readability(
                dcd_path=dcd_path,
                topology_path=equil_pdb_path,
                expected_frames=expected_frames,
                expected_atoms=topology.getNumAtoms(),
            )
            provenance["trajectory_check"] = traj_check
            _record_stage("trajectory_readability", "PASS", time.time() - t_stage, detail=traj_check)

            box_vecs = final_state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(
                unit.nanometer
            )
            provenance["final_box_nm"] = [
                float(box_vecs[0][0]),
                float(box_vecs[1][1]),
                float(box_vecs[2][2]),
            ]
            provenance["elapsed_seconds"] = round(time.time() - start_time, 2)
            provenance["completed_utc"] = datetime.now(timezone.utc).isoformat()
            provenance["outputs"] = {
                "equilibrated_pdb": str(equil_pdb_path),
                "final_pdb": str(final_pdb_path),
                "trajectory_dcd": str(dcd_path),
                "state_csv": str(state_csv_path),
                "simulation_log": str(log_path),
                "effective_config": str(effective_cfg_path),
                "execution_status": str(status_path),
            }
            provenance["status"] = "completed"
            logger.info("Simulation completed successfully in %.2fs", provenance["elapsed_seconds"])
        except Exception as exc:
            err_text = f"{type(exc).__name__}: {exc}"
            _record_stage(current_stage, "FAIL", time.time() - t_stage, error=err_text)
            provenance["elapsed_seconds"] = round(time.time() - start_time, 2)
            provenance["completed_utc"] = datetime.now(timezone.utc).isoformat()
            provenance["status"] = "failed"
            provenance["failed_stage"] = current_stage
            provenance["error"] = err_text
            logger.error("Stage %s failed: %s", current_stage, err_text)
            with provenance_path.open("w", encoding="utf-8") as handle:
                json.dump(provenance, handle, indent=2)
            with status_path.open("w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "molecule_id": molecule_id,
                        "preset": preset_name,
                        "seed": int(seed),
                        "overall_status": "FAIL",
                        "stages": stages,
                        "software_versions": software_versions,
                    },
                    handle,
                    indent=2,
                )
            for handler in list(logger.handlers):
                handler.close()
                logger.removeHandler(handler)
            raise

        with provenance_path.open("w", encoding="utf-8") as handle:
            json.dump(provenance, handle, indent=2)
        with status_path.open("w", encoding="utf-8") as handle:
            json.dump(
                {
                    "molecule_id": molecule_id,
                    "preset": preset_name,
                    "seed": int(seed),
                    "overall_status": "PASS",
                    "stages": stages,
                    "outputs": provenance["outputs"],
                    "software_versions": software_versions,
                },
                handle,
                indent=2,
            )
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)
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
