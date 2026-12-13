# Completion report · 14 December 2026

## Verified milestones

- [x] Preserved the original checkout and archived e38971c before changes. Fetched the remote branches and verified that main at 0334c21 is an ancestor. Worked locally on verification/production.
- [x] Confirmed NVIDIA Tesla T4 and executed CUDA in PyTorch and OpenMM. Captured 317 resolved Linux packages. Verified Sage 2.1.0, AM1-BCC, periodic PME, the water charges, atom counts and constraints.
- [x] Both seed-42 smoke workflows passed minimization, NVT, NPT, short dynamics and hydration extraction. Their data are excluded from the publication.
- [x] Verified all six production trajectories. Each has 1,500,000 production steps, 3,000 frames, 3,000 state rows, 30 checkpoint files and a restart marker. Total production is 18 ns. Mean temperatures span 298.338–298.661 K and mean densities span 0.98487–0.98528 g/mL. These checks cannot establish convergence.
- [x] Replayed the last 50,000 steps of a separate copy of seed 101 for 1-propanol. The replay passed full validation with a different DCD hash. Restart continuity is demonstrated. Bitwise reproducibility is not claimed.
- [x] Verified downloaded hashes for DCD, equilibrated and final PDB, state CSV, provenance, features and RDF in each run. Recalculated each input digest using the original config, SDF and seed.
- [x] Published 16 hydration descriptors per run, three RDF series, replicate means, SD and SE. Repeated the grouped evaluation from local raw archives. Predictions, PCA and importance values matched the independent calculation from the transferred summary files.
- [x] All three models correctly classified six held-out trajectories each. The small sample only supports an exploratory result for this pair. See [results](docs/RESULTS.md).
- [x] Passed 21 Python tests and 22 subtests, including structure checks for 13 molecules, missing and corrupt data, simulation grouping and model replication. The TypeScript and Vite production build passed. The Chrome test exercised the seven routes, 3D structure styling, run provenance, comparisons, RDF controls, missing-data state, ML tables and API error recovery.
- [x] npm audit reported zero vulnerabilities. Checks against version-specific PyPI metadata returned zero active advisories for the 42 installed local Python packages checked. These checks exclude the full scientific environment and are not a security guarantee.
- [x] Prepared the compact project, scientific documentation, separate raw evidence, demonstration instructions and local Git handoff.

## Scope and caveats

The desktop search found a feature checkout and two export copies. The Git checkout had the same simulation sources as remote main plus additional hydration validation. Its ML directory contained only a README and its original viewer was a placeholder. Those capabilities were implemented here. The scientific environment uses isolated micromamba, avoiding modifications to Colab's kernel. The chosen box construction and its implications are documented in [methods](docs/METHODS.md).

The deployed-style browser test ran locally. No external push, merge, paid compute purchase or deployment was performed. Simulation execution remains a scientific CLI and notebook operation. The website displays completed snapshots and includes a parameter planner. The on-demand 3Dmol bundle triggers a Vite size warning. Starlette warns about future deprecation of its httpx TestClient integration. Neither warning caused a test failure.

The checked application ships without the large trajectories. The full local working directory includes those files under simulation/outputs. See [handoff](docs/HANDOFF.md) for preservation and deployment.
