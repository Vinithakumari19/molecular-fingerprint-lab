# Molecular Simulation

This folder contains the molecular dynamics simulation code.

It will prepare molecules in water, run simulations using OpenMM,
and generate trajectories for studying the behaviour of surrounding
water molecules.

---

## Phase 3, Stage 1 — Reproducible Benchmark Workflow (`1-propanol` vs `2-propanol`)

### Files in `simulation/`

- `1-propanol.sdf` & `2-propanol.sdf` — Existing RDKit 3D input conformers (`C3H8O`, 12 atoms each).
- `simulation_config.json` — Pinned package versions, scientific parameters, `smoke_test` vs `research_production` presets, and feature-extraction cutoffs.
- `prepare_molecule.py` — Validates SDF formula, SMILES identity, explicit hydrogens, 3D coordinates, assigns `am1bcc` charges, and verifies `OpenFF Sage 2.1.0` parameterization (fails loudly if anything is missing; never silently substitutes force fields or charges).
- `run_simulation.py` — 7-stage explicit-solvent OpenMM workflow (parameterization, TIP3P water box, energy minimization, NVT equilibration, NPT equilibration, production MD, and `provenance.json` export).
- `extract_features.py` — Extracts radial distribution functions $g(r)$, 1st/2nd shell water counts, solute–water H-bonds and residence time $\tau_\text{HB}$, water dipole alignment $\langle\cos\theta\rangle$, and tetrahedral order $q$.
- `molecular_fingerprint_benchmark.ipynb` — Google Colab notebook for running the workflow on Colab GPUs/CPUs without straining a Windows laptop.

### Scientific Configuration (`simulation_config.json`)

- **Force field:** OpenFF Sage 2.1.0 (`openff-2.1.0.offxml`)
- **Water model:** TIP3P (`amber14/tip3p.xml` for solvent placement; Sage 2.1.0 parameters in OpenMM)
- **Partial charges:** `am1bcc` (via AmberTools)
- **Ensemble & electrostatics:** `298.15 K`, `1.0 bar`, periodic boundary conditions, `PME` (`1.0 nm` cutoff), `2.0 fs` timestep with `HBonds` constraints

### Smoke Test vs. Research Production

- **`smoke_test`:** Short run (`5 ps` production, 1 seed) strictly for verifying that the pipeline runs without errors. **Not scientifically sufficient for research conclusions.**
- **`research_production`:** Full equilibration (`100 ps` NVT + `250 ps` NPT) and `3.0 ns` production across 3 independent random seeds (`101`, `202`, `303`).

### Output & Git Hygiene

- Simulation trajectories (`.dcd`) and temporary outputs are written under `simulation/outputs/` and excluded from Git via `.gitignore` (`*.dcd`, `simulation/outputs/`, etc.).
- Only compact, verified CSV summaries, RDF curves, and provenance JSON files should be transferred back to `data/`.
