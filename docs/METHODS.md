# Molecular Fingerprint Lab · Computational protocol

## Question and experimental unit

Can water near the terminal hydroxyl of 1-propanol be distinguished from water near the secondary hydroxyl of 2-propanol? Both solutes have formula C₃H₈O. The two methyl groups adjacent to the secondary hydroxyl could change solvent access, packing and orientation. This is a hypothesis. No direction of effect was imposed on the data.

Each molecule has three independent velocity, thermostat and barostat seeds (101, 202 and 303). The same structure and force field are reused. A run contributes one fingerprint. Frames separated by 1 ps share molecular history, so there are six observations, not 18,000 independent samples. Reusing the same numeric seed across molecules motivates holding both trajectories of that seed out together.

## System preparation and validation

1. RDKit checks the supplied explicit-H SDF for identity, formula, twelve atoms including eight H atoms, and nonplanar finite coordinates. The web viewer uses these files for propanols. Eleven other entries use a single ETKDGv3 conformer for display only. Unspecified stereocenters can take one possible configuration.
2. OpenFF Toolkit calls AmberTools AM1-BCC. Each run records twelve finite charges. Their sum must be within 0.001 e of zero. The exact parameter file is openff-2.1.0.offxml from openff-forcefields 2026.01.0. The package release and Sage version are separate. Interchange 0.3.29 and Toolkit 0.16.5 resolved the missing NAGLChargesHandler import encountered with Interchange 0.4.5.
3. Modeller needs solute radii before adding water. The Amber water template alone rejected the UNK residue. A vacuum Sage system supplies these radii. The final solvated system is built separately with Interchange using the assigned charges. Both use combined nonbonded forces. The cubic side is the diagonal of the solute coordinate bounding box plus twice the preset padding. This implementation choice is conservative and yields different volumes. Padding is 1.0 nm in smoke and 1.4 nm in production. The two production systems have 1,181 and 1,212 TIP3P waters respectively. A system reconstruction verified water charges of −0.834, +0.417 and +0.417 e, matching solute charges, 3,551 and 3,644 constraints and a 1.0 nm PME cutoff.
4. Periodic explicit-solvent dynamics use OpenMM 8.2 on a Tesla T4. Langevin middle integration uses a 2 fs timestep, 298.15 K and friction 1/ps. Sage constrains covalent bonds involving H, with rigid water. After minimization, NVT runs for 50,000 steps. A Monte Carlo barostat at 1 bar attempts volume moves every 25 steps. The NPT equilibration lasts 125,000 steps. The same barostat remains active for 1,500,000 production steps. DCD and thermodynamic logs record every 500 steps. The final logged time of 3,350 ps includes 350 ps of equilibration. Only the last 3,000 ps enter analysis.
5. Smoke runs use seed 42, 1,000 NVT steps, 1,000 NPT steps and 2,500 production steps, sampled every 250 steps. The ten frames per solute are excluded from the results. The independent checkpoint replay is also excluded.

## Hydration fingerprint

For the six archived runs, compute time from the first saved step and stride, and use each DCD frame’s own periodic cell. The [metadata correction report](SCIENTIFIC_METADATA_CORRECTION_REPORT.md) documents the corrected terminal steps and final snapshot cells in separate copies. The original equilibrated PDBs supply topology only. Their exact end-of-equilibration cells were not recorded.

MDTraj uses the periodic unit cell stored in each DCD frame. The radial distribution g(r) is the shell density relative to bulk density. The analysis uses water O paired with the alcohol O, all carbons, or all heavy atoms. There are 200 bins over 0–1 nm at 0.005 nm spacing. Radius in the exported tables is in Å. Peak height is the global maximum of the binned curve. The post-peak minimum is the lowest bin within the next 40 bins including the peak. This heuristic is sensitive to noise. The mean of replicate peak heights can differ from the peak of the mean curve.

First-shell water O lies within 0.35 nm of any solute heavy atom. The second shell spans distances above 0.35 through 0.55 nm. Polar waters are within 0.35 nm of the alcohol O. The nonpolar count is the remainder. Water and H-bond standard deviations inside each fingerprint describe frame variation.

An H bond requires donor–acceptor separation ≤0.35 nm and D–H–A angle ≥150°. Both donation directions count. Residence is the trapezoidal integral of the intermittent bond-identity autocorrelation, normalized by mean occupancy and truncated at 50 saved-frame lags. The time interval comes from the report stride and timestep. Reformed bonds count, and sub-picosecond events are unresolved. This estimate is not a continuous lifetime.

Dipole orientation is the mean cosine between water O to H midpoint and the nearest solute heavy atom to water O. Tetrahedral order uses the four closest other water oxygens around each shell water and q = 1 − (3/8) Σ(cos θ + 1/3)² over the six angle pairs. Both descriptors pool shell-water observations under minimum-image periodicity. The setup assumes orthorhombic cells.

## Quality gates and uncertainty

Verification checks identity, preset, charge sum, minimization, expected frame and atom counts, finite coordinates, unit cells larger than twice the cutoff, state-log step and time continuity, finite measurements and charge/donor sanity. SHA-256 ties each publication row to the original trajectory. The publication script rechecks trajectory, topology, log, provenance, final structure, feature and RDF files. Mean, sample SD and standard error (SD/√3) give each run equal weight. Three runs provide limited precision. Temperature, density and half-run diagnostics are quality checks and cannot establish equilibrium.

## Exploratory learning

Seven inputs are first-shell count, H-bond count, polar RDF height and peak radius, intermittent residence integral, dipole cosine and tetrahedral order. Identifiers, box sizes, water totals, seeds, temperatures and trajectories are excluded. In three leave-one-seed-pair-out folds, a standard scaler is fit to four training observations. Logistic regression, a 300-tree random forest with random state 42 and a linear SVM each predict two held-out observations. No hyperparameter search is performed. Confusion matrices use actual rows and predicted columns, ordered 1-propanol then 2-propanol. Macro F1 gives both classes equal weight. A constant-class classifier would score 50% accuracy.

PCA is descriptive and uses all six standardized observations. Random forest importance averages impurity reductions across the training folds. Neither establishes causality. With fewer training samples than predictors, rankings and apparent separation may change substantially with another seed. The folds share training data. Scores address repeated simulations of these two known molecules and cannot establish identification of unseen chemicals.

To extend this work, predefine a larger blinded set, vary initial conformations and box size, check longer trajectories in independent blocks, compare water models and reserve entire molecules for external validation.
