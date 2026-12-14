# Integrate validated hydration and grouped ML results across eight lab pages

**Suggested base** `verification/production` at `818382a`

**Local head** `feature/person2-software-completion`

## Summary

- Link comparison requests to the selected molecule pair. Share one validated benchmark response across the app. Render measured hydration values, units, seed means and trajectory details.
- Verify the production CSV and JSON together. Check protocol, unique trajectory hashes, radial distribution traces, summary statistics and the grouped model replay. Isolate invalid ML results from valid hydration records.
- Add a Results & Provenance page with all 16 descriptors, run values, uncertainty, differences and SHA-256 references. Add responsive tables, clearer retry states and 3D style switching without refetching coordinates.
- Document the release schema and import procedure. Add Python, Node and Chrome coverage with a screenshot option.

## Verification

- [x] 68 Python tests and 22 subtests passed, including 47 publication and validation tests.
- [x] 17 frontend tests, no-emit TypeScript check and Vite production build passed.
- [x] All eight routes tested at 1440 × 960 and 390 × 844 in headless Chrome. WebGL changes, control interactions, navigation, reload and failure recovery passed.
- [x] Rebuilt the compact publication in staging. The CSV was byte-identical, the JSON matched and 42 local manifest checks passed.
- [x] Production files and raw simulation outputs are unchanged.

## Review notes

The source includes the compact publication. Use the separate evidence package for screenshots and test logs. The supplied smoke archive was excluded. The models cover six trajectories for two isomers, so scores are exploratory. Review the existing 3Dmol build warnings and Starlette test-client deprecation before upgrading dependencies. No new registry downloads were needed.

Please review [the data contract](FEATURE_CSV_SCHEMA.md), [browser results](ROUTE_TEST_REPORT.md) and [integration report](INTEGRATION_TEST_REPORT.md). Roll back application code and build together if necessary. There is no database migration.
