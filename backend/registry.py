"""Scalable molecule registry backed by a structured JSON catalogue."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, KeysView, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "molecules.json"

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CATEGORY_PATTERN = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
FORMULA_PATTERN = re.compile(r"^(?:[A-Z][a-z]?\d*)+$")


class CategoryInfo(BaseModel):
    """Descriptive metadata for a molecular category."""

    name: str
    description: str = ""


class CategorySummary(BaseModel):
    """API representation of a category with its member molecules."""

    id: str
    name: str
    description: str
    molecule_count: int
    molecule_ids: List[str]


class MoleculeRecord(BaseModel):
    """Validated metadata record for a single molecule in the registry."""

    id: str = Field(..., description="Unique URL-safe molecule identifier.")
    name: str = Field(..., description="Common molecule name.")
    category: str = Field(..., description="Primary molecular category identifier.")
    formula: str = Field(..., description="Molecular formula (e.g. C3H8O).")
    molecular_weight: float = Field(..., gt=0, allow_inf_nan=False, description="Molecular weight in g/mol.")
    smiles: str = Field(..., description="Canonical SMILES representation.")
    description: str = Field(..., description="Short scientific description.")
    pubchem_cid: Optional[int] = Field(default=None, gt=0)
    isomer_group: Optional[str] = Field(default=None)
    structure_file: Optional[str] = Field(default=None)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not SLUG_PATTERN.match(cleaned):
            raise ValueError(
                f"Invalid molecule id '{value}'. Use lowercase letters, digits, and hyphens."
            )
        return cleaned

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not CATEGORY_PATTERN.match(cleaned):
            raise ValueError(
                f"Invalid category '{value}'. Use lowercase letters, digits, and underscores."
            )
        return cleaned

    @field_validator("formula")
    @classmethod
    def validate_formula(cls, value: str) -> str:
        cleaned = value.strip()
        if not FORMULA_PATTERN.match(cleaned):
            raise ValueError(f"Invalid molecular formula '{value}'.")
        return cleaned

    @field_validator("name", "smiles", "description")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class MoleculeCatalog(BaseModel):
    """Root schema for data/molecules.json."""

    schema_version: str = "1.0.0"
    categories: Dict[str, CategoryInfo] = Field(default_factory=dict)
    molecules: List[MoleculeRecord]

    @model_validator(mode="after")
    def validate_catalogue(self) -> "MoleculeCatalog":
        seen: set[str] = set()
        names: set[str] = set()
        cids: set[int] = set()
        structures: set[str] = set()
        for category, info in self.categories.items():
            if not CATEGORY_PATTERN.fullmatch(category) or not info.name.strip():
                raise ValueError(f"Invalid category metadata for '{category}'.")
        for molecule in self.molecules:
            if self.categories and molecule.category not in self.categories:
                raise ValueError(f"Unregistered category '{molecule.category}'.")
            name = molecule.name.casefold()
            if name in names:
                raise ValueError(f"Duplicate molecule name '{molecule.name}'.")
            names.add(name)
            if molecule.pubchem_cid is not None:
                if molecule.pubchem_cid in cids:
                    raise ValueError(f"Duplicate PubChem CID {molecule.pubchem_cid}.")
                cids.add(molecule.pubchem_cid)
            if molecule.id in seen:
                raise ValueError(f"Duplicate molecule id '{molecule.id}' in catalogue.")
            seen.add(molecule.id)
            structure = Chem.MolFromSmiles(molecule.smiles)
            if structure is None:
                raise ValueError(f"Invalid SMILES for '{molecule.id}'.")
            if rdMolDescriptors.CalcMolFormula(structure) != molecule.formula:
                raise ValueError(f"Formula and SMILES disagree for '{molecule.id}'.")
            if abs(Descriptors.MolWt(structure) - molecule.molecular_weight) > 0.05:
                raise ValueError(f"Molecular weight and SMILES disagree for '{molecule.id}'.")
            canonical = Chem.MolToSmiles(structure)
            if canonical in structures:
                raise ValueError(f"Duplicate molecular structure for '{molecule.id}'.")
            structures.add(canonical)
        return self


class MoleculeRegistry:
    """In-memory index over the structured molecule catalogue."""

    def __init__(self, catalog_path: Path | str = DEFAULT_CATALOG_PATH) -> None:
        self.catalog_path = Path(catalog_path)
        self._catalog = self._load_catalog(self.catalog_path)
        self._molecules_by_id: Dict[str, MoleculeRecord] = {
            mol.id: mol for mol in self._catalog.molecules
        }

    @staticmethod
    def _load_catalog(path: Path) -> MoleculeCatalog:
        if not path.exists():
            raise FileNotFoundError(f"Molecule catalogue file not found: {path}")
        with path.open("r", encoding="utf-8") as handle:
            raw_data = json.load(handle)
        return MoleculeCatalog.model_validate(raw_data)

    @property
    def molecule_count(self) -> int:
        return len(self._catalog.molecules)

    @property
    def molecule_ids(self) -> KeysView[str]:
        return self._molecules_by_id.keys()

    def has_category(self, category_id: str) -> bool:
        normalized = category_id.strip().lower()
        if normalized in self._catalog.categories:
            return True
        return any(mol.category == normalized for mol in self._catalog.molecules)

    def list_molecules(
        self,
        category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[MoleculeRecord]:
        results = self._catalog.molecules

        if category is not None:
            normalized_cat = category.strip().lower()
            results = [mol for mol in results if mol.category == normalized_cat]

        if search is not None:
            query = search.strip().lower()
            results = [
                mol
                for mol in results
                if query in mol.id
                or query in mol.name.lower()
                or query in mol.formula.lower()
                or query in mol.description.lower()
            ]

        return list(results)

    def get_molecule(self, molecule_id: str) -> Optional[MoleculeRecord]:
        return self._molecules_by_id.get(molecule_id.strip().lower())

    def list_categories(self) -> List[CategorySummary]:
        grouped: Dict[str, List[str]] = {
            cat_id: [] for cat_id in self._catalog.categories
        }
        for mol in self._catalog.molecules:
            grouped.setdefault(mol.category, []).append(mol.id)

        summaries: List[CategorySummary] = []
        for cat_id, mol_ids in grouped.items():
            meta = self._catalog.categories.get(cat_id)
            display_name = meta.name if meta else cat_id.replace("_", " ").title()
            description = meta.description if meta else ""
            summaries.append(
                CategorySummary(
                    id=cat_id,
                    name=display_name,
                    description=description,
                    molecule_count=len(mol_ids),
                    molecule_ids=mol_ids,
                )
            )
        return summaries
