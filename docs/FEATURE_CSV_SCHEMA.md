# Feature CSV contract for Person 1

The application reads `data/hydration_features.csv` and the matching `data/benchmark.json`. The unit of observation is **one completed production trajectory**. Submit six rows, one for each of the two solutes at each of three seeds. Keep each trajectory intact. Do not split time frames into separate examples.

## Which hash belongs in the CSV

The schema and all existing values are unchanged. The six published rows retain their **original** production DCD digests from `verified.json`. The [correction report](SCIENTIFIC_METADATA_CORRECTION_REPORT.md) documents a separate archive with corrected DCD terminal steps and final PDB cells. Join `Scientific-metadata-hash-map.csv` by original digest and relative path to find the corresponding archival copy. Keep these 12 derivative digests out of the existing release and validate `--raw` against the original folders.

All 16 descriptors are reported. The seven classifier inputs are `water_count`, `hydrogen_bonds`, `rdf_peak`, `rdf_peak_r_angstrom`, `hbond_residence_ps`, `dipole_cos_theta_shell1` and `tetrahedral_order_q_shell1`. Seed is used only to group evaluation folds. Neither the terminal step nor a PDB box enters this matrix.

## Exact header

UTF-8 (a leading BOM is accepted), comma delimiter, decimal point, one header, standard CSV quoting. All 22 columns are required in this order. There are no optional columns in the release file. Row order is flexible. The publisher emits molecule then seed order.

```csv
molecule_id,seed,preset,source,status,provenance,water_count,hydrogen_bonds,rdf_peak,rdf_peak_r_angstrom,hbond_residence_ps,dipole_cos_theta_shell1,tetrahedral_order_q_shell1,shell1_polar_waters,shell1_nonpolar_waters,shell2_waters,rdf_carbon_peak,hbonds_donor,hbonds_acceptor,water_count_std,hbonds_std,rdf_min1_r_angstrom
```

| Field | Type | Required value |
|---|---|---|
| molecule_id | string | `1-propanol` or `2-propanol` as registered in the catalogue |
| seed | integer | 101, 202 or 303, identical to the run's integer `replicate_id` and provenance seed |
| preset | string | `research_production` |
| source | string | `simulation` |
| status | string | `verified` after successful verification. The raw provenance status is `completed`. |
| provenance | string | `sha256:` followed by the 64 lowercase hex digits of that run's `production.dcd` digest from `verified.json` |

Each molecule and seed combination occurs exactly once. The six trajectory hashes must be distinct. The same seed across isomers defines one held-out group. Never substitute seed 42, smoke runs or synthetic examples.

## Features

All feature fields are finite real numbers. Retain full precision from the extractor. Mean counts can be fractional. The seven rows marked Yes are the sole model inputs, in the listed order.

| Field | Units | ML | Definition |
|---|---|---|---|
| water_count | waters per frame | Yes | Mean unique first-shell water count |
| hydrogen_bonds | bonds per frame | Yes | Mean total solute–water hydrogen-bond triplets |
| rdf_peak | dimensionless | Yes | Maximum alcohol O–water O radial distribution g(r) |
| rdf_peak_r_angstrom | Å | Yes | Bin centre at that maximum |
| hbond_residence_ps | ps | Yes | Trapezoidal integral of intermittent H-bond autocorrelation, lags 0–50 ps |
| dipole_cos_theta_shell1 | dimensionless | Yes | Mean cosine between water O → hydrogen midpoint and nearest solute heavy atom → water O, over first-shell observations. Range −1 to 1 |
| tetrahedral_order_q_shell1 | dimensionless | Yes | Mean local tetrahedral order over first-shell observations. Range −3 to 1 |
| shell1_polar_waters | waters per frame | No | Mean first-shell waters within 0.35 nm of a polar site (alcohol O here) |
| shell1_nonpolar_waters | waters per frame | No | Mean remaining first-shell waters after removing polar contacts |
| shell2_waters | waters per frame | No | Mean waters with nearest solute heavy atom farther than 0.35 nm and at most 0.55 nm away |
| rdf_carbon_peak | dimensionless | No | Maximum solute carbon–water O g(r) |
| hbonds_donor | bonds per frame | No | Mean bonds donated by the solute |
| hbonds_acceptor | bonds per frame | No | Mean bonds accepted by the solute |
| water_count_std | waters | No | Population SD of first-shell counts over frames, ddof 0 |
| hbonds_std | bonds | No | Population SD of total H-bond counts over frames, ddof 0 |
| rdf_min1_r_angstrom | Å | No | Centre of the lowest O–O bin in the 40-bin window beginning at the peak, truncated at the grid end |

Distances use periodic minimum images. First-shell membership uses water oxygen within 0.35 nm of any solute heavy atom and counts each water once. H bonds require donor–acceptor distance ≤0.35 nm and D–H–A angle ≥150°. The intermittent correlation averages h(t)h(t+lag) over triplets and time origins, divided by mean occupancy. Reformation is allowed. The trajectory spacing is 1 ps. For q use the four nearest other water oxygens and compute 1 − (3/8) Σ(cos ψ + 1/3)² over the six neighbour pairs.

Except the cosine and q, values must be nonnegative. Peak and minimum distances satisfy 0 < peak ≤ minimum ≤ 10 Å. First-shell components must sum to water_count. Donor and acceptor components must sum to hydrogen_bonds. The validator uses absolute tolerance 1e−8 and relative tolerance 1e−9 on those sums. The UI reports the sample SD across three seed-level values (ddof 1), and SE = SD / √3, separately from within-run variation.

## Missing values and release checks

A measured zero is valid where physically allowed. Blank, NA, NaN, infinity, missing rows and incomplete measurements cannot enter the release. Do not fill gaps with zero. The extractor can emit fallback zero values for unavailable measurements. Check the underlying trajectories before marking runs verified. Keep failed or pending runs outside the release. The older nine-column comparison format still supports development fixtures, including blanks for failed or unrun observations. It cannot supply the production dashboard or ML evaluation.

The run folder is `simulation/outputs/<molecule_id>/research_production/seed_<seed>/`. Keep the following files with each run.

- `verified.json` with hashes for `production.dcd`, `equilibrated.pdb`, `final.pdb`, `md_state.csv`, `provenance.json`, `<molecule_id>_features.json` and `<molecule_id>_rdf.csv`.
- Include the run's `<molecule_id>_summary.csv` for review if available. Keep machine settings, temperature, water model, charge model and paths in provenance. No extra columns belong in the release CSV.
- Both feature and provenance JSON must mark production true. Each run uses the protocol in `simulation/simulation_config.json`, 1,500,000 production steps at 2 fs and one frame every 500 steps, yielding 3,000 frames. For new runs, `simulation/verify.py` checks timing and both state-specific PDB cells before extracting features. The original runs predate the equilibration box field.
- Each RDF file has 200 bins centred at 0.025 to 9.975 Å in 0.05 Å increments. Its columns are `r_angstrom,g_polar_oxygen,g_nonpolar_carbon,g_heavy_total`. The three g(r) values are dimensionless and nonnegative. The scalar CSV alone cannot reconstruct curves.

## Validate and import on Windows

Start in the project root. The first command checks only the CSV. The second checks the JSON against it, checks the protocol and traces, recomputes summary statistics and replays the three grouped models. The third also verifies seven hashes per run and matches the full records to the raw folders.

```powershell
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv --benchmark data/benchmark.json
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv --benchmark data/benchmark.json --raw simulation/outputs
```

To inspect a new delivery, point the commands at the candidate location first. With six already verified run folders, build into an ignored staging directory and test there.

```powershell
.\.venv\Scripts\python.exe -m ml.evaluate simulation/outputs .qa/stage
.\.venv\Scripts\python.exe -m backend.validate_csv .qa/stage/hydration_features.csv --benchmark .qa/stage/benchmark.json --raw simulation/outputs
```

Exit code 0 means the requested checks passed. A hash match establishes consistency with the supplied manifest, not independent authorship or a new trajectory analysis. Confirm who supplied the manifests. After review, replace the CSV and JSON together while the service is stopped, keep a rollback copy and restart. Do not commit raw outputs. The two file replacements are individually atomic, not a single filesystem transaction.

The authoritative implementation is in [schema.py](../backend/schema.py), [publication.py](../backend/publication.py), [extract_features.py](../simulation/extract_features.py) and [evaluate.py](../ml/evaluate.py).
