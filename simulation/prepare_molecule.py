"""Molecular validation and parameterization for the hydration MD pipeline.

Loads solute SDF structures, verifies chemical identity, connectivity,
explicit hydrogens, and 3D coordinates/contacts, assigns AM1-BCC partial
charges (without silent fallback), and checks full parameterization under
OpenFF Sage 2.1.0 with structured PASS/FAIL/SKIPPED/NOT RUN reporting.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config_validation import DEFAULT_CONFIG_PATH, load_and_validate_config

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SIMULATION_DIR = Path(__file__).resolve().parent
DEFAULT_REPORT_DIR = SIMULATION_DIR / "outputs" / "preparation"


@dataclass
class PreparedSolute:
    """Validated and parameterized solute molecule ready for solvation."""

    molecule_id: str
    name: str
    sdf_path: Path
    sdf_sha256: str
    formula: str
    canonical_smiles: str
    atom_count: int
    hydrogen_count: int
    total_partial_charge: float
    partial_charge_method: str
    force_field: str
    off_molecule: Any
    validation_report: Dict[str, Any]


def load_simulation_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load and validate simulation_config.json."""
    return load_and_validate_config(config_path)


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest for provenance tracking."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _detect_ambertools_status() -> Dict[str, Any]:
    """Check whether AmberTools binaries (sqm/antechamber) and OpenFF wrapper are present."""
    sqm_path = shutil.which("sqm")
    antechamber_path = shutil.which("antechamber")
    ambertools_version = None
    if antechamber_path:
        try:
            proc = subprocess.run(
                [antechamber_path, "-h"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            first_line = (proc.stdout or proc.stderr or "").splitlines()[:1]
            ambertools_version = first_line[0].strip() if first_line else "detected"
        except Exception:
            ambertools_version = "detected"
    return {
        "sqm_path": sqm_path,
        "antechamber_path": antechamber_path,
        "available": bool(sqm_path and antechamber_path),
        "version_hint": ambertools_version,
    }


def _require_rdkit():
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors
        import rdkit
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "RDKit is required for SDF structure verification but failed to import."
        ) from exc
    return Chem, rdMolDescriptors, rdkit.__version__


def _try_import_openff():
    try:
        import openff.toolkit
        import openff.interchange
        from openff.toolkit import ForceField, Molecule, Topology
        from openff.toolkit.utils import GLOBAL_TOOLKIT_REGISTRY
        from openff.interchange import Interchange

        return (
            True,
            {
                "ForceField": ForceField,
                "Molecule": Molecule,
                "Topology": Topology,
                "Interchange": Interchange,
                "GLOBAL_TOOLKIT_REGISTRY": GLOBAL_TOOLKIT_REGISTRY,
                "openff_toolkit_version": openff.toolkit.__version__,
                "openff_interchange_version": openff.interchange.__version__,
            },
            None,
        )
    except Exception as exc:  # pragma: no cover - environment dependent
        return False, {}, f"{type(exc).__name__}: {exc}"


def _make_check(status: str, detail: str, **extra: Any) -> Dict[str, Any]:
    if status not in {"PASS", "FAIL", "SKIPPED", "NOT RUN"}:
        raise ValueError(f"Invalid check status: {status}")
    entry: Dict[str, Any] = {"status": status, "detail": detail}
    entry.update(extra)
    return entry


def validate_sdf_with_rdkit(
    sdf_path: Path,
    expected_formula: str,
    expected_smiles: str,
    expected_atom_count: int,
    expected_hydrogen_count: int,
    expected_bond_count: Optional[int] = None,
    alcohol_class: Optional[str] = None,
    derived_sdf_out: Optional[Path] = None,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Validate SDF structure, identity, connectivity, explicit Hs, and 3D geometry.

    Returns a tuple of (summary_dict, checks_dict) where each check in checks_dict
    explicitly carries status in {PASS, FAIL, SKIPPED, NOT RUN}.
    """
    checks: Dict[str, Dict[str, Any]] = {
        "structure_loading": _make_check("NOT RUN", "Not evaluated yet."),
        "molecular_identity": _make_check("NOT RUN", "Not evaluated yet."),
        "connectivity_and_alcohol_class": _make_check("NOT RUN", "Not evaluated yet."),
        "explicit_hydrogens": _make_check("NOT RUN", "Not evaluated yet."),
        "geometry_and_contacts": _make_check("NOT RUN", "Not evaluated yet."),
    }

    if not sdf_path.exists():
        checks["structure_loading"] = _make_check("FAIL", f"SDF file not found: {sdf_path}")
        raise FileNotFoundError(f"SDF structure file not found: {sdf_path}")

    Chem, rdMolDescriptors, rdkit_version = _require_rdkit()

    supplier = Chem.SDMolSupplier(str(sdf_path), removeHs=False, sanitize=True)
    raw_entries = list(supplier)
    valid_mols = [m for m in raw_entries if m is not None]
    if len(raw_entries) == 0 or len(valid_mols) != 1:
        checks["structure_loading"] = _make_check(
            "FAIL",
            f"Expected exactly 1 valid sanitized molecule in {sdf_path.name}, found {len(valid_mols)} valid out of {len(raw_entries)} records.",
        )
        raise ValueError(checks["structure_loading"]["detail"])

    mol = valid_mols[0]
    atom_count = mol.GetNumAtoms()
    bond_count = mol.GetNumBonds()
    hydrogen_count = sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == 1)
    implicit_h_count = sum(atom.GetNumImplicitHs() for atom in mol.GetAtoms())
    formula = rdMolDescriptors.CalcMolFormula(mol)
    n_fragments = len(Chem.GetMolFrags(mol))

    checks["structure_loading"] = _make_check(
        "PASS",
        f"Loaded 1 sanitized molecule from {sdf_path.name} using RDKit {rdkit_version}.",
        atom_count=atom_count,
        bond_count=bond_count,
        rdkit_version=rdkit_version,
    )

    # Identity: formula, canonical isomeric SMILES, atom count
    canonical_loaded = Chem.MolToSmiles(
        Chem.RemoveHs(mol), canonical=True, isomericSmiles=True
    )
    expected_ref = Chem.MolFromSmiles(expected_smiles)
    if expected_ref is None:
        checks["molecular_identity"] = _make_check(
            "FAIL", f"Invalid expected SMILES in config: {expected_smiles}"
        )
        raise ValueError(checks["molecular_identity"]["detail"])
    canonical_expected = Chem.MolToSmiles(
        expected_ref, canonical=True, isomericSmiles=True
    )

    identity_errors: List[str] = []
    if formula != expected_formula:
        identity_errors.append(f"formula {formula} != {expected_formula}")
    if canonical_loaded != canonical_expected:
        identity_errors.append(f"SMILES {canonical_loaded} != {canonical_expected}")
    if atom_count != expected_atom_count:
        identity_errors.append(f"atom_count {atom_count} != {expected_atom_count}")
    if identity_errors:
        checks["molecular_identity"] = _make_check(
            "FAIL",
            f"Identity verification failed for {sdf_path.name}: {'; '.join(identity_errors)}",
        )
        raise ValueError(checks["molecular_identity"]["detail"])

    checks["molecular_identity"] = _make_check(
        "PASS",
        f"Verified formula={formula}, canonical isomeric SMILES={canonical_loaded}, atom_count={atom_count}.",
        formula=formula,
        canonical_smiles=canonical_loaded,
    )

    # Explicit hydrogen validation (run before connectivity H-neighbor check)
    if hydrogen_count != expected_hydrogen_count or implicit_h_count != 0:
        detail = (
            f"Hydrogen validation failed in {sdf_path.name}: explicit H={hydrogen_count} "
            f"(expected {expected_hydrogen_count}), implicit H={implicit_h_count}."
        )
        if derived_sdf_out is not None:
            derived_sdf_out.parent.mkdir(parents=True, exist_ok=True)
            mol_with_hs = Chem.AddHs(mol, addCoords=True)
            writer = Chem.SDWriter(str(derived_sdf_out))
            writer.write(mol_with_hs)
            writer.close()
            detail += f" Saved separate hydrogen-added structure to {derived_sdf_out} without modifying original SDF."
        checks["explicit_hydrogens"] = _make_check("FAIL", detail)
        raise ValueError(detail)

    checks["explicit_hydrogens"] = _make_check(
        "PASS",
        f"All {hydrogen_count} expected explicit hydrogens present; implicit_h_count=0.",
        explicit_hydrogen_count=hydrogen_count,
        implicit_hydrogen_count=implicit_h_count,
    )

    # Connectivity & alcohol position check
    conn_errors: List[str] = []
    if n_fragments != 1:
        conn_errors.append(f"expected 1 connected component, got {n_fragments}")
    if expected_bond_count is not None and bond_count != expected_bond_count:
        conn_errors.append(f"bond_count {bond_count} != {expected_bond_count}")

    oh_carbon_degree = None
    oxygen_atoms = [a for a in mol.GetAtoms() if a.GetAtomicNum() == 8]
    if len(oxygen_atoms) != 1:
        conn_errors.append(f"expected 1 oxygen atom, got {len(oxygen_atoms)}")
    else:
        ox = oxygen_atoms[0]
        heavy_neighbors = [nb for nb in ox.GetNeighbors() if nb.GetAtomicNum() == 6]
        h_neighbors = [nb for nb in ox.GetNeighbors() if nb.GetAtomicNum() == 1]
        if len(heavy_neighbors) != 1 or len(h_neighbors) != 1:
            conn_errors.append(
                f"hydroxyl oxygen has {len(heavy_neighbors)} C neighbors and {len(h_neighbors)} H neighbors"
            )
        else:
            alpha_c = heavy_neighbors[0]
            c_neighbors_of_alpha = [
                nb for nb in alpha_c.GetNeighbors() if nb.GetAtomicNum() == 6
            ]
            oh_carbon_degree = len(c_neighbors_of_alpha)
            if alcohol_class == "primary" and oh_carbon_degree != 1:
                conn_errors.append(
                    f"expected primary alcohol (-OH on CH2, 1 C neighbor), got {oh_carbon_degree} C neighbors"
                )
            elif alcohol_class == "secondary" and oh_carbon_degree != 2:
                conn_errors.append(
                    f"expected secondary alcohol (-OH on CH, 2 C neighbors), got {oh_carbon_degree} C neighbors"
                )

    if conn_errors:
        checks["connectivity_and_alcohol_class"] = _make_check(
            "FAIL",
            f"Connectivity validation failed for {sdf_path.name}: {'; '.join(conn_errors)}",
        )
        raise ValueError(checks["connectivity_and_alcohol_class"]["detail"])

    checks["connectivity_and_alcohol_class"] = _make_check(
        "PASS",
        f"Single connected molecule with {bond_count} bonds; OH attached to C with carbon-degree={oh_carbon_degree} ({alcohol_class or 'verified'}).",
        bond_count=bond_count,
        oh_carbon_degree=oh_carbon_degree,
    )

    # 3D geometry & close-contact validation
    if mol.GetNumConformers() < 1:
        checks["geometry_and_contacts"] = _make_check(
            "FAIL", f"No 3D conformer present in {sdf_path.name}."
        )
        raise ValueError(checks["geometry_and_contacts"]["detail"])

    conformer = mol.GetConformer(0)
    if not conformer.Is3D():
        checks["geometry_and_contacts"] = _make_check(
            "FAIL", f"Conformer in {sdf_path.name} is not marked as 3D."
        )
        raise ValueError(checks["geometry_and_contacts"]["detail"])

    coords: List[List[float]] = []
    for idx in range(atom_count):
        pos = conformer.GetAtomPosition(idx)
        if not (math.isfinite(pos.x) and math.isfinite(pos.y) and math.isfinite(pos.z)):
            checks["geometry_and_contacts"] = _make_check(
                "FAIL", f"Non-finite coordinate at atom {idx} in {sdf_path.name}."
            )
            raise ValueError(checks["geometry_and_contacts"]["detail"])
        coords.append([pos.x, pos.y, pos.z])

    z_span = max(c[2] for c in coords) - min(c[2] for c in coords)
    if z_span < 1e-4:
        checks["geometry_and_contacts"] = _make_check(
            "FAIL",
            f"Coordinates in {sdf_path.name} appear planar/2D (z-span={z_span:.6f} A).",
        )
        raise ValueError(checks["geometry_and_contacts"]["detail"])

    bonded_pairs = {
        (min(b.GetBeginAtomIdx(), b.GetEndAtomIdx()), max(b.GetBeginAtomIdx(), b.GetEndAtomIdx()))
        for b in mol.GetBonds()
    }
    min_bonded_a = float("inf")
    max_bonded_a = 0.0
    min_nonbonded_a = float("inf")
    geom_errors: List[str] = []

    for i in range(atom_count):
        for j in range(i + 1, atom_count):
            dx = coords[i][0] - coords[j][0]
            dy = coords[i][1] - coords[j][1]
            dz = coords[i][2] - coords[j][2]
            dist_a = math.sqrt(dx * dx + dy * dy + dz * dz)
            if (i, j) in bonded_pairs:
                min_bonded_a = min(min_bonded_a, dist_a)
                max_bonded_a = max(max_bonded_a, dist_a)
                if dist_a < 0.7 or dist_a > 2.2:
                    geom_errors.append(
                        f"unreasonable bonded distance ({i}-{j}): {dist_a:.3f} A"
                    )
            else:
                min_nonbonded_a = min(min_nonbonded_a, dist_a)
                if dist_a < 0.8:
                    geom_errors.append(
                        f"close non-bonded clash ({i}...{j}): {dist_a:.3f} A < 0.800 A"
                    )

    if geom_errors:
        checks["geometry_and_contacts"] = _make_check(
            "FAIL",
            f"3D geometry check failed for {sdf_path.name}: {'; '.join(geom_errors)}",
        )
        raise ValueError(checks["geometry_and_contacts"]["detail"])

    checks["geometry_and_contacts"] = _make_check(
        "PASS",
        (
            f"Valid 3D coordinates (z-span={z_span:.3f} A); bonded range "
            f"[{min_bonded_a:.3f}, {max_bonded_a:.3f}] A; min non-bonded={min_nonbonded_a:.3f} A."
        ),
        z_span_angstrom=round(z_span, 4),
        min_bonded_angstrom=round(min_bonded_a, 4),
        max_bonded_angstrom=round(max_bonded_a, 4),
        min_nonbonded_angstrom=round(min_nonbonded_a, 4),
    )

    summary = {
        "formula": formula,
        "canonical_smiles": canonical_loaded,
        "atom_count": atom_count,
        "hydrogen_count": hydrogen_count,
        "bond_count": bond_count,
    }
    return summary, checks


def run_preparation_report(
    molecule_id: str,
    config_path: Path = DEFAULT_CONFIG_PATH,
    report_dir: Optional[Path] = DEFAULT_REPORT_DIR,
    strict: bool = True,
) -> Tuple[Optional[PreparedSolute], Dict[str, Any]]:
    """Run all molecular preparation checks and return (PreparedSolute | None, report_dict).

    If strict=True (default for downstream MD), raises on any failed stage while still
    writing the structured report if report_dir is set.
    """
    config = load_simulation_config(config_path)
    mol_registry = config.get("molecules", {})
    if molecule_id not in mol_registry:
        raise KeyError(
            f"Unknown molecule '{molecule_id}'. Available: {list(mol_registry.keys())}"
        )

    mol_spec = mol_registry[molecule_id]
    sci = config["scientific_parameters"]
    sdf_path = PROJECT_ROOT / mol_spec["sdf_path"]
    sdf_sha256 = compute_file_sha256(sdf_path) if sdf_path.exists() else "missing"
    amber_status = _detect_ambertools_status()

    report: Dict[str, Any] = {
        "molecule_id": molecule_id,
        "molecule_name": mol_spec["name"],
        "sdf_path": str(sdf_path),
        "sdf_sha256": sdf_sha256,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "host_os": platform.platform(),
        "python_version": platform.python_version(),
        "ambertools_status": amber_status,
        "requested_charge_method": sci["partial_charge_method"],
        "requested_force_field": sci["force_field"],
        "checks": {
            "structure_loading": _make_check("NOT RUN", "Not evaluated."),
            "molecular_identity": _make_check("NOT RUN", "Not evaluated."),
            "connectivity_and_alcohol_class": _make_check("NOT RUN", "Not evaluated."),
            "explicit_hydrogens": _make_check("NOT RUN", "Not evaluated."),
            "geometry_and_contacts": _make_check("NOT RUN", "Not evaluated."),
            "openff_sage_parameter_coverage": _make_check("NOT RUN", "Not evaluated."),
            "am1bcc_charge_assignment": _make_check("NOT RUN", "Not evaluated."),
            "openmm_interchange_conversion": _make_check("NOT RUN", "Not evaluated."),
        },
        "ready_for_simulation": False,
        "partial_charges": None,
    }

    def _save_report() -> None:
        if report_dir is not None:
            report_dir.mkdir(parents=True, exist_ok=True)
            out_path = report_dir / f"{molecule_id}_preparation_report.json"
            with out_path.open("w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=2)

    try:
        rdkit_summary, rdkit_checks = validate_sdf_with_rdkit(
            sdf_path=sdf_path,
            expected_formula=mol_spec["expected_formula"],
            expected_smiles=mol_spec["expected_smiles"],
            expected_atom_count=int(mol_spec["expected_atom_count"]),
            expected_hydrogen_count=int(mol_spec["expected_hydrogen_count"]),
            expected_bond_count=mol_spec.get("expected_bond_count"),
            alcohol_class=mol_spec.get("alcohol_class"),
        )
        report["checks"].update(rdkit_checks)
    except Exception as exc:
        _save_report()
        if strict:
            raise
        return None, report

    off_ok, off_ns, off_err = _try_import_openff()
    if not off_ok:
        report["checks"]["openff_sage_parameter_coverage"] = _make_check(
            "FAIL", f"OpenFF import failed: {off_err}"
        )
        _save_report()
        if strict:
            raise RuntimeError(off_err)
        return None, report

    ForceField = off_ns["ForceField"]
    Molecule = off_ns["Molecule"]
    Topology = off_ns["Topology"]
    Interchange = off_ns["Interchange"]
    report["software_versions"] = {
        "python": platform.python_version(),
        "openff.toolkit": off_ns["openff_toolkit_version"],
        "openff.interchange": off_ns["openff_interchange_version"],
    }

    off_molecule = Molecule.from_file(str(sdf_path), file_format="SDF")
    off_molecule.name = molecule_id
    if off_molecule.n_conformers < 1 or off_molecule.n_atoms != rdkit_summary["atom_count"]:
        msg = (
            f"OpenFF atom/conformer mismatch for {molecule_id}: "
            f"n_atoms={off_molecule.n_atoms}, n_conformers={off_molecule.n_conformers}."
        )
        report["checks"]["openff_sage_parameter_coverage"] = _make_check("FAIL", msg)
        _save_report()
        if strict:
            raise ValueError(msg)
        return None, report

    # Validate OpenFF Sage 2.1.0 parameter coverage on topology
    ff_name = sci["force_field"]
    try:
        force_field = ForceField(ff_name)
        vacuum_top = Topology.from_molecules([off_molecule])
        labels = force_field.label_molecules(vacuum_top)[0]
        labeled_summary = {handler: len(matches) for handler, matches in labels.items()}
        missing_handlers = [
            h for h in ("Bonds", "Angles", "ProperTorsions", "vdW") if labeled_summary.get(h, 0) == 0
        ]
        if missing_handlers:
            raise RuntimeError(f"Missing OpenFF parameter coverage for handlers: {missing_handlers}")
        report["checks"]["openff_sage_parameter_coverage"] = _make_check(
            "PASS",
            f"Loaded {ff_name} and verified full valence/vdW parameter coverage for all {off_molecule.n_atoms} atoms.",
            handler_match_counts=labeled_summary,
        )
    except Exception as exc:
        report["checks"]["openff_sage_parameter_coverage"] = _make_check(
            "FAIL", f"Force-field parameter coverage check failed: {type(exc).__name__}: {exc}"
        )
        _save_report()
        if strict:
            raise
        return None, report

    # AM1-BCC charge assignment (no silent fallback)
    charge_method = sci["partial_charge_method"]
    try:
        off_molecule.assign_partial_charges(partial_charge_method=charge_method)
        if off_molecule.partial_charges is None:
            raise RuntimeError(f"Partial charges are None after calling '{charge_method}'.")
        charge_values = [float(val) for val in off_molecule.partial_charges.magnitude]
        if len(charge_values) != off_molecule.n_atoms or not all(
            math.isfinite(q) for q in charge_values
        ):
            raise ValueError(f"Invalid partial charge vector length or non-finite values.")
        total_charge = sum(charge_values)
        expected_net_charge = float(off_molecule.total_charge.magnitude)
        if abs(total_charge - expected_net_charge) > 1e-4:
            raise ValueError(
                f"Net partial charge mismatch: {total_charge:.6f} != {expected_net_charge:.6f}"
            )
        atom_charges = [
            {
                "atom_index": idx,
                "element": atom.symbol,
                "partial_charge_e": round(charge_values[idx], 6),
            }
            for idx, atom in enumerate(off_molecule.atoms)
        ]
        report["partial_charges"] = {
            "method": charge_method,
            "total_charge_e": round(total_charge, 6),
            "expected_formal_charge_e": expected_net_charge,
            "atom_charges": atom_charges,
        }
        report["checks"]["am1bcc_charge_assignment"] = _make_check(
            "PASS",
            f"Assigned {charge_method} charges (net={total_charge:.6f} e) preserving {off_molecule.n_atoms}-atom order.",
            total_charge_e=round(total_charge, 6),
        )
    except Exception as exc:
        registered = [type(t).__name__ for t in off_ns["GLOBAL_TOOLKIT_REGISTRY"].registered_toolkits]
        err_msg = (
            f"Failed to assign '{charge_method}' partial charges to '{molecule_id}': "
            f"{type(exc).__name__}: {exc}. Registered OpenFF toolkits: {registered}. "
            f"AmberTools detected: {amber_status['available']}. Refusing silent fallback."
        )
        report["checks"]["am1bcc_charge_assignment"] = _make_check("FAIL", err_msg)
        report["checks"]["openmm_interchange_conversion"] = _make_check(
            "NOT RUN",
            "Blocked because AM1-BCC charge assignment did not succeed.",
        )
        _save_report()
        if strict:
            raise RuntimeError(err_msg) from exc
        return None, report

    # Full Interchange -> OpenMM conversion check with AM1-BCC charges
    try:
        interchange = Interchange.from_smirnoff(
            force_field=force_field,
            topology=vacuum_top,
            charge_from_molecules=[off_molecule],
        )
        omm_sys = interchange.to_openmm()
        omm_top = vacuum_top.to_openmm()
        if omm_sys.getNumParticles() != off_molecule.n_atoms or omm_top.getNumAtoms() != off_molecule.n_atoms:
            raise RuntimeError(
                f"Atom ordering/count mismatch in OpenMM conversion: {omm_sys.getNumParticles()} != {off_molecule.n_atoms}"
            )
        report["checks"]["openmm_interchange_conversion"] = _make_check(
            "PASS",
            f"Interchange.from_smirnoff -> OpenMM System succeeded ({omm_sys.getNumParticles()} particles, {omm_sys.getNumForces()} forces).",
            num_particles=omm_sys.getNumParticles(),
            num_forces=omm_sys.getNumForces(),
        )
    except Exception as exc:
        report["checks"]["openmm_interchange_conversion"] = _make_check(
            "FAIL", f"OpenMM Interchange conversion failed: {type(exc).__name__}: {exc}"
        )
        _save_report()
        if strict:
            raise
        return None, report

    report["ready_for_simulation"] = True
    _save_report()

    prepared = PreparedSolute(
        molecule_id=molecule_id,
        name=mol_spec["name"],
        sdf_path=sdf_path,
        sdf_sha256=sdf_sha256,
        formula=rdkit_summary["formula"],
        canonical_smiles=rdkit_summary["canonical_smiles"],
        atom_count=rdkit_summary["atom_count"],
        hydrogen_count=rdkit_summary["hydrogen_count"],
        total_partial_charge=total_charge,
        partial_charge_method=charge_method,
        force_field=ff_name,
        off_molecule=off_molecule,
        validation_report=report,
    )
    return prepared, report


def prepare_and_validate_molecule(
    molecule_id: str,
    config_path: Path = DEFAULT_CONFIG_PATH,
    report_dir: Optional[Path] = DEFAULT_REPORT_DIR,
) -> PreparedSolute:
    """Load an SDF molecule, assign AM1-BCC charges, and verify OpenFF Sage parameters."""
    prepared, _ = run_preparation_report(
        molecule_id=molecule_id,
        config_path=config_path,
        report_dir=report_dir,
        strict=True,
    )
    if prepared is None:  # pragma: no cover
        raise RuntimeError(f"Preparation failed for '{molecule_id}'.")
    return prepared


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate SDF structure, AM1-BCC charges, and OpenFF Sage parameterization."
    )
    parser.add_argument(
        "--molecule",
        required=True,
        choices=["1-propanol", "2-propanol"],
        help="Molecule ID from simulation_config.json",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to simulation_config.json",
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=DEFAULT_REPORT_DIR,
        help="Directory to write structured validation report JSON.",
    )
    parser.add_argument(
        "--non-strict",
        action="store_true",
        help="Print structured report with FAIL/NOT RUN statuses and exit 0 instead of raising on missing AM1-BCC backend.",
    )
    args = parser.parse_args()

    prepared, report = run_preparation_report(
        molecule_id=args.molecule,
        config_path=args.config,
        report_dir=args.report_dir,
        strict=not args.non_strict,
    )
    print(json.dumps(report, indent=2))
    if prepared is None and not args.non_strict:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
