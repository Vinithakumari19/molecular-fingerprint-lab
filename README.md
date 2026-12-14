# Molecular Fingerprint Lab

Explore a 13-molecule registry and compare hydration around 1-propanol and 2-propanol. The benchmark uses explicit-water OpenMM molecular dynamics. Only the two propanols have production data. The React app is a read-only analysis interface with a separate protocol planner.

## Reading the benchmark

Six production trajectories cover two propanol isomers with three independent-seed replicas per isomer. Each trajectory spans 3 ns, giving 18 ns of aggregate production. Seven of 16 extracted hydration descriptors enter classification. Each classifier achieved a reproducible but exploratory 100% accuracy on the same six held-out runs across three seed-pair folds. Generalisation to unseen molecules and simulation convergence have not been demonstrated. There has been no external experimental validation.

The hashes on Results & Provenance identify the original DCDs. A separate archive fixes the DCD terminal step and final PDB cell for all six runs. The coordinates, periodic trajectory cells and published results are unchanged. Read the [scientific metadata correction report](docs/SCIENTIFIC_METADATA_CORRECTION_REPORT.md) before using a trajectory or PDB. Keep the original equilibrated PDBs as topology references only.

## Start locally on Windows

For this checkout, open two PowerShell terminals at the repository root. Use the project interpreter explicitly. The existing environment and frontend dependencies are sufficient.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

For a fresh checkout, create `.venv` with Python 3.12, install `requirements-tested.txt` with that environment's pip, and use Node 22.6+ and `npm ci` in `frontend`. The compact publication in `data/` supports local viewing without a GPU. The molecular simulation environment is separate.

Open http://127.0.0.1:5173/. Vite forwards /api to the service on port 8000. API documentation is at http://127.0.0.1:8000/docs.

## Architecture

- backend/registry.py validates data/molecules.json. FastAPI serves /health, /molecules, /categories, /molecules/{id}/structure, /compare and /benchmark.
- simulation/ prepares the SDF solutes, runs molecular dynamics, verifies trajectories and computes features. The explicit Linux lock records the resolved scientific environment. That environment is independent of the application.
- ml/evaluate.py verifies file hashes, evaluates models and publishes data/hydration_features.csv and data/benchmark.json. The CSV carries full descriptors, run identity and DCD digest. JSON adds RDF traces, protocol, model results and uncertainty.
- frontend/src/components/Benchmark.tsx presents those records with React and Recharts. The structure viewer loads 3Dmol.js on demand. Browser requests cannot launch a compute job.

## Verify and review

Start in the repository root. Install Playwright 1.66.0 and Chrome for browser QA, or use the existing package location documented in the [route report](docs/ROUTE_TEST_REPORT.md).

```powershell
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv --benchmark data/benchmark.json
.\.venv\Scripts\python.exe -m pytest -q backend/tests
Push-Location frontend
npm.cmd test
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m qa.browser --screenshots .qa/screenshots
```

Visit `/results` to inspect seed-level measurements and trajectory hashes. The other pages are `/`, `/dashboard`, `/molecules`, `/simulations`, `/hydration`, `/compare` and `/ml-lab`. Missing reports are withheld. The backend checks the ML report by replaying the grouped evaluation and caching up to four distinct input sets.

See [production import and CSV schema](docs/FEATURE_CSV_SCHEMA.md), [simulation workflow](simulation/README.md), [test evidence](docs/INTEGRATION_TEST_REPORT.md) and [Person 2 completion](docs/PERSON_2_COMPLETION_REPORT.md). With matching raw folders under `simulation/outputs`, the optional command `.\.venv\Scripts\python.exe -m ml.report` regenerates the scientific figures and measurement document.

## Submission

- [Scientific methodology and limitations](docs/METHODS.md)
- [Experimental results](docs/RESULTS.md)
- [Demonstration and deployment](docs/HANDOFF.md)
- [Verification checklist](PROGRESS.md)

Keep the raw archive separate. Never add trajectory files, environment directories, private credentials or temporary checkpoints to Git.
