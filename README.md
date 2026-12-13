# Molecular Fingerprint Lab

Explore a 13-molecule registry and compare hydration around 1-propanol and 2-propanol. The benchmark uses explicit-water OpenMM molecular dynamics. Only the two propanols have production data. The React app is a read-only analysis interface with a separate protocol planner.

## Start locally

Use Python 3.12, Node 22 or later and npm. Work from the repository root. Keep environments outside the repository. The application uses the compact publication under data/. No GPU is needed to view results.

```sh
python -m venv ../mfl-venv
# Activate with ../mfl-venv/Scripts/Activate.ps1 on Windows or source ../mfl-venv/bin/activate on Linux.
python -m pip install -r requirements-tested.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

In another shell run the following.

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Vite forwards /api to the service on port 8000. API documentation is at http://127.0.0.1:8000/docs.

## Architecture

- backend/registry.py validates data/molecules.json. FastAPI serves /health, /molecules, /categories, /molecules/{id}/structure, /compare and /benchmark.
- simulation/ prepares the SDF solutes, runs molecular dynamics, verifies trajectories and computes features. The explicit Linux lock records the resolved scientific environment. That environment is independent of the application.
- ml/evaluate.py verifies file hashes, evaluates models and publishes data/hydration_features.csv and data/benchmark.json. The CSV carries full descriptors, run identity and DCD digest. JSON adds RDF traces, protocol, model results and uncertainty.
- frontend/src/components/Benchmark.tsx presents those records with React and Recharts. The structure viewer loads 3Dmol.js on demand. Browser requests cannot launch a compute job.

## Verify or reproduce

```sh
python -m pytest -q backend/tests
cd frontend
npm run build
npm audit
cd ..
python -m pip install playwright==1.66.0
python -m qa.browser
```

The integration test needs Chrome installed. It launches a temporary loopback server and a separate headless browser. See [simulation instructions](simulation/README.md) to recreate the raw runs. With the six raw directories present under simulation/outputs, rebuild from the project root using the application environment.

```sh
python -m ml.evaluate
python -m ml.report
```

## Submission

- [Scientific methodology and limitations](docs/METHODS.md)
- [Experimental results](docs/RESULTS.md)
- [Demonstration and deployment](docs/HANDOFF.md)
- [Verification checklist](PROGRESS.md)

Keep the raw archive separate. Never add trajectory files, environment directories, private credentials or temporary checkpoints to Git.
