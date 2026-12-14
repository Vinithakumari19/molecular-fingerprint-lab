# Verify the hydration benchmark, correct simulation exports and complete the eight-page lab

**Suggested base** `verification/production` at `818382a`

**Local head** `feature/person2-software-completion`

## Summary

- Link comparison requests to the selected molecule pair. Share one validated benchmark response across the app. Render measured hydration values, units, seed means and trajectory details.
- Verify the production CSV and JSON together. Check protocol, unique trajectory hashes, radial distribution traces, summary statistics and the grouped model replay. Isolate invalid ML results from valid hydration records.
- Add a Results & Provenance page with all 16 descriptors, run values, uncertainty, differences and SHA-256 references. Add responsive tables, clearer retry states and 3D style switching without refetching coordinates.
- Document the release schema and import procedure. Add Python, Node and Chrome coverage with a screenshot option.
- Preserve the Explorer viewer-first layout with independent list and detail scrolling. Clarify the experimental limits and original SHA-256 references on Results & Provenance.
- Normalize the terminal DCD step after every closed chunk. Synchronize both PDB exports to their state and validate timing and cells before extraction. See the [correction record](SCIENTIFIC_METADATA_CORRECTION_REPORT.md) for the separate 12-file erratum and the legacy equilibration limitation.

## Verification

- [x] 68 Python tests and 22 subtests passed, including 47 publication and validation tests.
- [x] 17 frontend tests, no-emit TypeScript check and Vite production build passed.
- [x] All eight routes tested at 1440 × 960 and 390 × 844 in headless Chrome. WebGL changes, control interactions, navigation, reload and failure recovery passed.
- [x] Verified 265 unchanged files and all 42 original manifest entries. Read both sets of 18,000 frames with MDTraj and checked all 180 checkpoint boundaries. Seven isolated export regression cases passed.
- [x] Verified independent scrolling and the viewer across seven window sizes, 96 published descriptor values and 14,400 plotted RDF points. Checked the existing PCA, predictions and evaluation against the independent audit.
- [x] Production files and raw simulation outputs are unchanged.

## Review notes

Six production trajectories cover two propanol isomers with three independent-seed replicas per isomer. Each trajectory spans 3 ns, giving 18 ns of aggregate production. Seven of 16 extracted hydration descriptors enter classification. Each classifier achieved a reproducible but exploratory 100% accuracy on the same six held-out runs across three seed-pair folds. Generalisation to unseen molecules and simulation convergence have not been demonstrated. There has been no external experimental validation.

The source includes the compact publication. Keep original manifests and published hashes together. The external trajectory ZIP contains derivative copies for reuse. The supplied smoke archive was excluded. New exports require both recorded PDB cells.

Use the evidence package for screenshots and test logs. Review the existing 3Dmol build warnings and Starlette test-client deprecation before upgrading dependencies.

Please review [the data contract](FEATURE_CSV_SCHEMA.md), [browser results](ROUTE_TEST_REPORT.md) and [integration report](INTEGRATION_TEST_REPORT.md). Roll back application code and build together if necessary. There is no database migration.
