"""Recompute descriptors only after validating a completed run."""

import hashlib
import json
import sys
from pathlib import Path

import mdtraj as md
import numpy as np
import pandas as pd
from export_metadata import validate_export
from extract_features import extract_features_from_trajectory


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(d):
    d = Path(d)
    meta = d / "provenance.json"
    p = json.loads(meta.read_text())
    cfg = json.loads(
        Path(__file__).with_name("simulation_config.json").read_text(encoding="utf8")
    )
    preset = cfg["presets"][d.parent.name]
    m = d.parent.parent.name
    require(
        p["status"] == "completed"
        and p["molecule_id"] == m
        and p["preset"] == d.parent.name
        and d.name == f"seed_{p['seed']}"
        and p["seed"] in preset["replicate_seeds"]
        and p["preset_parameters"] == preset
        and p["scientific_parameters"] == cfg["scientific_parameters"],
        "Identity or protocol mismatch",
    )
    require(
        len(p["charges_e"]) == 12
        and abs(sum(p["charges_e"])) < 1e-3
        and p["energy_pre_min_kj_mol"] > p["energy_post_min_kj_mol"]
        and p["solvated_water_molecules"] > 0
        and p["openmm_platform_selected"] == "CUDA",
        "Invalid setup",
    )
    states = pd.read_csv(d / "md_state.csv")
    expected = (
        preset["nvt_steps"]
        + preset["npt_steps"]
        + np.arange(
            preset["state_report_interval"],
            preset["production_steps"] + 1,
            preset["state_report_interval"],
        )
    )
    require(
        np.array_equal(states.iloc[:, 0], expected)
        and np.isfinite(states.values).all()
        and np.allclose(states.iloc[:, 1], expected * cfg["scientific_parameters"]["timestep_fs"] / 1000,
                        rtol=0, atol=1e-6),
        "Invalid state history",
    )
    tr, top = d / "production.dcd", d / "equilibrated.pdb"
    t = md.load(str(tr), top=str(top))
    require(
        len(t) == preset["production_steps"] // preset["dcd_report_interval"]
        and t.n_atoms == p["total_atoms"] == 12 + 3 * p["solvated_water_molecules"]
        and np.isfinite(t.xyz).all()
        and np.isfinite(t.unitcell_lengths).all()
        and (t.unitcell_lengths > 2).all(),
        "Invalid trajectory",
    )
    validate_export(d, t, states, p)
    del t
    features = extract_features_from_trajectory(m, tr, top, meta, output_dir=d)
    json.dumps(features, allow_nan=False)
    summary = features["summary"]
    require(
        summary["hbonds_donor"] > 0
        and summary["hbonds_acceptor"] > 0
        and abs(summary["dipole_cos_theta_shell1"]) <= 1
        and -3 <= summary["tetrahedral_order_q_shell1"] <= 1,
        "Invalid hydration features",
    )
    hashes = {}
    for file in [
        tr,
        top,
        meta,
        d / "md_state.csv",
        d / "final.pdb",
        d / f"{m}_features.json",
        d / f"{m}_rdf.csv",
    ]:
        with file.open("rb") as f:
            hashes[file.name] = hashlib.file_digest(f, "sha256").hexdigest()
    (d / "verified.json").write_text(json.dumps(hashes, indent=2))
    print(m, p["seed"], summary["n_frames"], hashes[tr.name], flush=True)


if __name__ == "__main__":
    for directory in sys.argv[1:]:
        verify(directory)
