import csv
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi import Path as FastAPIPath
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.analysis import compare_hydration_data, load_hydration_data, research_seeds
from backend.publication import load_publication
from backend.registry import SLUG_PATTERN, MoleculeRegistry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HYDRATION_DATA_PATH = PROJECT_ROOT / "data" / "hydration_features.csv"

SIMULATION_CONFIG_PATH = PROJECT_ROOT / "simulation" / "simulation_config.json"
RESEARCH_PRESET = "research_production"
MOLECULE_ID_PATTERN = r"^[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*$"
logger = logging.getLogger(__name__)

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


@app.exception_handler(RequestValidationError)
async def invalid_request(_request, error):
    details = []
    for issue in error.errors():
        location = ".".join(map(str, issue["loc"]))
        details.append(f"{location}: {issue['msg']}")
    return JSONResponse(status_code=422, content={"detail": "; ".join(details)})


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
        pattern=MOLECULE_ID_PATTERN,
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
def compare_molecules(
    molecule_a: str = "1-propanol",
    molecule_b: str = "2-propanol",
):
    molecule_ids = [molecule_a.lower(), molecule_b.lower()]
    for molecule in molecule_ids:
        if len(molecule) > 64 or not SLUG_PATTERN.fullmatch(molecule):
            raise HTTPException(422, detail=f"Invalid molecule ID '{molecule}'.")
        if registry.get_molecule(molecule) is None:
            raise HTTPException(
                404, detail=f"Molecule '{molecule}' was not found in the registry."
            )
    if molecule_ids[0] == molecule_ids[1]:
        raise HTTPException(422, detail="Choose two distinct molecules.")

    try:
        data = load_hydration_data(HYDRATION_DATA_PATH, registry.molecule_ids)
    except FileNotFoundError:
        return {
            "status": "data_not_available",
            "message": "Simulation data has not been added yet.",
        }
    except (OSError, ValueError, csv.Error):
        logger.exception("Unable to load hydration data")
        return {"status": "error", "message": "Hydration data could not be validated."}

    try:
        seeds = research_seeds(SIMULATION_CONFIG_PATH, RESEARCH_PRESET)
    except (OSError, ValueError):
        logger.exception("Unable to load required simulation seeds")
        return {
            "status": "error",
            "message": "The research simulation configuration is invalid.",
        }

    comparison = compare_hydration_data(data, molecule_ids, RESEARCH_PRESET, seeds)
    if comparison is None:
        return {
            "status": "data_not_available",
            "message": "Both molecules need complete verified results for every required research seed.",
        }
    return {"status": "success", "comparison": comparison}


@app.get("/benchmark")
def benchmark():
    path = HYDRATION_DATA_PATH.with_name("benchmark.json")
    if not path.is_file():
        return {"runs": [], "stats": {}, "ml": None, "ml_status": "missing"}
    try:
        return load_publication(HYDRATION_DATA_PATH, path, SIMULATION_CONFIG_PATH)
    except FileNotFoundError as exc:
        raise HTTPException(503, "Production CSV or protocol file missing.") from exc
    except (
        OSError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        ArithmeticError,
        csv.Error,
    ) as exc:
        raise HTTPException(
            503,
            "Production data failed validation. Check the CSV and benchmark together.",
        ) from exc


@app.get("/molecules/{molecule_id}/structure")
def structure(molecule_id: str):
    from rdkit import Chem
    from rdkit.Chem import AllChem

    record = registry.get_molecule(molecule_id)
    if not record:
        raise HTTPException(404, "Unknown molecule")
    if record.id in {"1-propanol", "2-propanol"}:
        sdf = PROJECT_ROOT / "simulation" / (record.id + ".sdf")
        return {"sdf": sdf.read_text(), "source": "Simulation input SDF"}
    mol = Chem.AddHs(Chem.MolFromSmiles(record.smiles))
    note = ""
    if any(
        tag == "?" for _, tag in Chem.FindMolChiralCenters(mol, includeUnassigned=True)
    ):
        note = " (unspecified stereocenters shown as one possible configuration)"
    params = AllChem.ETKDGv3()
    params.randomSeed = 42
    if AllChem.EmbedMolecule(mol, params) != 0:
        raise HTTPException(422, "No 3D conformer available")
    return {
        "sdf": Chem.MolToMolBlock(mol),
        "source": "RDKit ETKDG conformer - visualization only" + note,
    }
