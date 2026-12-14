# Integration results · 14 December 2026

## Execution evidence

Verified on Windows with PowerShell 7.7.0, Python 3.12.10 from the project virtual environment, Node 26.15.0 and npm 11.21.3. The application environment was unchanged. The metadata checks used isolated OpenMM 8.2.0 and MDTraj 1.11.1 packages. Logs are under `logs/` in the evidence ZIP. The two subset runs and development proxy check are retained from the earlier integration pass and labelled below. All full suites, the build and publication validation ran again after the changes.

| Check | Observed result | Log |
|---|---|---|
| All backend tests | 68 passed, 22 subtests passed, 1 deprecation warning, 17.55 s | backend-tests.log |
| Registry, hydration and production tests (earlier subset) | 21 passed plus 22 subtests | api.log |
| Publication, CSV, CLI, leakage and mutation tests (earlier subset) | 47 passed | publication.log |
| Frontend Node tests | 17 passed, 0 failed | frontend-tests.log |
| TypeScript | No-emit check passed. Build type check passed too | typescript.log |
| Vite 6.4.6 production build | 2,447 modules transformed, successful in 10.10 s | build.log |
| Chrome and Playwright | 8 routes × 2 viewports, interactions and fault injection passed | browser-all.log |
| Production evidence | All 6 records, 42 file digests, 200 RDF bins per run and grouped evaluation passed | validation.log |
| Vite development proxy (earlier check) | HTTP 200 from health, results, main module, benchmark and selected pair. Both ports closed | dev.log |
| Metadata regression | 7 cases passed including the OpenMM writer and MDTraj reader | metadata-tests.log |
| Scientific preservation | All six production copies verified against original logs and the earlier independent evidence | archive.log, unchanged.log, preservation.log |
| Browser measurements | Seven Explorer sizes, 96 displayed descriptor values and 14,400 RDF points passed | scroll.log, surfaces.log, display.log |

The two backend subsets partition the 68 tests. The 22 subtests are reported separately. No web application dependency installation was needed. The initial build found one unused import. It was removed and the build reran successfully. An early local startup probe checked the Windows launcher before the listener had exited. The final probe waited for readiness and shutdown and confirmed both listeners closed.

## Failure behaviour

| Scenario | Expected and observed |
|---|---|
| Backend connection refused | Registry alert, retry and recovery. No stale curves |
| Comparison HTTP 500 or malformed success | Actionable error and no pair chart. A successful retry restored the pair |
| Coordinate HTTP 503 | Viewer reported unavailability while the registry stayed usable |
| Missing publication | Empty production state with retry |
| Missing CSV with JSON present | HTTP 503 and explicit missing-file message |
| Malformed CSV | HTTP 503 for benchmark and controlled comparison error. Duplicate identity, missing runs, reused hashes, protocol mismatches and invalid numbers rejected |
| Missing report inside valid JSON | `ml_status=missing`, no scores, hydration usable |
| Corrupt evaluation | `ml_status=invalid`, report withheld, valid hydration still available. Checked predictions, labels, accuracy, macro F1, matrix, PCA and importance |
| Unknown selection | API 404 for unknown pair member, 422 for duplicate pair. Empty search and invalid category reset. Unmeasured solute hides curves |
| Too few points or invalid JSON | Browser withheld the chart and showed a retry action. Server also rejected shortened or damaged traces |
| Slow or stalled response | Loading indicator persisted during a delayed response. A real 15-second deadline surfaced a timeout. Retry restored live results |

Temporary file fixtures and request interception isolated failures from the project data. The normal route run used real FastAPI responses. The separate Vite probe checked the development proxy on ports 5173 and 8000.

## Publication and leakage audit

The release inputs were the repository's existing `simulation/outputs/<molecule>/research_production/seed_<seed>` folders. These contain three seeds per isomer, 101, 202 and 303. The separate supplied archive contains only seed 42 with production false. It was excluded from publication and evaluation.

The verifier checked seven SHA-256 values per run, protocol, positive production flags, identity, frame count, RDFs and agreement with the compact records. Rebuilding in `.qa/stage` yielded a byte-identical CSV and a matching parsed JSON object. These checks establish consistency with local manifests and the existing extraction. No molecular dynamics run or independent raw-coordinate feature extraction was undertaken.

The input matrix is six trajectories by seven measured features. IDs, seeds, hashes, run metadata and individual time frames are excluded. Each leave-one-seed-pair-out split fits scaling and the classifier on four runs and predicts the remaining two. Every run appears in exactly one test fold. Neither a seed nor a trajectory digest crosses a fold boundary. Random forest importance averages training fits. PCA uses all six runs only for visualization and never enters the models.

| Replayed model | Correct | Accuracy | Macro F1 | Confusion matrix |
|---|---:|---:|---:|---|
| Logistic regression | 6/6 | 1.000 | 1.000 | [[3, 0], [0, 3]] |
| Random forest | 6/6 | 1.000 | 1.000 | [[3, 0], [0, 3]] |
| Linear SVM | 6/6 | 1.000 | 1.000 | [[3, 0], [0, 3]] |

Rows are actual classes and columns are predictions, ordered 1-propanol then 2-propanol. These figures come from the verified stored evaluation and its replay. The same two molecular identities occur in training and test by design. No direct identifier or frame leakage was found. Six observations, possible protocol effects and no external cohort limit the conclusion to the tested pair. The scores do not estimate generalization to unseen compounds.

## Reproduction and caveats

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend/tests
.\.venv\Scripts\python.exe -m backend.validate_csv data/hydration_features.csv --benchmark data/benchmark.json --raw simulation/outputs
Push-Location frontend
npm.cmd test
.\node_modules\.bin\tsc.cmd --noEmit --incremental false --pretty false
npm.cmd run build
Pop-Location
$env:PLAYWRIGHT_PYTHON_PATH = (Resolve-Path '..\..\work\packages').Path
.\.venv\Scripts\python.exe -m qa.browser --suite all --screenshots .qa/screenshots
```

The raw validation command requires the separate run directories. Omit `--raw simulation/outputs` to check the compact publication alone. Use the pinned Python versions to reproduce numeric output. A model or PCA change outside the replay tolerance suppresses the evaluation until it is investigated.

FastAPI's test client emitted a Starlette warning about its httpx integration. Vite warned about `eval` in the installed 3Dmol library and its lazy-loaded 588.29 kB chunk (169.83 kB gzip). These warnings did not fail the build or browser tests. Review them before a dependency upgrade or a restrictive content security policy rollout.
