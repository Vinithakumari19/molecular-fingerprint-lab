
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.analysis import load_hydration_data, compare_hydration_data

app = FastAPI(
    title="Molecular Fingerprint Lab API",
    description="Backend for comparing molecular hydration fingerprints.",
    version="1.0.0"
)

# Allow our React frontend to communicate with this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initial molecule information
MOLECULES = {
    "1-propanol": {
        "name": "1-Propanol",
        "formula": "C3H8O",
        "smiles": "CCCO",
        "description": "A primary alcohol with its OH group at the end of the carbon chain."
    },
    "2-propanol": {
        "name": "2-Propanol",
        "formula": "C3H8O",
        "smiles": "CC(O)C",
        "description": "A secondary alcohol with its OH group attached to the middle carbon."
    }
}


@app.get("/")
def home():
    return {
        "message": "Welcome to Molecular Fingerprint Lab API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/molecules")
def get_molecules():
    return MOLECULES


@app.get("/molecules/{molecule_id}")
def get_molecule(molecule_id: str):
    molecule = MOLECULES.get(molecule_id.lower())

    if molecule is None:
        return {"error": "Molecule not found"}

    return molecule


@app.get("/compare")
def compare_molecules():
    try:
        data = load_hydration_data("data/hydration_features.csv")
        comparison = compare_hydration_data(data)

        return {
            "status": "success",
            "comparison": comparison
        }

    except FileNotFoundError:
        return {
            "status": "data_not_available",
            "message": "Simulation data has not been added yet."
        }

    except ValueError as error:
        return {
            "status": "error",
            "message": str(error)
        }
