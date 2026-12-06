
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Path as FastAPIPath, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.analysis import compare_hydration_data, load_hydration_data
from backend.registry import MoleculeRegistry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HYDRATION_DATA_PATH = PROJECT_ROOT / "data" / "hydration_features.csv"

app = FastAPI(
    title="Molecular Fingerprint Lab API",
    description="Backend for managing the molecule registry and comparing molecular hydration fingerprints.",
    version="1.1.0",
)

# Allow our React frontend to communicate with this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

registry = MoleculeRegistry()


@app.get("/")
def home():
    return {
        "message": "Welcome to Molecular Fingerprint Lab API",
        "status": "running",
    }


@app.get("/health")
def health_check():
    categories = registry.list_categories()
    return {
        "status": "healthy",
        "molecules_loaded": registry.molecule_count,
        "categories_count": len(categories),
    }


@app.get("/molecules")
def get_molecules(
    category: Optional[str] = Query(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Filter molecules by category identifier (e.g. alcohol, sugar).",
    ),
    search: Optional[str] = Query(
        default=None,
        min_length=1,
        max_length=64,
        description="Case-insensitive search across molecule ID, name, formula, and description.",
    ),
):
    if category is not None and not registry.has_category(category):
        available = [cat.id for cat in registry.list_categories()]
        raise HTTPException(
            status_code=404,
            detail=f"Category '{category}' not found. Available categories: {available}",
        )

    molecules = registry.list_molecules(category=category, search=search)
    return {
        "count": len(molecules),
        "molecules": molecules,
    }


@app.get("/molecules/{molecule_id}")
def get_molecule(
    molecule_id: str = FastAPIPath(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Unique molecule identifier (e.g. 1-propanol, aspirin).",
    ),
):
    molecule = registry.get_molecule(molecule_id)
    if molecule is None:
        raise HTTPException(
            status_code=404,
            detail=f"Molecule '{molecule_id}' was not found in the registry.",
        )
    return molecule


@app.get("/categories")
def get_categories():
    categories = registry.list_categories()
    return {
        "count": len(categories),
        "categories": categories,
    }


@app.get("/compare")
def compare_molecules():
    try:
        data = load_hydration_data(HYDRATION_DATA_PATH)
        comparison = compare_hydration_data(data)

        return {
            "status": "success",
            "comparison": comparison,
        }

    except FileNotFoundError:
        return {
            "status": "data_not_available",
            "message": "Simulation data has not been added yet.",
        }

    except ValueError as error:
        return {
            "status": "error",
            "message": str(error),
        }
