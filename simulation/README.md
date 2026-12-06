# Molecular Simulation

This folder contains the molecular dynamics simulation code.

It prepares molecules in water, runs simulations using OpenMM,
and generates trajectories for studying the behaviour of surrounding
water molecules.

---

## Phase 3: Reproducible Benchmark Workflow

The initial benchmark compares `1-propanol` and `2-propanol`.
Both have molecular formula `C3H8O` but different molecular structures.

### Files in `simulation/`

- `1-propanol.sdf` and `2-propanol.sdf`: Existing 3D molecular input structures.
- `simulation_config.json`: Package versions, simulation parameters, smoke-test and research-production presets.
- `prepare_molecule.py`: Validates molecular identity, hydrogens, coordinates, AM1-BCC charges and OpenFF parameterization.
- `run_simulation.py`: OpenMM workflow for solvent preparation, minimization, equilibration, production MD and provenance export.
- `extract_features.py`: Extracts hydration features, including RDF, water-shell counts, hydrogen bonds, water orientation and tetrahedral order.
- `molecular_fingerprint_benchmark.ipynb`: Google Colab notebook for running the workflow.

### Scientific Configuration

The planned configuration includes:

- Force field: OpenFF Sage 2.1.0.
- Water model: TIP3P.
- Partial charges: AM1-BCC.
- Temperature: 298.15 K.
- Pressure: 1.0 bar.
- Electrostatics: PME.
- Cutoff: 1.0 nm.
- Timestep: 2.0 fs with hydrogen-bond constraints.

These settings describe the intended configuration. Compatibility and correct parameter assignment must be validated before production simulations.

### Smoke Test vs. Research Production

- `smoke_test`: Short run with 5 ps production and one seed. Used only to check whether the pipeline executes. It is not sufficient for research conclusions.
- `research_production`: Planned equilibration of 100 ps NVT and 250 ps NPT, followed by 3 ns production across three independent seeds: 101, 202 and 303.

### Output and Git Hygiene

Simulation trajectories and temporary outputs belong under `simulation/outputs/` and should not be committed to Git.

Only verified, compact feature summaries, RDF data and provenance records should be transferred to `data/`.

Do not report simulated values or scientific conclusions until the corresponding simulations have successfully completed and their outputs have been validated.
