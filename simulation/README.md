# Molecular Simulation Pipeline (`simulation/`)

## 1. Project Overview & Research Objective

This module implements the explicit-solvent molecular dynamics (MD) and hydration feature-extraction pipeline for **Molecular Fingerprint Lab**.

- **Research Question:** *Can the behaviour of surrounding water molecules create distinctive hydration fingerprints that help distinguish different molecules?*
- **Benchmark Molecules:**
  - `1-propanol` (`C3H8O`, canonical SMILES `CCCO`, primary alcohol, 12 atoms including 8 explicit hydrogens) — input structure: `simulation/1-propanol.sdf`
  - `2-propanol` (`C3H8O`, canonical SMILES `CC(C)O`, secondary alcohol, 12 atoms including 8 explicit hydrogens) — input structure: `simulation/2-propanol.sdf`

Both molecules are structural isomers with identical molecular formulas (`C3H8O`) and atom counts (`12`), differing only in whether the hydroxyl (`-OH`) group sits on a terminal (`CH2`) or central (`CH`) carbon.

---

## 2. Folder Structure

```text
simulation/
├── 1-propanol.sdf                        # Original 3D structure (preserved read-only)
├── 2-propanol.sdf                        # Original 3D structure (preserved read-only)
├── simulation_config.json                # Validated scientific & preset configuration
├── config_validation.py                  # Strict schema, unit, and preset validator
├── prepare_molecule.py                   # SDF, geometry, AM1-BCC & OpenFF Sage 2.1.0 checks
├── run_simulation.py                     # OpenMM explicit-solvent MD & provenance engine
├── extract_features.py                   # RDF, shell, H-bond, residence, dipole & q extractor
├── molecular_fingerprint_benchmark.ipynb # Google Colab notebook workflow
├── environment.yml                       # Full Linux/macOS/Colab conda-forge environment
├── requirements.txt                      # Tested Python 3.12 pip/uv dependencies (no AmberTools)
├── README.md                             # This documentation
├── tests/                                # Automated unit & integration test suite
└── outputs/                              # Ignored by Git (trajectories, logs, reports, plots)
    ├── preparation/
    ├── smoke_test/<molecule>/seed_<seed>/
    ├── research_production/<molecule>/seed_<seed>/
    └── features/<molecule>/
```

---

## 3. Software Requirements & Environment Setup

### Important OS Compatibility Note (`AmberTools` / AM1-BCC)
`OpenFF Toolkit` assigns classical `AM1-BCC` partial charges via `AmberTools` (`antechamber` / `sqm`). On `conda-forge`, `ambertools` is built for `linux-64`, `linux-aarch64`, `linux-ppc64le`, `osx-64`, and `osx-arm64` — **there is no native `win-64` `ambertools` package or PyPI wheel**.

- **Recommended full-pipeline environment (Linux x86_64, WSL2 Ubuntu, macOS, or Google Colab):**
  ```bash
  conda env create -f simulation/environment.yml
  conda activate molecular-fingerprint-sim
  ```
  *(Or use `mamba env create -f simulation/environment.yml` / Google Colab via `simulation/molecular_fingerprint_benchmark.ipynb`.)*

- **Local Windows development/testing environment (`uv` + Python 3.12, without AmberTools):**
  ```powershell
  uv python install 3.12
  uv venv --python 3.12 .venv
  uv pip install --python .venv\Scripts\python.exe -r simulation/requirements.txt
  ```
  This environment runs structure/geometry validation, configuration validation, OpenFF Sage 2.1.0 + TIP3P OpenMM system tests (with explicit test charges inside unit tests), MDTraj feature extraction, and the automated test suite. End-to-end `am1bcc` charge assignment fails explicitly until run on Linux/WSL2/Colab with `AmberTools`.

### Tested Local Package Versions (Windows x86_64 `.venv`, Python `3.12.14`)
- `openmm==8.6.1` (platforms detected: `Reference`, `CPU`, `OpenCL`)
- `openff-toolkit==0.19.1`
- `openff-interchange==0.5.5.post1`
- `openff-forcefields==2026.11.0.post1`
- `mdtraj==1.11.2`
- `rdkit==2026.9.3`
- `numpy==2.5.5`, `scipy==1.18.1`, `pandas==3.1.2`, `matplotlib==3.11.2`
- `pytest==9.2.0`, `nbformat==5.11.1`

---

## 4. Scientific Methodology & Configuration (`simulation_config.json`)

- **Force field:** OpenFF Sage 2.1.0 (`openff-2.1.0.offxml`)
- **Water model:** TIP3P (`amber14/tip3p.xml` coordinate box + OpenFF `openff-2.1.0.offxml` TIP3P parameters: `q_O = -0.834 e`, `q_H = +0.417 e`, `sigma_O = 0.31507 nm`, `eps_O = 0.6364 kJ/mol`, rigid 3-site water geometry)
- **Partial charges:** `am1bcc` (explicit failure if `AmberTools`/`OpenEye` is unavailable; no silent substitution)
- **Thermodynamic state:** `298.15 K` (`LangevinMiddleIntegrator`, friction `1.0 ps^-1`), `1.0 bar` (`MonteCarloBarostat`, frequency `25` steps)
- **Electrostatics & Cutoffs:** `PME`, `nonbonded_cutoff_nm = 0.9`, `vdw_switch_width_nm = 0.1`, analytical long-range dispersion correction enabled (matching `openff-2.1.0.offxml` calibrated defaults)
- **Timestep & Constraints:** `2.0 fs` with `HBonds` constraints and periodic boundary conditions

### Presets (Strictly Isolated)
| Preset | NVT | NPT | Production | Seeds | Purpose |
|---|---|---|---|---|---|
| `smoke_test` | 2 ps (`1,000` steps) | 2 ps (`1,000` steps) | 5 ps (`2,500` steps) | `[42]` | Pipeline verification ONLY (`is_production_scientific_data: false`) |
| `research_production` | 100 ps (`50,000` steps) | 250 ps (`125,000` steps) | 3 ns (`1,500,000` steps) | `[101, 202, 303]` | Scientific data generation (`is_production_scientific_data: true`) |

---

## 5. Exact Commands

### A. Molecular Preparation & Validation
Run full validation (exits non-zero if `AmberTools` is absent):
```bash
python simulation/prepare_molecule.py --molecule 1-propanol
python simulation/prepare_molecule.py --molecule 2-propanol
```
Or write the structured `PASS` / `FAIL` / `NOT RUN` JSON report without aborting on missing `AmberTools`:
```bash
python simulation/prepare_molecule.py --molecule 1-propanol --non-strict
python simulation/prepare_molecule.py --molecule 2-propanol --non-strict
```
Reports are written to `simulation/outputs/preparation/<molecule>_preparation_report.json`.

### B. Smoke Test (First Execution Priority)
```bash
python simulation/run_simulation.py --molecule 1-propanol --preset smoke_test
python simulation/run_simulation.py --molecule 2-propanol --preset smoke_test
```
Outputs go to `simulation/outputs/smoke_test/<molecule>/seed_<seed>/`:
- `production.dcd`, `equilibrated.pdb`, `final.pdb`, `md_state.csv`, `simulation.log`, `effective_config.json`, `provenance.json`, `execution_status.json`

### C. Research Production (Run Only After Smoke Test Passes)
```bash
python simulation/run_simulation.py --molecule 1-propanol --preset research_production
python simulation/run_simulation.py --molecule 2-propanol --preset research_production
```
Outputs go to `simulation/outputs/research_production/<molecule>/seed_<101|202|303>/`.

### D. Hydration Feature Extraction
```bash
python simulation/extract_features.py \
  --molecule 1-propanol \
  --trajectory simulation/outputs/research_production/1-propanol/seed_101/production.dcd \
  --topology simulation/outputs/research_production/1-propanol/seed_101/equilibrated.pdb \
  --provenance simulation/outputs/research_production/1-propanol/seed_101/provenance.json \
  --output-dir simulation/outputs/features/1-propanol_seed_101
```
Generates:
- `<molecule>_features.json` (summary observables + full methodology/parameter metadata)
- `<molecule>_summary.csv`
- `<molecule>_per_frame_metrics.csv` (instantaneous shell & H-bond counts)
- `<molecule>_rdf.csv` (`g_polar_oxygen`, `g_nonpolar_carbon`, `g_heavy_total`)
- `<molecule>_hbond_survival.csv` (both intermittent `C_HB(dt)` and continuous `S_HB(dt)`)
- `<molecule>_dipole_distribution.csv`
- `<molecule>_rdf.png`, `<molecule>_hbond_survival.png`, `<molecule>_timeseries.png`

### E. Automated Test Suite
```bash
pytest simulation/tests -v -rs
```

---

## 6. Provenance & Reproducibility

Every simulation run records `provenance.json`, `effective_config.json`, and `execution_status.json` containing:
- Molecule identity, canonical SMILES, and SHA-256 checksum of the input `.sdf`
- Force field (`OpenFF Sage 2.1.0` / `openff-2.1.0.offxml`), water model (`tip3p`), charge method (`am1bcc`)
- Exact software versions, host OS, OpenMM compute platform, random seed
- Temperature, pressure, timestep, integrator, barostat, step counts, duration, stage-by-stage timings, and trajectory verification results

Large trajectory files (`*.dcd`, `simulation/outputs/`) are excluded in `.gitignore`.

---

## 7. Implementation & Verification Status

| Component | Status | Notes |
|---|---|---|
| `simulation_config.json` & `config_validation.py` | **Implemented & Tested** | Schema, units, cutoff alignment (`0.9 nm`), and preset isolation verified by unit tests |
| `prepare_molecule.py` (structure/H/geometry/OpenFF coverage) | **Implemented & Tested** | `PASS` on both `1-propanol.sdf` and `2-propanol.sdf` |
| `prepare_molecule.py` (`am1bcc` charges) | **Implemented / Blocked on Windows** | Fails explicitly on native Windows because `AmberTools` has no `win-64` build; requires Linux/WSL2/Colab |
| `run_simulation.py` (TIP3P solvation, OpenMM MD, DCD/provenance) | **Implemented & Tested (Synthetic Charges in Test)** | Fixed `amber14/tip3p.xml` `UNK` crash; engine mechanics & DCD verified in isolated `pytest` integration test; real AM1-BCC smoke test blocked on Windows |
| `extract_features.py` (RDF, shells, H-bonds, residence, dipole, `q`, plots) | **Implemented & Tested** | Fixed NumPy 2.x `trapezoid`, PBC dipole wrapping, added continuous + intermittent H-bond survival and plots |
| `molecular_fingerprint_benchmark.ipynb` | **Implemented / Fresh Colab NOT RUN** | Validated JSON/nbformat structure locally; fresh Google Colab execution not run from local Windows host |

---

## 8. Scientific Limitations & Troubleshooting

1. **Smoke test is non-scientific:** `smoke_test` runs 5 ps of production solely to verify execution and I/O. Never treat smoke-test outputs as equilibrated hydration measurements.
2. **TIP3P kinetics:** TIP3P reproduces structural hydration reasonably for Sage benchmarks but overestimates bulk water self-diffusion; interpret H-bond residence times comparatively across isomers.
3. **Production convergence:** For 3 ns production runs, inspect `md_state.csv` density/potential-energy convergence and replicate variance across seeds `101`, `202`, and `303` before drawing conclusions.
4. **Missing AmberTools error:** Run inside `conda` / `mamba` (`simulation/environment.yml`) on Linux, WSL2 Ubuntu, macOS, or Google Colab.
