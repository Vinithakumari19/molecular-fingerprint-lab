# Message for Person 1

Hi Person 1,

I’ve connected the hydration and ML views to the lab’s validated production data. Please confirm whether the six existing propanol runs are the intended final set. If you have a newer set, please send the matching `data/hydration_features.csv` and `data/benchmark.json` together, along with a separate location for the verified raw folders and their SHA-256 manifests.

We need one full-precision row per completed trajectory for 1-propanol and 2-propanol, each with seeds 101, 202 and 303. Please use the exact 22-column header in [FEATURE_CSV_SCHEMA.md](FEATURE_CSV_SCHEMA.md). All fields are required. Use the production DCD digest as `sha256:<64 lowercase hex digits>`, with preset `research_production`, source `simulation` and status `verified`. Please keep missing runs out of the release and tell me which ones are outstanding.

Please include the 200-bin RDF trace, feature JSON, protocol provenance, verified manifest, DCD, equilibrated and final PDBs and state CSV for each run. The raw archive labelled 18 ns that came with the inspection contains only seed-42 smoke tests. Please keep it separate from the production delivery.

Please keep the six original production folders and their manifests intact. The published CSV and JSON still identify the originals. The separate `Person-2-Corrected-Trajectories.zip` fixes the DCD terminal step and final PDB cell for reuse. Match copies with `Scientific-metadata-hash-map.csv`. The included equilibrated PDBs supply topology only. Their exact equilibration cells are unknown. The [correction report](SCIENTIFIC_METADATA_CORRECTION_REPORT.md) explains the checks.

For the submission, please describe 18 ns as six separate 3 ns trajectories. Seven of the 16 descriptors fed the classifiers. Each model correctly assigned six held-out runs of the two known isomers. This is exploratory. We have no demonstration of convergence or unseen-molecule performance and no external experimental validation.

You can check the complete set from the Windows project root with the command below.

```powershell
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv --benchmark data/benchmark.json --raw simulation/outputs
```

Please flag any change to the protocol, seed list, units or feature definitions before we replace the current release. Thanks!
