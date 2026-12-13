import csv
import logging

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Path as FastAPIPath, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.analysis import compare_hydration_data, load_hydration_data, research_seeds
from backend.registry import MoleculeRegistry, SLUG_PATTERN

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
    import json

    path = HYDRATION_DATA_PATH.with_name("benchmark.json")
    if not path.exists():
        return {"runs": [], "stats": {}, "ml": None}
    try:
        from backend.analysis import EXTENDED
        from statistics import mean, stdev
        from math import isclose

        payload = json.loads(path.read_text(encoding="utf8"))
        names = {"1-propanol", "2-propanol"}
        data = load_hydration_data(HYDRATION_DATA_PATH, names)
        runs = payload["runs"]
        if (
            len(runs) != 6
            or len({r["sha256"] for r in runs}) != 6
            or {(r["molecule"], r["seed"]) for r in runs}
            != {(name, seed) for name in names for seed in (101, 202, 303)}
        ):
            raise ValueError("Incomplete benchmark")
        with HYDRATION_DATA_PATH.open(encoding="utf8") as handle:
            rows = {
                (r["molecule_id"], int(r["seed"])): r for r in csv.DictReader(handle)
            }
        for r in runs:
            key = r["molecule"], r["seed"]
            row = rows[key]
            if (
                data[key[0], RESEARCH_PRESET, "simulation", key[1]][0] != "verified"
                or row["provenance"] != "sha256:" + r["sha256"]
                or len(r["rdf"]) != 200
                or set(r["features"]) != set(EXTENDED[6:])
                or r["provenance"]["status"] != "completed"
                or r["provenance"]["seed"] != key[1]
                or r["provenance"]["molecule_id"] != key[0]
                or any(
                    abs(b["r_angstrom"] - (i + 0.5) * 0.05) > 1e-4
                    or min(
                        b["g_polar_oxygen"], b["g_nonpolar_carbon"], b["g_heavy_total"]
                    )
                    < 0
                    for i, b in enumerate(r["rdf"])
                )
                or any(float(row[k]) != v for k, v in r["features"].items())
            ):
                raise ValueError("Inconsistent results")
        for m in names:
            for k in EXTENDED[6:]:
                vals = [r["features"][k] for r in runs if r["molecule"] == m]
                stats = payload["stats"][m][k]
                if not isclose(mean(vals), stats["mean"], abs_tol=1e-10) or not isclose(
                    stdev(vals), stats["sd"], abs_tol=1e-10
                ):
                    raise ValueError("Summary mismatch")
        if len(payload["ml"]["scores"]) != 3:
            raise ValueError("Missing models")
        for score in payload["ml"]["scores"]:
            matrix = score["matrix"]
            if sum(map(sum, matrix)) != 6 or not isclose(
                (matrix[0][0] + matrix[1][1]) / 6, score["accuracy"]
            ):
                raise ValueError("Invalid evaluation")
        json.dumps(payload, allow_nan=False)
        return payload
    except (OSError, KeyError, IndexError, TypeError, ValueError, csv.Error) as exc:
        raise HTTPException(503, "Benchmark failed validation") from exc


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
