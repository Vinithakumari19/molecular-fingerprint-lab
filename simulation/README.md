# Reproducing the simulation

Use a free NVIDIA GPU runtime on Linux x86-64. The actual run used Colab T4 with driver 580.82.07. The PyTorch CUDA 13 check was only a connectivity check. OpenMM ran in a different isolated CUDA 12 environment. The original CondaColab and Pixi routes are unnecessary. The recommended-platform string in the original input JSON remains for input hash compatibility. The lock and this guide supersede that label.

## Notebook

Upload the project so /content/lab/simulation exists. Open molecular_fingerprint_benchmark.ipynb on Colab. Select a free GPU, run setup and both smoke tests before the production cell. Download the ZIP for each validated run. The notebook invokes the same CLI as the bridge. Colab scratch storage is temporary. Save an in-progress directory externally before releasing a runtime.

## Command line

From the repository root with micromamba installed, use a new environment.

```sh
micromamba create -y -n mfl -f simulation/conda-linux-64.lock
micromamba activate mfl
nvidia-smi
set -e
for m in 1-propanol 2-propanol; do
  python simulation/run_simulation.py --platform CUDA --molecule "$m" --preset smoke_test --seed 42
  python simulation/verify.py "simulation/outputs/$m/smoke_test/seed_42"
done
for s in 101 202 303; do
  for m in 1-propanol 2-propanol; do
    python simulation/run_simulation.py --platform CUDA --molecule "$m" --preset research_production --seed "$s"
    python simulation/verify.py "simulation/outputs/$m/research_production/seed_$s"
  done
done
```

Run these shell loops only on Linux. The Python programs themselves accept explicit paths. For fresh independent reruns choose a new --output-dir and pass the new directory to verification. Confirm the lock file has 317 package URLs. The original solve used conda-forge, Python 3.11, OpenMM 8.2, openff-toolkit 0.16.5, openff-interchange 0.3.29, openff-forcefields 2026.01.0, AmberTools 26.0, MDTraj 1.11.1, RDKit 2026.09.3 and NumPy 1.26.4.

## Restart example

Restore the complete seed directory including production.dcd, md_state.csv, equilibrated.pdb, resume.json and the checkpoint referenced by that marker. Preserve original inputs and line endings. From the root run the exact same command, for example

```sh
python simulation/run_simulation.py --platform CUDA --molecule 1-propanol --preset research_production --seed 101
python simulation/verify.py simulation/outputs/1-propanol/research_production/seed_101
```

The runner rebuilds the system, repeats initialization and equilibration, then loads the saved production context. Each 50,000 steps (100 ps) a marker records the committed file lengths, DCD header and checkpoint. A restart trims uncommitted output and appends only the remaining steps. Completed runs with matching input hashes are skipped. Verify them again. Keep the original files if a checkpoint is incompatible. OpenMM binary checkpoints need a compatible system, software and GPU. Incompatible checkpoints require a fresh seed directory and a complete rerun. A lost VM cannot be restored from files that existed only in its scratch storage.

The production preset is 3 ns per seed plus 0.35 ns equilibration. See [methods](../docs/METHODS.md) for the full protocol.
