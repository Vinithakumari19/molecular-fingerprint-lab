"""Molecular validation and parameterization for the hydration MD pipeline.

Loads solute SDF structures, verifies chemical identity, explicit hydrogens,
and 3D coordinates, assigns AM1-BCC partial charges, and checks full
parameterization under OpenFF Sage 2.1.0 without silent fallbacks.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "simulation_config.json"


@dataclass
class PreparedSolute:
    """Validated and parameterized solute molecule ready for solvation."""

    molecule_id: str
    name: str
    sdf_path: Path
    formula: str
    canonical_smiles: str
    atom_count: int
    hydrogen_count: int
    total_partial_charge: float
    partial_charge_method: str
    force_field: str
    off_molecule: Any


def load_simulation_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load and return simulation_config.json."""
    with config_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _require_chemistry_toolkits():
    """Import RDKit, OpenFF Toolkit, and OpenFF Interchange with clear errors."""
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "RDKit is required for SDF structure verification but failed to import. "
            "Run this workflow inside the configured Colab/Linux conda environment."
        ) from exc

    try:
        from openff.toolkit import ForceField, Molecule, Topology
        from openff.interchange import Interchange
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "OpenFF Toolkit and OpenFF Interchange are required for parameterization. "
            "Install openff-toolkit>=0.15,<0.17 and openff-interchange via conda-forge."
        ) from exc

    return Chem, rdMolDescriptors, ForceField, Molecule, Topology, Interchange


def validate_sdf_with_rdkit(
    sdf_path: Path,
    expected_formula: str,
    expected_smiles: str,
    expected_atom_count: int,
    expected_hydrogen_count: int,
) -> Dict[str, Any]:
    """Validate SDF topology, formula, explicit hydrogens, and 3D coordinates."""
    if not sdf_path.exists():
        raise FileNotFoundError(f"SDF structure file not found: {sdf_path}")

    Chem, rdMolDescriptors, *_ = _require_chemistry_toolkits()

    supplier = Chem.SDMolSupplier(str(sdf_path), removeHs=False, sanitize=True)
    molecules = [mol for mol in supplier if mol is not None]
    if len(molecules) != 1:
        raise ValueError(
            f"Expected exactly 1 valid molecule in {sdf_path}, found {len(molecules)}."
        )

    mol = molecules[0]
    atom_count = mol.GetNumAtoms()
    hydrogen_count = sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == 1)
    formula = rdMolDescriptors.CalcMolFormula(mol)

    canonical_loaded = Chem.MolToSmiles(Chem.RemoveHs(mol), canonical=True)
    expected_ref = Chem.MolFromSmiles(expected_smiles)
    if expected_ref is None:
        raise ValueError(f"Invalid expected SMILES in config: {expected_smiles}")
    canonical_expected = Chem.MolToSmiles(expected_ref, canonical=True)

    if formula != expected_formula:
        raise ValueError(
            f"Formula mismatch in {sdf_path.name}: got {formula}, expected {expected_formula}."
        )
    if canonical_loaded != canonical_expected:
        raise ValueError(
            f"Identity mismatch in {sdf_path.name}: SMILES {canonical_loaded} != {canonical_expected}."
        )
    if atom_count != expected_atom_count:
        raise ValueError(
            f"Atom count mismatch in {sdf_path.name}: got {atom_count}, expected {expected_atom_count}."
        )
    if hydrogen_count != expected_hydrogen_count:
        raise ValueError(
            f"Hydrogen count mismatch in {sdf_path.name}: got {hydrogen_count}, expected {expected_hydrogen_count}."
        )

    if mol.GetNumConformers() < 1:
        raise ValueError(f"No 3D conformer present in {sdf_path.name}.")

    conformer = mol.GetConformer(0)
    if not conformer.Is3D():
        raise ValueError(f"Conformer in {sdf_path.name} is not marked as 3D.")

    coords: List[List[float]] = []
    for idx in range(atom_count):
        pos = conformer.GetAtomPosition(idx)
        if not (math.isfinite(pos.x) and math.isfinite(pos.y) and math.isfinite(pos.z)):
            raise ValueError(f"Non-finite coordinate at atom {idx} in {sdf_path.name}.")
        coords.append([pos.x, pos.y, pos.z])

    z_span = max(c[2] for c in coords) - min(c[2] for c in coords)
    if z_span < 1e-4:
        raise ValueError(
            f"Coordinates in {sdf_path.name} appear planar/2D (z-span={z_span:.6f})."
        )

    return {
        "formula": formula,
        "canonical_smiles": canonical_loaded,
        "atom_count": atom_count,
        "hydrogen_count": hydrogen_count,
    }


def prepare_and_validate_molecule(
    molecule_id: str,
    config_path: Path = DEFAULT_CONFIG_PATH,
) -> PreparedSolute:
    """Load an SDF molecule, assign AM1-BCC charges, and verify OpenFF Sage parameters."""
    config = load_simulation_config(config_path)
    mol_registry = config.get("molecules", {})
    if molecule_id not in mol_registry:
        raise KeyError(
            f"Unknown molecule '{molecule_id}'. Available: {list(mol_registry.keys())}"
        )

    mol_spec = mol_registry[molecule_id]
    sci = config["scientific_parameters"]
    sdf_path = PROJECT_ROOT / mol_spec["sdf_path"]

    rdkit_summary = validate_sdf_with_rdkit(
        sdf_path=sdf_path,
        expected_formula=mol_spec["expected_formula"],
        expected_smiles=mol_spec["expected_smiles"],
        expected_atom_count=int(mol_spec["expected_atom_count"]),
        expected_hydrogen_count=int(mol_spec["expected_hydrogen_count"]),
    )

    _, _, ForceField, Molecule, Topology, Interchange = _require_chemistry_toolkits()

    off_molecule = Molecule.from_file(str(sdf_path), file_format="SDF")
    off_molecule.name = molecule_id

    if off_molecule.n_conformers < 1:
        raise ValueError(f"OpenFF failed to load 3D conformer from {sdf_path}.")

    charge_method = sci["partial_charge_method"]
    try:
        off_molecule.assign_partial_charges(partial_charge_method=charge_method)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to assign '{charge_method}' partial charges to '{molecule_id}'. "
            "Verify AmberTools (sqm/antechamber) is installed. Refusing silent fallback."
        ) from exc

    if off_molecule.partial_charges is None:
        raise RuntimeError(f"Partial charges are None for '{molecule_id}'.")

    charge_values = [float(val) for val in off_molecule.partial_charges.magnitude]
    if len(charge_values) != off_molecule.n_atoms or not all(
        math.isfinite(q) for q in charge_values
    ):
        raise ValueError(f"Invalid partial charge vector computed for '{molecule_id}'.")

    total_charge = sum(charge_values)
    expected_net_charge = float(off_molecule.total_charge.magnitude)
    if abs(total_charge - expected_net_charge) > 1e-3:
        raise ValueError(
            f"Net partial charge mismatch for '{molecule_id}': "
            f"{total_charge:.6f} != {expected_net_charge:.6f}"
        )

    ff_name = sci["force_field"]
    try:
        force_field = ForceField(ff_name)
        vacuum_top = Topology.from_molecules([off_molecule])
        _ = Interchange.from_smirnoff(
            force_field=force_field,
            topology=vacuum_top,
            charge_from_molecules=[off_molecule],
        )
    except Exception as exc:
        raise RuntimeError(
            f"Force-field parameterization failed for '{molecule_id}' with '{ff_name}'. "
            "Refusing silent force-field substitution."
        ) from exc

    return PreparedSolute(
        molecule_id=molecule_id,
        name=mol_spec["name"],
        sdf_path=sdf_path,
        formula=rdkit_summary["formula"],
        canonical_smiles=rdkit_summary["canonical_smiles"],
        atom_count=rdkit_summary["atom_count"],
        hydrogen_count=rdkit_summary["hydrogen_count"],
        total_partial_charge=total_charge,
        partial_charge_method=charge_method,
        force_field=ff_name,
        off_molecule=off_molecule,
    )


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
    args = parser.parse_args()

    prepared = prepare_and_validate_molecule(args.molecule, config_path=args.config)
    print(
        json.dumps(
            {
                "molecule_id": prepared.molecule_id,
                "name": prepared.name,
                "formula": prepared.formula,
                "canonical_smiles": prepared.canonical_smiles,
                "atom_count": prepared.atom_count,
                "hydrogen_count": prepared.hydrogen_count,
                "partial_charge_method": prepared.partial_charge_method,
                "total_partial_charge": round(prepared.total_partial_charge, 6),
                "force_field": prepared.force_field,
                "status": "validated_and_parameterized",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
