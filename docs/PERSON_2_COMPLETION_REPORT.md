# Person 2 software completion

**Completed locally on 14 December 2026.** The feature branch is `feature/person2-software-completion`, based on `818382a` on `verification/production`. The baseline branch and the existing unidentified untracked file were preserved. No remote branch was modified. The branch is ready for review.

| Assignment | Status | Evidence |
|---|---|---|
| 1 · Hydration charts and API | COMPLETED | Live pair requests, CSV and JSON agreement, 16 labelled descriptors, per-seed and mean RDFs. Tested 18 molecule, seed and site combinations, hover and unavailable selections |
| 2 · ML integration | COMPLETED | Server verifies the report against grouped replay. UI shows calculated scores, confusion counts, predictions, PCA and training-fold importance. Missing or invalid reports are isolated |
| 3 · Eight browser routes | COMPLETED | Added `/results` as the eighth page because the baseline had seven pages and one redirect. Chrome navigation, reload, rendering and layout passed at two sizes with 16 full-page captures. Verified WebGL controls by pixel changes |
| 4 · Empty, loading and error handling | COMPLETED | API outage, HTTP errors, CSV faults, absent or malformed reports, invalid selection, short curves, real timeout and retries tested |
| 5 · Final CSV and Person 1 handoff | COMPLETED | Shared 22-column production schema, validator, CLI, staged import and copy-ready message. No message sent |
| 6 · Local Git change set | COMPLETED | Reviewed scoped commits, ignore rules and diff. PR text and a portable Git bundle prepared. Push and merge remain outside this assignment |

## What to review

- [Run the application and tests](../README.md)
- [Feature definitions, validation and import](FEATURE_CSV_SCHEMA.md)
- [Message to Person 1](PERSON_1_HANDOFF.md)
- [Route evidence](ROUTE_TEST_REPORT.md) and [integration evidence](INTEGRATION_TEST_REPORT.md)
- [Draft pull request](PULL_REQUEST.md)

**Scientific scope.** The project already contained six production run folders distinct from the supplied seed-42 smoke archive. The final check validated all 42 file hashes against those local manifests and replayed the grouped evaluation. No trajectory was simulated or re-extracted. No measurements, model scores or existing release files were edited. The three models each classified six held-out trajectories correctly. This limited two-isomer experiment cannot establish performance on new species.

**Verification.** All 68 Python tests and 22 subtests, 17 frontend tests, TypeScript, production build, local proxy and Chrome suites passed. See the integration report for the 3Dmol build warnings, test-client deprecation and limitations of the browser checks.

## Start the application

Use two PowerShell terminals. Each block starts from the existing checkout. The default `python` resolves to Python 2.7 here, so use the explicit project interpreter.

**Backend**

```powershell
Set-Location -LiteralPath "$HOME\Documents\Codex\2026-12-13\continue-the-colab-gpu-verification-using\outputs\lab"
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

**Frontend**

```powershell
Set-Location -LiteralPath "$HOME\Documents\Codex\2026-12-13\continue-the-colab-gpu-verification-using\outputs\lab\frontend"
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open [the lab](http://127.0.0.1:5173/) or [the API health check](http://127.0.0.1:8000/health). Stop both processes with Ctrl+C in their respective terminals. These commands assume the existing dependencies on this workstation. On a new machine, provision a Python 3.12 environment from `requirements-tested.txt` and run `npm ci` in `frontend` with Node 22.6 or newer before starting. No GPU is required for the web app.

## Transfer and review

The deliverables include an incremental Git bundle for repositories with baseline `818382a`, a plain source archive for reviewers without Git history, a diff summary and a separate evidence package. Screenshots, logs, dependencies and raw trajectories remain outside the commits. The source archive intentionally omits machine-specific virtual environments, installed packages, evidence, raw data and the unidentified untracked file.

To inspect a bundle placed in the current directory, run these commands in a separate checkout containing the baseline. They verify the bundle and fetch into a local review branch without changing the checked-out files.

```powershell
git bundle verify .\Person-2.bundle
git fetch .\Person-2.bundle refs/heads/feature/person2-software-completion:refs/heads/review/person2
git diff --stat 818382a..review/person2
```

No remote credentials are required to inspect the bundle. Confirm team review and write access before any publication.
