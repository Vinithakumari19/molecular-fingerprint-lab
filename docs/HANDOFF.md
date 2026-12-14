# Demonstration and deployment

## Demonstration

1. Start both processes from the root guide and open the dashboard. Check the live service indicator, 13 molecules, five categories and six production trajectories. The two registered SDF files are independent of the 11 generated display conformers.
2. Open Molecule Explorer. Filter by C3H8O, inspect both propanols, rotate and switch between sticks and space filling. Search for a sugar to see the conformer source. A generated display does not imply hydration data.
3. On Simulation Workspace, expand a verified run. Match its SHA-256 digest and seed with the CSV and raw manifest. Show the parameter planner separately. Editing the planner does not launch cloud jobs.
4. In Hydration Analysis, switch the oxygen radial distribution to carbon and compare one seed to the mean. Read the table in physical units. Choose methanol to demonstrate the unavailable-data state.
5. Select the two propanols on Molecular Comparison. Compare the hydroxyl location and shell occupancy. Other selections retain registry metadata without invented fingerprints.
6. Open Results & Provenance. Check a descriptor at each seed, compare the means and expand a DCD digest.
7. Open Machine Learning Lab. Explain how four training trajectories predict a held-out pair. Each matrix sums to six. The PCA uses the full dataset and is descriptive. Finish with the limitations in RESULTS.md.

## Deployment boundary

The tested deployment shape uses a built SPA and a separate read-only FastAPI process behind a common origin. Use the Python dependencies and npm lock described in the project guide. Build with npm run build. Serve frontend/dist as static files. Route /api/ to the backend before the SPA fallback, stripping /api. Serve index.html for client-side routes. Set VITE_API_BASE_URL at build time only if the API uses a different prefix. Cross-origin deployment also needs the specific approved origin in the backend CORS list.

Run the service from the repository root with a nonprivileged identity. It needs backend/, data/, simulation/simulation_config.json and both propanol SDF files. Keep raw trajectories, binary checkpoints, Git metadata, notebooks and working directories outside the web root. Use HTTPS and the host's access controls. Add request rate limits for structure generation. A GPU is unnecessary for serving the publication. Replace CSV and JSON together as a release and restart the service. Roll back by restoring the preceding pair and frontend build.

Before release, verify the backend health and benchmark responses, deep links, WebGL support and the browser integration tests. The viewer is lazy loaded. A Vite warning for its size concerns first use of the viewer. An unavailable WebGL context should show a message. Tests use loopback only and do not establish performance, availability or access controls on a remote host.

## Repository handoff

The source was the local checkout of Vinithakumari19/molecular-fingerprint-lab at e38971c on feature/hydration-analysis. The inspected remote main was 0334c21 and was an ancestor of the source. Person 2 branched from verification/production at 818382a. See [the local change set](PERSON_2_COMPLETION_REPORT.md). Fetch again and review changes against current main and your team branch before proposing a pull request. Do not force-push. Review the staged paths and keep simulation/outputs ignored. No remote publication is required for the demonstration.

## Archive layout

Each run is under simulation/outputs/{molecule}/research_production/seed_{seed}. Keep verified.json with the trajectory, equilibrated and final PDB, thermodynamic CSV, feature JSON, summary CSV, RDF CSV, restart checkpoints, resume marker and provenance. The logs directory contains cumulative execution and feature extraction logs. The application uses relative paths and trajectory digests. Absolute Colab paths in raw provenance identify the execution environment. The local.ok markers, if present, are transfer bookkeeping only. The separate smoke ZIP is for diagnostics.
