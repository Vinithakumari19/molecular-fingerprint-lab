"""Mathematical unit tests for hydration feature extraction on controlled synthetic geometries."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import mdtraj as md
import numpy as np
import pytest

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from extract_features import (
    _build_water_triplets,
    _select_solute_and_water_indices,
    compute_hbond_survival_curves,
    compute_orientation_and_tetrahedrality,
    compute_rdfs,
    compute_shell_occupancy,
    compute_solute_water_hbonds,
    extract_features_from_trajectory,
)


def _build_synthetic_topology(n_waters: int) -> md.Topology:
    """Create a synthetic topology: 1 solute C-O-H (3 atoms) + n_waters TIP3P waters."""
    top = md.Topology()
    sol_chain = top.add_chain()
    sol_res = top.add_residue("MOL", sol_chain)
    c_atom = top.add_atom("C1", md.element.carbon, sol_res)
    o_atom = top.add_atom("O1", md.element.oxygen, sol_res)
    h_atom = top.add_atom("H1", md.element.hydrogen, sol_res)
    top.add_bond(c_atom, o_atom)
    top.add_bond(o_atom, h_atom)

    wat_chain = top.add_chain()
    for _ in range(n_waters):
        w_res = top.add_residue("HOH", wat_chain)
        ow = top.add_atom("O", md.element.oxygen, w_res)
        hw1 = top.add_atom("H1", md.element.hydrogen, w_res)
        hw2 = top.add_atom("H2", md.element.hydrogen, w_res)
        top.add_bond(ow, hw1)
        top.add_bond(ow, hw2)
    return top


def test_synthetic_shell_occupancy_and_hbonds_exact():
    # Synthetic 1-frame cubic 4.0 nm box
    # Solute at center (2.0, 2.0, 2.0): C at (1.85, 2.0, 2.0), O at (2.0, 2.0, 2.0), H at (2.10, 2.0, 2.0)
    # Water 0 (1st shell + solute donor H-bond): OW at (2.28, 2.0, 2.0), H1=(2.34, 2.05, 2.0), H2=(2.34, 1.95, 2.0) -> r(O...OW)=0.28 nm, angle=180 deg
    # Water 1 (1st shell + solute acceptor H-bond): OW at (2.0, 2.29, 2.0), H1=(2.0, 2.19, 2.0) [linear toward O], H2=(2.08, 2.34, 2.0)
    # Water 2,3,4 (2nd shell: d = 0.45 nm from solute O, >0.35 and <=0.55)
    # Water 5 (bulk: d = 1.20 nm)
    top = _build_synthetic_topology(n_waters=6)
    xyz = np.zeros((1, top.n_atoms, 3), dtype=float)
    xyz[0, 0] = [1.85, 2.0, 2.0]  # C
    xyz[0, 1] = [2.00, 2.0, 2.0]  # O
    xyz[0, 2] = [2.10, 2.0, 2.0]  # H

    # Water 0: OW=3, H1=4, H2=5
    xyz[0, 3] = [2.28, 2.00, 2.0]
    xyz[0, 4] = [2.34, 2.06, 2.0]
    xyz[0, 5] = [2.34, 1.94, 2.0]

    # Water 1: OW=6, H1=7, H2=8 (H1 points directly to solute O -> angle 180 deg, r_DA=0.29)
    xyz[0, 6] = [2.00, 2.29, 2.0]
    xyz[0, 7] = [2.00, 2.19, 2.0]
    xyz[0, 8] = [2.08, 2.34, 2.0]

    # Waters 2,3,4 in 2nd shell (0.45 nm from O, >0.35 from C)
    for k, pos in enumerate(([2.45, 2.0, 2.0], [2.0, 2.45, 2.0], [2.0, 1.55, 2.0])):
        base = 3 + 3 * (k + 2)
        xyz[0, base] = pos
        xyz[0, base + 1] = [pos[0] + 0.08, pos[1] + 0.05, pos[2]]
        xyz[0, base + 2] = [pos[0] + 0.08, pos[1] - 0.05, pos[2]]

    # Water 5 in bulk (1.20 nm away)
    base = 3 + 3 * 5
    xyz[0, base] = [3.20, 2.0, 2.0]
    xyz[0, base + 1] = [3.28, 2.05, 2.0]
    xyz[0, base + 2] = [3.28, 1.95, 2.0]

    traj = md.Trajectory(
        xyz=xyz,
        topology=top,
        unitcell_lengths=np.array([[4.0, 4.0, 4.0]]),
        unitcell_angles=np.array([[90.0, 90.0, 90.0]]),
    )
    selections = _select_solute_and_water_indices(traj)
    triplets = _build_water_triplets(traj)

    shell_metrics, _, shell1_mask = compute_shell_occupancy(md, traj, selections, 0.35, 0.55)
    assert shell_metrics["water_count"] == pytest.approx(2.0)
    assert shell_metrics["shell2_waters"] == pytest.approx(3.0)

    hb_metrics, _, _ = compute_solute_water_hbonds(
        md, traj, selections, triplets, da_cutoff_nm=0.35, min_angle_deg=150.0, max_lag_frames=5, dt_ps=1.0
    )
    assert hb_metrics["hbonds_donor"] == pytest.approx(1.0)
    assert hb_metrics["hbonds_acceptor"] == pytest.approx(1.0)
    assert hb_metrics["hydrogen_bonds"] == pytest.approx(2.0)
    # Single frame -> residence time must be None, never 0.0
    assert hb_metrics["hbond_residence_intermittent_ps"] is None
    assert hb_metrics["hbond_residence_continuous_ps"] is None

    rdf = compute_rdfs(md, traj, selections, 0.0, 1.0, 0.05)
    assert rdf["polar_summary"]["peak_r_angstrom"] is not None
    assert 2.5 <= rdf["polar_summary"]["peak_r_angstrom"] <= 3.5

    assert shell1_mask.shape == (1, 6)


def test_synthetic_hbond_intermittent_vs_continuous_residence():
    # Single pair across 5 frames: bonded at t=0,1, broken at t=2, reformed at t=3,4
    h = np.array([[True], [True], [False], [True], [True]])
    surv = compute_hbond_survival_curves(h, dt_ps=1.0, max_lag_frames=4)

    # Intermittent C_HB(lag) > 0 at lag=3 (t=0->3, t=1->4 both True)
    assert surv["intermittent_c_hb"][0] == pytest.approx(1.0)
    assert surv["intermittent_c_hb"][3] > 0.0
    # Continuous S_HB(lag) must be 0.0 for lag >= 2 because no run of 3+ consecutive Trues exists
    assert surv["continuous_s_hb"][2] == pytest.approx(0.0)
    assert surv["continuous_s_hb"][3] == pytest.approx(0.0)
    assert surv["hbond_residence_intermittent_ps"] > surv["hbond_residence_continuous_ps"]

    # Zero H-bonds -> None, never 0.0
    empty_surv = compute_hbond_survival_curves(np.zeros((5, 2), dtype=bool), dt_ps=1.0, max_lag_frames=4)
    assert empty_surv["hbond_residence_intermittent_ps"] is None
    assert empty_surv["hbond_residence_continuous_ps"] is None


def test_synthetic_pbc_dipole_and_exact_tetrahedral_order():
    # 5 waters in a 3.0 nm periodic box:
    # Water 0 is 1st-shell water at (0.05, 1.5, 1.5), with solute at (2.90, 1.5, 1.5) -> min-image radial vector = (+0.15, 0, 0)
    # Give Water 0 H1/H2 wrapped across x=0 boundary (x = 2.95 -> min-image dx = -0.10 from OW!)
    # So dipole points along (-1, 0, 0) while radial vector points along (+1, 0, 0) => cos(theta) = -1.0!
    # Also place Waters 1..4 at exact tetrahedral vertices around Water 0 (some wrapped across x=0 boundary!)
    box_len = 3.0
    top = _build_synthetic_topology(n_waters=5)
    xyz = np.zeros((1, top.n_atoms, 3), dtype=float)
    xyz[0, 0] = [2.80, 1.5, 1.5]
    xyz[0, 1] = [2.90, 1.5, 1.5]
    xyz[0, 2] = [2.95, 1.5, 1.5]

    ow0 = np.array([0.05, 1.5, 1.5])
    xyz[0, 3] = ow0
    xyz[0, 4] = [2.95, 1.55, 1.5]  # wrapped across x=0! min-image from ow0 is (-0.10, +0.05, 0)
    xyz[0, 5] = [2.95, 1.45, 1.5]  # wrapped across x=0! min-image from ow0 is (-0.10, -0.05, 0)

    d = 0.28 / math.sqrt(3.0)
    tet_offsets = np.array(
        [
            [d, d, d],
            [d, -d, -d],
            [-d, d, -d],
            [-d, -d, d],
        ]
    )
    for idx, off in enumerate(tet_offsets, start=1):
        base = 3 + 3 * idx
        pos = np.mod(ow0 + off, box_len)  # wraps negative x across periodic box!
        xyz[0, base] = pos
        xyz[0, base + 1] = np.mod(pos + [0.08, 0.05, 0.0], box_len)
        xyz[0, base + 2] = np.mod(pos + [0.08, -0.05, 0.0], box_len)

    traj = md.Trajectory(
        xyz=xyz,
        topology=top,
        unitcell_lengths=np.array([[box_len, box_len, box_len]]),
        unitcell_angles=np.array([[90.0, 90.0, 90.0]]),
    )
    selections = _select_solute_and_water_indices(traj)
    triplets = _build_water_triplets(traj)
    shell1_mask = np.array([[True, False, False, False, False]])

    orient_metrics, _ = compute_orientation_and_tetrahedrality(
        md, traj, selections, triplets, shell1_mask
    )
    assert orient_metrics["dipole_cos_theta_shell1"] == pytest.approx(-1.0, abs=1e-5)
    assert orient_metrics["tetrahedral_order_q_shell1"] == pytest.approx(1.0, abs=1e-5)


def test_extract_features_writes_all_outputs_for_synthetic_traj(tmp_path):
    top = _build_synthetic_topology(n_waters=5)
    xyz = np.zeros((2, top.n_atoms, 3), dtype=float)
    for f in range(2):
        xyz[f, 0] = [1.85, 2.0, 2.0]
        xyz[f, 1] = [2.00, 2.0, 2.0]
        xyz[f, 2] = [2.10, 2.0, 2.0]
        for w in range(5):
            base = 3 + 3 * w
            xyz[f, base] = [2.28 + 0.1 * w, 2.0, 2.0]
            xyz[f, base + 1] = [2.35 + 0.1 * w, 2.05, 2.0]
            xyz[f, base + 2] = [2.35 + 0.1 * w, 1.95, 2.0]

    traj = md.Trajectory(
        xyz=xyz,
        topology=top,
        unitcell_lengths=np.array([[4.0, 4.0, 4.0], [4.0, 4.0, 4.0]]),
        unitcell_angles=np.array([[90.0, 90.0, 90.0], [90.0, 90.0, 90.0]]),
    )
    dcd_path = tmp_path / "syn.dcd"
    pdb_path = tmp_path / "syn.pdb"
    traj.save_dcd(str(dcd_path))
    traj[0].save_pdb(str(pdb_path))

    out_dir = tmp_path / "out"
    res = extract_features_from_trajectory(
        molecule_id="1-propanol",
        trajectory_path=dcd_path,
        topology_path=pdb_path,
        output_dir=out_dir,
        dt_ps_override=0.5,
    )
    assert res["summary"]["n_frames"] == 2
    for expected_file in (
        "1-propanol_features.json",
        "1-propanol_summary.csv",
        "1-propanol_per_frame_metrics.csv",
        "1-propanol_rdf.csv",
        "1-propanol_hbond_survival.csv",
        "1-propanol_rdf.png",
        "1-propanol_hbond_survival.png",
        "1-propanol_timeseries.png",
    ):
        assert (out_dir / expected_file).exists(), f"Missing {expected_file}"
