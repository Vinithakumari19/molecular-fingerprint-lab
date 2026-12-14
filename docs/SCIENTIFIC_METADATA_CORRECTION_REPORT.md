# Molecular Fingerprint Lab · Scientific metadata correction report

14 December 2026 · `feature/person2-software-completion` · export fix `26ab04b` · Results wording `e9de173`

## Decision

Keep the original six production runs and publication intact. Use the separate corrected copies when a reader needs the terminal DCD step or the final snapshot cell. **No molecular dynamics, descriptor extraction or publication rebuild was needed.** The measured duration remains 3 ns per run and 18 ns in aggregate. The calculated results are unchanged.

The originals live under `simulation/outputs/<isomer>/research_production/seed_<seed>/`. The derivatives use the same relative paths under the root of `Person-2-Corrected-Trajectories.zip`. Extract to a new folder. Never overlay them on the original evidence or use their hashes in the published CSV. The separately supplied ZIP labelled Raw_MD_18ns contains two seed-42 smoke tests and contributed no production data.

## Which fields changed

Every `production.dcd` below had NSTEP **3,125,500** and now has **1,675,000** in its archival copy. For each `final.pdb`, the table gives a single side because a = b = c and all three angles are 90°. The middle column gives the checkpoint cell also observed in the last DCD frame. The PDB is limited to 0.001 Å.

| Isomer | Seed | Original PDB (Å) | Checkpoint and DCD side (nm) | Corrected PDB (Å) |
|---|---:|---:|---:|---:|
| 1-propanol | 101 | 33.382 | 3.296844026 | 32.968 |
| 1-propanol | 202 | 33.382 | 3.313805923 | 33.138 |
| 1-propanol | 303 | 33.382 | 3.320131837 | 33.201 |
| 2-propanol | 101 | 33.712 | 3.322768360 | 33.228 |
| 2-propanol | 202 | 33.712 | 3.331323437 | 33.313 |
| 2-propanol | 303 | 33.712 | 3.347390097 | 33.474 |

### DCD terminal step · minor for this analysis

The original runner reopened [OpenMM 8.2 DCDReporter](https://github.com/openmm/openmm/blob/8.2.0/wrappers/python/openmm/app/dcdreporter.py) every 50,000 steps. The reopened [DCDFile](https://github.com/openmm/openmm/blob/8.2.0/wrappers/python/openmm/app/dcdfile.py) used the current chunk's first reported step and the cumulative frame count. The final chunk wrote 1,625,500 + 3,000 × 500 = 3,125,500. The overstatement of 1,450,500 steps can mislead a reader that trusts NSTEP.

This archive defines NSTEP as the **last saved integration step**. ISTART is the first saved step and NSAVC is the sampling stride. For a nonempty trajectory the last sample has index NSET − 1. With this convention, 175,500 + (3,000 − 1) × 500 = 1,675,000. The state log and last checkpoint independently give that exact step. Only the signed little-endian 32-bit field at zero-based bytes 20–23 was replaced. This is a documented convention for these OpenMM files. Other DCD writers can use different conventions.

Equilibration used 175,000 steps (350 ps). Samples were saved from 351 to 3,350 ps, every 500 steps (1 ps). The 2,999 ps between first and last samples excludes the first reporting interval. Production lasted (1,675,000 − 175,000) × 2 fs = 3 ns. Six runs give 18 ns of aggregate production. They do not form one continuous 18 ns time series.

### Final PDB box · major for independent snapshot reuse

The barostat updated the context while the original topology retained its initial cell. [PDBFile](https://github.com/openmm/openmm/blob/8.2.0/wrappers/python/openmm/app/pdbfile.py) took CRYST1 from that topology. Using that stale box for a standalone periodic calculation could change distances or density. The analysis used each trajectory frame's own cell.

Only columns 7–33 of the single CRYST1 record changed. The final checkpoint vectors, final DCD cell and `final_box_nm` agree to within 10⁻¹² nm. Conversion to Å and PDB rounding account for the last digit. All other bytes, including atom identifiers, XYZ fields, bonds and record order, are identical. MDTraj also returned equal topology and coordinates.

**Equilibrated PDBs are topology references only.** The exact cell at step 175,000 cannot be established from the available artifacts. The first saved frame is 500 steps later. Neither that cell nor the final one was substituted. The six included copies are byte-identical to the originals. Use the matching DCD cells for periodic geometry. A PDB is insufficient to restart a simulation.

## Independent checks and what stayed fixed

| Check | Result |
|---|---|
| Preservation | Identical before and after inventory of 265 files, including all 180 checkpoints. All 42 original manifest entries verified. Each original DCD hash still identifies the same CSV and JSON record. |
| Binary records | Both streams ended after exactly 3,000 frames per run. All 18,000 XYZ records and 18,000 cell records matched byte for byte. Headers matched outside the specified four bytes. Stride, first step, 2 fs timestep and atom counts were preserved. |
| Independent readers | A record-level decoder and MDTraj 1.11.1 read both sets. MDTraj also reloaded each corrected DCD with the original topology. All state times, cubic cells, volumes and final PDB lengths passed the new production checks. |
| Checkpoint evidence | Parsed the saved OpenMM CUDA checkpoint layout, checked atom order, steps, times and cells at all 30 boundaries per run. Maximum coordinate difference after minimum-image wrapping was below 1.91 × 10⁻⁷ nm. Maximum absolute difference between DCD-derived and logged volumes was below 2.14 × 10⁻¹⁴ nm³. |
| Hydration | 96/96 stored descriptor values match across per-run JSON, CSV and benchmark. All 3,600 seed-level RDF ordinates match. Water coordination, shell counts, hydrogen-bond geometry, counts and correlation calculations use unchanged positions, per-frame cells, topology and sample spacing. |
| Website | All 14,400 plotted points were checked against the publication across three routes, three sites, four seed selections, two isomers and 200 bins. Maximum error was below 0.0005 CSS pixels. All six PCA points and the descriptor tables passed. |
| ML | All 42 classifier inputs were retained. PCA coordinates and variance agree with the independent replay within 10⁻¹². Each of logistic regression, random forest and linear SVM retained predictions [0, 0, 0, 1, 1, 1], matrix [[3, 0], [0, 3]], accuracy 1.000 and macro F1 1.000 in publication order. |

The prior audit independently recomputed hydration and model results. This release verified those records against the same input hashes and checked exact preservation of calculation inputs and published outputs. Small floating-point differences in the earlier independent implementation are documented in the audit. They are distinct from the zero change to stored scientific values here. Application tests and API validation exercise the normal in-memory grouped replay. No new fitted model or result file was published.

## Prevention and scope

The writer now checks the closed DCD against the current step and normalizes NSTEP after each completed chunk, before saving the restart header. It synchronizes topology vectors with the matching state before both PDB exports, records both boxes and preserves the original equilibration snapshot on resume. A legacy resume marker lacking that information is rejected. The verifier checks the header, frame count, log times, per-frame cubic cells and volumes, final vectors and both PDBs before extraction.

Seven regression cases passed, including actual OpenMM 8.2.0 reporter append and PDB writes with supplied positions, followed by MDTraj reads. No integrator was stepped. The real archived data passed production checks separately. The stricter new-run verifier intentionally requires an observed equilibration cell that legacy runs lack. No end-to-end GPU rerun or restart was performed.

## Evidence and reuse

- `Scientific-metadata-hash-map.csv` and the archive's `hash-map.csv` pair all 12 original and corrected SHA-256 digests with the exact field values. The topology hashes and separate coordinate and cell hashes are in `validation.json`.
- `Corrected-archive-SHA256SUMS.txt` mirrors the archive's internal checksum list. The ZIP SHA-256 is `fb8115714e81ac61604ed2dba9f655f5ff3bfb41ee4f7de012c2f356bc8b5ee8`.
- `Person-2-Evidence.zip` contains the original inventory, validation scripts, test logs, screenshots and the prior independent evidence. See the [OpenMM checkpoint implementation](https://github.com/openmm/openmm/blob/8.2.0/platforms/common/src/CommonKernels.cpp) for the version-specific layout. No raw trajectory or checkpoint is tracked by Git.

**Academic scope.** These data support an exploratory benchmark of two known propanol isomers under one protocol. Each isomer has three independent-seed replicas. Seven of 16 descriptors entered classification. All models used the same six held-out predictions across three paired seed folds. The reproducible 100% result provides no test of generalisation to unseen molecules. Simulation convergence has not been demonstrated and external experimental validation has not been performed. Include the audit and this correction record with any academic submission.
