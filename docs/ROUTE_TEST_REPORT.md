# Browser verification · 14 December 2026

**Passed all eight pages at both sizes.** Tested the built React SPA in headless Google Chrome 158.0.8127.109 using the Python Playwright 1.66.0 driver. The desktop viewport was 1440 × 960 and the phone-sized viewport was 390 × 844 CSS pixels. The PNGs are full-page captures. The phone test uses Chrome viewport resizing. It does not emulate a physical phone or mobile Safari.

The baseline had seven named pages. Its wildcard redirects to home. The new `/results` page is the eighth distinct destination. The redirect was checked separately.

| URL | Page | Desktop / mobile | Additional checks |
|---|---|---|---|
| `/` | Landing & Vision | PASS / PASS | Dashboard, registry and isomer buttons, menu open and close |
| `/dashboard` | Research Dashboard | PASS / PASS | API refresh, two RDF lines to one, sugar category link |
| `/molecules` | Molecule Explorer | PASS / PASS | Category and formula search, empty filter and reset, propanol SDF, glucose conformer, copy callback, viewer controls |
| `/simulations` | Simulation Workspace | PASS / PASS | Opened all six provenance records and checked their digests. Changed solute, model, temperature, padding and duration. Negative duration warned. Execution stayed disabled |
| `/hydration` | Hydration Analysis | PASS / PASS | Both molecules, all seeds, all three site choices, means, hover readout in Å, missing methanol data and reset |
| `/compare` | Molecular Comparison | PASS / PASS | Three presets, zero through three selections, glucose/fructose query, pair status, seed and site changes |
| `/results` | Results & Provenance | PASS / PASS | All 16 descriptors, numeric run values, expanded SHA-256, links to analysis and ML |
| `/ml-lab` | Machine Learning Lab | PASS / PASS | Three confusion tables, all six predictions per model and PCA tooltip with seed |

The harness navigated via the sidebar, reloaded each deep link and checked the heading, API responses, content, chart or viewer readiness and document width. It also checked table widths. All pages requested health, catalogue, categories and the shared publication. Explorer requested a structure. Comparison requested the active pair. Detailed controls were exercised on desktop, with a further seed and molecule change on the narrow layout.

## Final Explorer and provenance checks

Chrome checked 1366 × 768, 390 × 844, 1440 × 960, 1024 × 680, 1280 × 580, 320 × 660 and 768 × 1024 layouts. At 1366 × 768 the list scrolled 330 px while the details stayed at zero. Scrolling the details 271 px left the list at 330 px and the page at zero. Selecting another molecule returned the details to the viewer. The narrow layout retained the stacked viewer and bounded list. All 13 structures rendered.

The updated Results & Provenance text identifies the six trajectories, seven classifier features, six held-out predictions, limitations and archival changes. The submitted evidence includes the captured route text. All 96 displayed descriptor values, six PCA points, three model tables and 14,400 plotted RDF points passed the independent checks. See `logs/scroll.log`, `logs/display.log` and `checks/route-results.txt`.

## Viewer and diagnostics

Chrome used software WebGL for headless testing. A drag, a wheel event and a switch to space filling each changed the captured canvas pixels. Returning to ball and stick avoided a second structure request. The clipboard callback used an in-page stub to preserve the workstation clipboard. External PubChem navigation was outside the local suite.

The final healthy flow had zero console errors, zero page exceptions and no unexpected HTTP failures. Failure injection produced seven expected resource-load errors and zero uncaught page exceptions. See [integration results](INTEGRATION_TEST_REPORT.md).

## Reproduce

Build the frontend first. Run from the repository root in PowerShell.

```powershell
$env:PLAYWRIGHT_PYTHON_PATH = (Resolve-Path '..\..\work\packages').Path
.\.venv\Scripts\python.exe -m qa.browser --suite all --screenshots .qa/screenshots
```

The environment variable points to this workstation's existing Playwright installation. Omit it if Playwright is installed in the project environment. The harness starts FastAPI plus static assets on an ephemeral loopback port and shuts them down at the end. Use `--suite routes`, `--suite actions` or `--suite errors` for smaller runs. The healthy tests require a validated publication.

Screenshots are in the accompanying evidence archive under `screenshots/desktop/` and `screenshots/mobile/`. Both folders contain `home.png`, `dashboard.png`, `molecules.png`, `simulations.png`, `hydration.png`, `compare.png`, `results.png` and `ml-lab.png`. The separate `explorer/` folder includes the before and after views and scrolling examples.
