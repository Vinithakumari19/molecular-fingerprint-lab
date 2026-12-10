# Hydration data

The previous CSV contained only its header. The new CSV starts with a schema
header and no result rows. Each row represents one molecule, preset, source
and seed. Keep the header in the order shown in hydration_features.csv.

| Column | Definition |
| --- | --- |
| molecule_id | Exact ID from molecules.json |
| seed | Positive integer random seed from run provenance |
| preset | Simulation preset identifier from simulation_config.json |
| source | simulation for a simulation run, or sample for illustrative data |
| status | not_run, failed, completed, or verified |
| provenance | Reference to the run provenance and review record |
| water_count | Mean water molecules per analyzed frame in the first shell (count, cutoff 0.35 nm under the current configuration) |
| hydrogen_bonds | Mean solute-water hydrogen bonds per analyzed frame (count, donor-acceptor cutoff 0.35 nm and D-H-A minimum angle 150 degrees) |
| rdf_peak | Height of the first polar-site water-oxygen radial distribution peak (dimensionless) |

Leave uncalculated features blank. Store zero only when the calculation
actually produced zero. Leave all features blank for not_run or failed rows.
A completed row can contain partial features. A verified row requires all
three features, a provenance reference, and simulation as its source.

To import results, map the extraction output's replicate_id to seed and use
the registry ID for molecule_id. Check the original run provenance for the
preset, seed and completed status. Verify production provenance and each
feature against the extraction outputs before setting status to verified.
In particular, check the RDF summary for a missing peak. The current
extractor can export a missing peak as zero in its flat features output.
Leave that field blank and keep the row completed. The API validates the
CSV structure and consumes the verification recorded by the curator.

Replace the CSV atomically after validation, for example by preparing a
temporary file beside it and renaming it into place. The API loads it on
each comparison request. Comparisons use only verified simulation rows for
all seeds declared by the research_production preset (currently 101, 202
and 303), with an equally weighted mean for each feature. Smoke tests,
samples, failed runs and incomplete seed sets cannot produce comparisons.
