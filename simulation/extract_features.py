"""Hydration fingerprint feature extraction from OpenMM MD trajectories.

Mathematical Definitions & Cutoffs
----------------------------------
All distances use periodic minimum-image conventions in nanometers (nm) unless
explicitly converted to Angstroms (1 nm = 10 A).

1. Radial Distribution Function g(r):
   g_{AB}(r) = (V / (N_A * N_B)) * <sum_{i in A, j in B} delta(r - r_ij)> / (4*pi*r^2*dr)
   Computed with MDTraj ``compute_rdf(..., periodic=True)`` for:
     - Solute polar oxygen (O) to water oxygen (OW): g_polar_oxygen(r)
     - Solute carbon atoms (C) to water oxygen (OW): g_nonpolar_carbon(r)
     - All solute heavy atoms to water oxygen (OW): g_heavy_total(r)

2. First & Second Hydration-Shell Occupancy:
   Let d_i(t) = min_{a in solute_heavy} r(OW_i, a; t).
     - 1st shell: d_i(t) <= r_1 (default 0.35 nm = 3.5 A)
     - 2nd shell: r_1 < d_i(t) <= r_2 (default 0.55 nm = 5.5 A)
   Reports both instantaneous per-frame counts and ensemble means/stds,
   partitioned into polar-site waters (min distance to solute O <= r_1) and
   nonpolar-only 1st-shell waters.

3. Solute-Water Hydrogen Bonds & Residence Times:
   Geometric Luzar-Chandler criterion:
     - Donor-Acceptor distance r(D...A) <= 0.35 nm (3.5 A)
     - Donor-Hydrogen-Acceptor angle angle(D-H...A) >= 150.0 degrees
   Tracked separately for solute-as-donor (O_solute-H...O_water) and
   solute-as-acceptor (O_water-H...O_solute).
   Two distinct residence-time correlation functions are computed:
     - Intermittent survival C_HB(dt) = <h(t) * h(t + dt)> / <h(t)>
       (permits transient breaking/reforming within lag dt)
     - Continuous survival S_HB(dt) = <h(t) * prod_{k=0..dt} h(t + k)> / <h(t)>
       (requires uninterrupted survival from t through t + dt)
   Integrated residence times: tau = integral_0^{T_max} correlation(dt) d(dt) [ps].

4. Water Dipole Orientation <cos(theta)>:
   For each 1st-shell water molecule, H1 and H2 are first unwrapped relative to
   OW using periodic minimum-image vectors, then:
     mu_vec = 0.5 * (min_img(H1 - OW) + min_img(H2 - OW))
   and u_vec = min_img(OW - S_nearest) from the nearest solute heavy atom.
   Reports <mu_hat . u_hat>, std, and histogram distribution.

5. Local Tetrahedral Order Parameter q (Errington & Debenedetti, Nature 2001):
   For each 1st-shell water oxygen i with 4 nearest water-oxygen neighbors j=1..4
   (minimum-image periodic distances):
     q_i = 1 - (3/8) * sum_{j=1}^{3} sum_{k=j+1}^{4} (cos(psi_{ijk}) + 1/3)^2
   where psi_{ijk} is the angle between OW_i -> OW_j and OW_i -> OW_k.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from config_validation import DEFAULT_CONFIG_PATH, load_and_validate_config


def _trapezoid(y: np.ndarray, dx: float) -> float:
    """Integrate y with spacing dx across NumPy 1.x and 2.x."""
    fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    return float(fn(y, dx=dx))


def _import_analysis_libs():
    """Import MDTraj at runtime with an informative error if unavailable."""
    try:
        import mdtraj as md
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "mdtraj is required for trajectory analysis. Run feature extraction in the "
            "configured conda-forge/uv environment."
        ) from exc
    return md


def _select_solute_and_water_indices(traj: Any) -> Dict[str, np.ndarray]:
    """Identify solute and water atom indices from an MDTraj topology."""
    top = traj.topology
    water_o = top.select("water and element O")
    water_h = top.select("water and element H")
    solute_heavy = top.select("not water and element != H")
    solute_o = top.select("not water and element O")
    solute_c = top.select("not water and element C")
    solute_h = top.select("not water and element H")

    if len(water_o) == 0:
        raise ValueError("No water oxygen atoms found in trajectory topology.")
    if len(solute_heavy) == 0:
        raise ValueError("No solute heavy atoms found in trajectory topology.")

    return {
        "water_o": water_o,
        "water_h": water_h,
        "solute_heavy": solute_heavy,
        "solute_o": solute_o,
        "solute_c": solute_c,
        "solute_h": solute_h,
    }


def _build_water_triplets(traj: Any) -> np.ndarray:
    """Return (N_waters, 3) array of (OW, H1, H2) atom indices for each water."""
    triplets: List[List[int]] = []
    for residue in traj.topology.residues:
        if not residue.is_water:
            continue
        o_atoms = [a.index for a in residue.atoms if a.element.symbol == "O"]
        h_atoms = [a.index for a in residue.atoms if a.element.symbol == "H"]
        if len(o_atoms) == 1 and len(h_atoms) == 2:
            triplets.append([o_atoms[0], h_atoms[0], h_atoms[1]])
    if not triplets:
        raise ValueError("Could not identify intact 3-atom water molecules in topology.")
    return np.asarray(triplets, dtype=int)


def _validate_trajectory(traj: Any, provenance: Dict[str, Any]) -> None:
    """Validate trajectory frame count, finite coordinates, box vectors, and topology."""
    if traj.n_frames < 1:
        raise ValueError("Trajectory contains 0 frames.")
    if not bool(np.all(np.isfinite(traj.xyz))):
        raise ValueError("Trajectory contains NaN or infinite coordinates.")
    if traj.unitcell_lengths is None or not bool(np.all(np.isfinite(traj.unitcell_lengths))):
        raise ValueError(
            "Trajectory lacks finite periodic unitcell_lengths required for PBC analysis."
        )
    if np.any(traj.unitcell_lengths <= 0.0):
        raise ValueError("Trajectory contains non-positive periodic box lengths.")
    expected_atoms = provenance.get("total_atoms")
    if expected_atoms is not None and int(expected_atoms) != traj.n_atoms:
        raise ValueError(
            f"Topology/trajectory atom count ({traj.n_atoms}) does not match provenance ({expected_atoms})."
        )


def compute_rdfs(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    r_min_nm: float,
    r_max_nm: float,
    bin_width_nm: float,
) -> Dict[str, Any]:
    """Compute solute-water RDFs and extract peak and first-minimum descriptors."""
    water_o = selections["water_o"]
    min_half_box_nm = 0.5 * float(np.min(traj.unitcell_lengths))
    effective_r_max_nm = min(float(r_max_nm), min_half_box_nm)
    if effective_r_max_nm <= r_min_nm + bin_width_nm:
        raise ValueError(
            f"RDF range [{r_min_nm}, {effective_r_max_nm}] nm invalid for box dimensions."
        )

    def _rdf_for(group: np.ndarray) -> Tuple[np.ndarray, np.ndarray, bool]:
        if len(group) == 0:
            r_grid = np.arange(r_min_nm + 0.5 * bin_width_nm, effective_r_max_nm, bin_width_nm)
            return r_grid, np.full_like(r_grid, np.nan, dtype=float), False
        pairs = np.array([(a, w) for a in group for w in water_o], dtype=int)
        r_vals, g_vals = md.compute_rdf(
            traj,
            pairs=pairs,
            r_range=(r_min_nm, effective_r_max_nm),
            bin_width=bin_width_nm,
            periodic=True,
        )
        return r_vals, g_vals, True

    r_nm, g_polar, has_polar = _rdf_for(selections["solute_o"])
    _, g_carbon, has_carbon = _rdf_for(selections["solute_c"])
    _, g_heavy, has_heavy = _rdf_for(selections["solute_heavy"])

    def _peak_metrics(g_vals: np.ndarray, active: bool) -> Dict[str, Optional[float]]:
        if not active or len(g_vals) == 0 or not bool(np.any(np.isfinite(g_vals))):
            return {"peak_height": None, "peak_r_angstrom": None, "min1_r_angstrom": None}
        if float(np.nanmax(g_vals)) <= 0.0:
            return {"peak_height": None, "peak_r_angstrom": None, "min1_r_angstrom": None}
        peak_idx = int(np.nanargmax(g_vals))
        post_peak = g_vals[peak_idx:]
        window = post_peak[: min(len(post_peak), 40)]
        min_rel_idx = int(np.nanargmin(window))
        min_idx = peak_idx + min_rel_idx
        return {
            "peak_height": float(g_vals[peak_idx]),
            "peak_r_angstrom": float(r_nm[peak_idx] * 10.0),
            "min1_r_angstrom": float(r_nm[min_idx] * 10.0),
        }

    return {
        "r_nm": r_nm.tolist(),
        "r_angstrom": (r_nm * 10.0).tolist(),
        "effective_r_max_nm": effective_r_max_nm,
        "bin_width_nm": float(bin_width_nm),
        "g_polar_oxygen": [None if not np.isfinite(x) else float(x) for x in g_polar],
        "g_nonpolar_carbon": [None if not np.isfinite(x) else float(x) for x in g_carbon],
        "g_heavy_total": [None if not np.isfinite(x) else float(x) for x in g_heavy],
        "polar_summary": _peak_metrics(g_polar, has_polar),
        "carbon_summary": _peak_metrics(g_carbon, has_carbon),
        "heavy_summary": _peak_metrics(g_heavy, has_heavy),
    }


def compute_shell_occupancy(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    first_cutoff_nm: float,
    second_cutoff_nm: float,
) -> Tuple[Dict[str, float], Dict[str, np.ndarray], np.ndarray]:
    """Compute instantaneous and ensemble-averaged 1st and 2nd hydration-shell counts."""
    water_o = selections["water_o"]
    solute_heavy = selections["solute_heavy"]
    solute_o = selections["solute_o"]

    pairs = np.array([(w, s) for w in water_o for s in solute_heavy], dtype=int)
    dists = md.compute_distances(traj, pairs, periodic=True)
    dists = dists.reshape(traj.n_frames, len(water_o), len(solute_heavy))

    min_heavy_dist = np.min(dists, axis=2)
    shell1_mask = min_heavy_dist <= first_cutoff_nm
    shell2_mask = (min_heavy_dist > first_cutoff_nm) & (min_heavy_dist <= second_cutoff_nm)

    shell1_counts = np.sum(shell1_mask, axis=1).astype(float)
    shell2_counts = np.sum(shell2_mask, axis=1).astype(float)

    polar_counts = np.zeros(traj.n_frames, dtype=float)
    if len(solute_o) > 0:
        o_mask_indices = [i for i, idx in enumerate(solute_heavy) if idx in set(solute_o)]
        min_polar_dist = np.min(dists[:, :, o_mask_indices], axis=2)
        polar_mask = min_polar_dist <= first_cutoff_nm
        polar_counts = np.sum(polar_mask, axis=1).astype(float)

    nonpolar_counts = np.maximum(shell1_counts - polar_counts, 0.0)

    metrics = {
        "water_count": float(np.mean(shell1_counts)),
        "water_count_std": float(np.std(shell1_counts)),
        "shell1_polar_waters": float(np.mean(polar_counts)),
        "shell1_nonpolar_waters": float(np.mean(nonpolar_counts)),
        "shell2_waters": float(np.mean(shell2_counts)),
        "shell2_waters_std": float(np.std(shell2_counts)),
    }
    per_frame = {
        "shell1_waters": shell1_counts,
        "shell1_polar_waters": polar_counts,
        "shell1_nonpolar_waters": nonpolar_counts,
        "shell2_waters": shell2_counts,
    }
    return metrics, per_frame, shell1_mask


def compute_hbond_survival_curves(
    bonded_matrix: np.ndarray,
    dt_ps: Optional[float],
    max_lag_frames: int,
) -> Dict[str, Any]:
    """Compute both intermittent C_HB(dt) and continuous S_HB(dt) survival functions.

    Parameters
    ----------
    bonded_matrix : np.ndarray of bool, shape (n_frames, n_pairs)
        Indicator h_p(t) = 1 if donor-acceptor pair p is H-bonded at frame t.
    dt_ps : float or None
        Time spacing between saved trajectory frames in picoseconds.
    max_lag_frames : int
        Maximum lag in frames.
    """
    n_frames, n_pairs = bonded_matrix.shape
    if n_pairs == 0 or n_frames < 2 or dt_ps is None or dt_ps <= 0.0:
        return {
            "lags_ps": [],
            "intermittent_c_hb": [],
            "continuous_s_hb": [],
            "hbond_residence_intermittent_ps": None,
            "hbond_residence_continuous_ps": None,
        }

    h = bonded_matrix.astype(float)
    mean_h = float(np.mean(h))
    if mean_h <= 0.0:
        return {
            "lags_ps": [],
            "intermittent_c_hb": [],
            "continuous_s_hb": [],
            "hbond_residence_intermittent_ps": None,
            "hbond_residence_continuous_ps": None,
        }

    n_lags = min(int(max_lag_frames), n_frames - 1)
    lags_ps: List[float] = [0.0]
    c_hb: List[float] = [1.0]
    s_hb: List[float] = [1.0]

    for lag in range(1, n_lags + 1):
        # Intermittent: <h(t) * h(t + lag)> / <h(t)>
        intermittent = float(np.mean(h[:-lag] * h[lag:])) / mean_h

        # Continuous: <prod_{k=0..lag} h(t + k)> / <h(t)>
        # Build sliding product over window [t, t + lag]
        window_prod = h[: n_frames - lag].copy()
        for offset in range(1, lag + 1):
            window_prod *= h[offset : n_frames - lag + offset]
        continuous = float(np.mean(window_prod)) / mean_h

        lags_ps.append(float(lag * dt_ps))
        c_hb.append(intermittent)
        s_hb.append(continuous)

    tau_intermittent = _trapezoid(np.asarray(c_hb, dtype=float), dx=float(dt_ps))
    tau_continuous = _trapezoid(np.asarray(s_hb, dtype=float), dx=float(dt_ps))

    return {
        "lags_ps": lags_ps,
        "intermittent_c_hb": c_hb,
        "continuous_s_hb": s_hb,
        "hbond_residence_intermittent_ps": tau_intermittent,
        "hbond_residence_continuous_ps": tau_continuous,
    }


def compute_solute_water_hbonds(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    water_triplets: np.ndarray,
    da_cutoff_nm: float,
    min_angle_deg: float,
    max_lag_frames: int,
    dt_ps: Optional[float] = None,
) -> Tuple[Dict[str, Optional[float]], Dict[str, np.ndarray], Dict[str, Any]]:
    """Compute solute-water H-bond counts (donor/acceptor) and continuous/intermittent residence times."""
    solute_donor_pairs: List[Tuple[int, int]] = []
    solute_o_set = set(selections["solute_o"].tolist())
    solute_h_set = set(selections["solute_h"].tolist())
    for a1, a2 in traj.topology.bonds:
        i1, i2 = a1.index, a2.index
        if i1 in solute_o_set and i2 in solute_h_set:
            solute_donor_pairs.append((i1, i2))
        elif i2 in solute_o_set and i1 in solute_h_set:
            solute_donor_pairs.append((i2, i1))

    donor_triplets = (
        np.array(
            [[d, h, int(wo)] for d, h in solute_donor_pairs for wo in water_triplets[:, 0]],
            dtype=int,
        )
        if solute_donor_pairs
        else np.zeros((0, 3), dtype=int)
    )
    acceptor_triplets = (
        np.array(
            [
                [int(wo), int(wh), int(so)]
                for wo, h1, h2 in water_triplets
                for wh in (h1, h2)
                for so in selections["solute_o"]
            ],
            dtype=int,
        )
        if len(selections["solute_o"]) > 0
        else np.zeros((0, 3), dtype=int)
    )

    min_angle_rad = np.deg2rad(min_angle_deg)

    def _eval_triplets(triplets: np.ndarray) -> np.ndarray:
        if len(triplets) == 0:
            return np.zeros((traj.n_frames, 0), dtype=bool)
        da_dists = md.compute_distances(traj, triplets[:, [0, 2]], periodic=True)
        dha_angles = md.compute_angles(traj, triplets, periodic=True)
        return (da_dists <= da_cutoff_nm) & (dha_angles >= min_angle_rad)

    donor_bonded = _eval_triplets(donor_triplets)
    acceptor_bonded = _eval_triplets(acceptor_triplets)

    donor_counts = np.sum(donor_bonded, axis=1).astype(float)
    acceptor_counts = np.sum(acceptor_bonded, axis=1).astype(float)
    total_counts = donor_counts + acceptor_counts

    combined = np.concatenate([donor_bonded, acceptor_bonded], axis=1)
    effective_dt = dt_ps
    if effective_dt is None and getattr(traj, "timestep", 0.0):
        effective_dt = float(traj.timestep)

    survival = compute_hbond_survival_curves(
        bonded_matrix=combined,
        dt_ps=effective_dt,
        max_lag_frames=max_lag_frames,
    )

    metrics: Dict[str, Optional[float]] = {
        "hydrogen_bonds": float(np.mean(total_counts)),
        "hbonds_std": float(np.std(total_counts)),
        "hbonds_donor": float(np.mean(donor_counts)),
        "hbonds_acceptor": float(np.mean(acceptor_counts)),
        "hbond_residence_intermittent_ps": survival["hbond_residence_intermittent_ps"],
        "hbond_residence_continuous_ps": survival["hbond_residence_continuous_ps"],
    }
    per_frame = {
        "hbonds_total": total_counts,
        "hbonds_donor": donor_counts,
        "hbonds_acceptor": acceptor_counts,
    }
    return metrics, per_frame, survival


def compute_orientation_and_tetrahedrality(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    water_triplets: np.ndarray,
    shell1_mask: np.ndarray,
) -> Tuple[Dict[str, Optional[float]], Dict[str, Any]]:
    """Compute 1st-shell water dipole alignment <cos(theta)> and tetrahedral order q.

    Uses periodic minimum-image unwrapping for O-H vectors before forming the
    water dipole vector so boundary-split waters are handled accurately.
    """
    water_o = water_triplets[:, 0]
    solute_heavy = selections["solute_heavy"]

    pairs = np.array([(w, s) for w in water_o for s in solute_heavy], dtype=int)
    dists = md.compute_distances(traj, pairs, periodic=True).reshape(
        traj.n_frames, len(water_o), len(solute_heavy)
    )
    nearest_solute_pos_idx = np.argmin(dists, axis=2)

    cos_thetas: List[float] = []
    q_values: List[float] = []

    for frame_idx in range(traj.n_frames):
        coords = traj.xyz[frame_idx]
        box = traj.unitcell_lengths[frame_idx]
        shell_indices = np.where(shell1_mask[frame_idx])[0]
        if len(shell_indices) == 0:
            continue

        for w_pos in shell_indices:
            wo_idx, h1_idx, h2_idx = water_triplets[w_pos]
            oh1 = coords[h1_idx] - coords[wo_idx]
            oh1 -= box * np.round(oh1 / box)
            oh2 = coords[h2_idx] - coords[wo_idx]
            oh2 -= box * np.round(oh2 / box)
            dipole_vec = 0.5 * (oh1 + oh2)
            d_norm = float(np.linalg.norm(dipole_vec))

            s_atom = solute_heavy[nearest_solute_pos_idx[frame_idx, w_pos]]
            radial_vec = coords[wo_idx] - coords[s_atom]
            radial_vec -= box * np.round(radial_vec / box)
            r_norm = float(np.linalg.norm(radial_vec))

            if d_norm > 1e-6 and r_norm > 1e-6:
                cos_val = float(np.dot(dipole_vec, radial_vec) / (d_norm * r_norm))
                cos_thetas.append(float(np.clip(cos_val, -1.0, 1.0)))

        if len(water_o) >= 5:
            ow_coords = coords[water_o]
            for w_pos in shell_indices:
                delta = ow_coords - ow_coords[w_pos]
                delta -= box * np.round(delta / box)
                ow_dists = np.linalg.norm(delta, axis=1)
                # Exclude self (index w_pos, dist=0) and take 4 nearest water oxygens
                ow_dists[w_pos] = np.inf
                neighbor_idx = np.argsort(ow_dists)[:4]
                vecs = delta[neighbor_idx]
                norms = np.linalg.norm(vecs, axis=1, keepdims=True)
                if np.any(norms <= 1e-8):
                    continue
                unit_vecs = vecs / norms

                q_sum = 0.0
                for j in range(3):
                    for k in range(j + 1, 4):
                        cos_psi = float(np.clip(np.dot(unit_vecs[j], unit_vecs[k]), -1.0, 1.0))
                        q_sum += (cos_psi + 1.0 / 3.0) ** 2
                q_values.append(1.0 - (3.0 / 8.0) * q_sum)

    if cos_thetas:
        hist_counts, hist_edges = np.histogram(cos_thetas, bins=20, range=(-1.0, 1.0), density=True)
        hist_centers = (0.5 * (hist_edges[:-1] + hist_edges[1:])).tolist()
        hist_density = hist_counts.tolist()
    else:
        hist_centers = []
        hist_density = []

    metrics: Dict[str, Optional[float]] = {
        "dipole_cos_theta_shell1": float(np.mean(cos_thetas)) if cos_thetas else None,
        "dipole_cos_theta_shell1_std": float(np.std(cos_thetas)) if cos_thetas else None,
        "tetrahedral_order_q_shell1": float(np.mean(q_values)) if q_values else None,
        "tetrahedral_order_q_shell1_std": float(np.std(q_values)) if q_values else None,
    }
    distributions = {
        "dipole_cos_theta_samples": len(cos_thetas),
        "dipole_hist_centers": hist_centers,
        "dipole_hist_density": hist_density,
        "tetrahedral_q_samples": len(q_values),
    }
    return metrics, distributions


def _generate_plots(
    molecule_id: str,
    output_dir: Path,
    rdf_data: Dict[str, Any],
    survival_data: Dict[str, Any],
    per_frame_shells: Dict[str, np.ndarray],
    per_frame_hbonds: Dict[str, np.ndarray],
    dt_ps: Optional[float],
) -> Dict[str, str]:
    """Generate publication-quality matplotlib plots from calculated arrays only."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plots: Dict[str, str] = {}

    # 1. RDF plot
    fig, ax = plt.subplots(figsize=(7.0, 4.5), dpi=150)
    r_a = rdf_data["r_angstrom"]
    for key, label in (
        ("g_polar_oxygen", "Solute O - Water OW"),
        ("g_nonpolar_carbon", "Solute C - Water OW"),
        ("g_heavy_total", "Solute Heavy - Water OW"),
    ):
        vals = [np.nan if v is None else v for v in rdf_data[key]]
        if any(np.isfinite(vals)):
            ax.plot(r_a, vals, label=label, linewidth=1.8)
    ax.axhline(1.0, color="gray", linestyle="--", linewidth=0.9, label="Bulk limit (g=1)")
    ax.set_xlabel("Distance r (A)")
    ax.set_ylabel("Radial Distribution Function g(r)")
    ax.set_title(f"{molecule_id}: Solute-Water Radial Distribution Functions")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    rdf_png = output_dir / f"{molecule_id}_rdf.png"
    fig.savefig(rdf_png)
    plt.close(fig)
    plots["rdf_plot"] = str(rdf_png)

    # 2. H-bond survival plot (if data available)
    if survival_data["lags_ps"]:
        fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=150)
        ax.plot(
            survival_data["lags_ps"],
            survival_data["intermittent_c_hb"],
            label="Intermittent C_HB(dt)",
            linewidth=1.8,
        )
        ax.plot(
            survival_data["lags_ps"],
            survival_data["continuous_s_hb"],
            label="Continuous S_HB(dt)",
            linewidth=1.8,
            linestyle="--",
        )
        ax.set_xlabel("Lag time dt (ps)")
        ax.set_ylabel("Survival probability")
        ax.set_ylim(-0.02, 1.05)
        ax.set_title(f"{molecule_id}: Solute-Water H-Bond Survival Functions")
        ax.legend(frameon=False)
        ax.grid(alpha=0.25)
        fig.tight_layout()
        hb_png = output_dir / f"{molecule_id}_hbond_survival.png"
        fig.savefig(hb_png)
        plt.close(fig)
        plots["hbond_survival_plot"] = str(hb_png)

    # 3. Per-frame time series of shell occupancy and H-bonds
    n_frames = len(per_frame_shells["shell1_waters"])
    x_axis = (
        np.arange(n_frames, dtype=float) * dt_ps
        if dt_ps and dt_ps > 0.0
        else np.arange(n_frames, dtype=float)
    )
    x_label = "Time (ps)" if dt_ps and dt_ps > 0.0 else "Frame index"

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.5), dpi=150, sharex=True)
    ax1.plot(x_axis, per_frame_shells["shell1_waters"], label="1st shell (<=3.5 A)", linewidth=1.4)
    ax1.plot(x_axis, per_frame_shells["shell2_waters"], label="2nd shell (3.5-5.5 A)", linewidth=1.4)
    ax1.set_ylabel("Water count")
    ax1.set_title(f"{molecule_id}: Instantaneous Hydration Shell & H-Bond Time Series")
    ax1.legend(frameon=False)
    ax1.grid(alpha=0.25)

    ax2.plot(x_axis, per_frame_hbonds["hbonds_total"], label="Total H-bonds", linewidth=1.4)
    ax2.plot(x_axis, per_frame_hbonds["hbonds_donor"], label="Solute donor", linewidth=1.1)
    ax2.plot(x_axis, per_frame_hbonds["hbonds_acceptor"], label="Solute acceptor", linewidth=1.1)
    ax2.set_xlabel(x_label)
    ax2.set_ylabel("H-bond count")
    ax2.legend(frameon=False)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    ts_png = output_dir / f"{molecule_id}_timeseries.png"
    fig.savefig(ts_png)
    plt.close(fig)
    plots["timeseries_plot"] = str(ts_png)

    return plots


def _resolve_dt_ps(traj: Any, provenance: Dict[str, Any], dt_ps_override: Optional[float]) -> Optional[float]:
    if dt_ps_override is not None:
        return float(dt_ps_override)
    preset_params = provenance.get("preset_parameters", {})
    sci_params = provenance.get("scientific_parameters", {})
    if "dcd_report_interval" in preset_params and "timestep_fs" in sci_params:
        return float(preset_params["dcd_report_interval"]) * float(sci_params["timestep_fs"]) * 1e-3
    if getattr(traj, "timestep", 0.0):
        return float(traj.timestep)
    return None


def extract_features_from_trajectory(
    molecule_id: str,
    trajectory_path: Path,
    topology_path: Path,
    provenance_path: Optional[Path] = None,
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_dir: Optional[Path] = None,
    dt_ps_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Extract all hydration fingerprint observables from one MD trajectory."""
    md = _import_analysis_libs()
    config = load_and_validate_config(config_path)
    fe_cfg = config["feature_extraction"]
    sci = config["scientific_parameters"]

    if not trajectory_path.exists():
        raise FileNotFoundError(f"Trajectory file not found: {trajectory_path}")
    if not topology_path.exists():
        raise FileNotFoundError(f"Topology PDB file not found: {topology_path}")

    provenance: Dict[str, Any] = {}
    if provenance_path and provenance_path.exists():
        with provenance_path.open("r", encoding="utf-8") as handle:
            provenance = json.load(handle)

    traj = md.load(str(trajectory_path), top=str(topology_path))
    _validate_trajectory(traj, provenance)

    selections = _select_solute_and_water_indices(traj)
    water_triplets = _build_water_triplets(traj)
    dt_ps = _resolve_dt_ps(traj, provenance, dt_ps_override)

    rdf_data = compute_rdfs(
        md,
        traj,
        selections,
        r_min_nm=float(fe_cfg["rdf_r_min_nm"]),
        r_max_nm=float(fe_cfg["rdf_r_max_nm"]),
        bin_width_nm=float(fe_cfg["rdf_bin_width_nm"]),
    )
    shell_metrics, per_frame_shells, shell1_mask = compute_shell_occupancy(
        md,
        traj,
        selections,
        first_cutoff_nm=float(fe_cfg["first_shell_cutoff_nm"]),
        second_cutoff_nm=float(fe_cfg["second_shell_cutoff_nm"]),
    )
    hbond_metrics, per_frame_hbonds, survival_data = compute_solute_water_hbonds(
        md,
        traj,
        selections,
        water_triplets,
        da_cutoff_nm=float(fe_cfg["hbond_donor_acceptor_cutoff_nm"]),
        min_angle_deg=float(fe_cfg["hbond_dha_min_angle_deg"]),
        max_lag_frames=int(fe_cfg["hbond_residence_max_lag_frames"]),
        dt_ps=dt_ps,
    )
    orient_metrics, orient_distributions = compute_orientation_and_tetrahedrality(
        md, traj, selections, water_triplets, shell1_mask
    )

    polar_peak = rdf_data["polar_summary"]
    carbon_peak = rdf_data["carbon_summary"]

    simulation_id = f"{molecule_id}_{provenance.get('preset', 'unknown')}_seed_{provenance.get('seed', 'unknown')}"
    summary_row: Dict[str, Any] = {
        "simulation_id": simulation_id,
        "molecule_id": molecule_id,
        "molecule": molecule_id,
        "category": "alcohol",
        "force_field": provenance.get("force_field", sci["force_field_name"]),
        "water_model": sci["water_model"],
        "temperature_k": float(sci["temperature_k"]),
        "preset": provenance.get("preset", "unknown"),
        "is_production_scientific_data": provenance.get(
            "is_production_scientific_data", False
        ),
        "replicate_id": provenance.get("seed", "unknown"),
        "n_frames": int(traj.n_frames),
        "frame_interval_ps": dt_ps,
        **shell_metrics,
        "rdf_peak": polar_peak["peak_height"],
        "rdf_peak_r_angstrom": polar_peak["peak_r_angstrom"],
        "rdf_min1_r_angstrom": polar_peak["min1_r_angstrom"],
        "rdf_carbon_peak": carbon_peak["peak_height"],
        **hbond_metrics,
        **orient_metrics,
    }

    analysis_metadata = {
        "simulation_id": simulation_id,
        "trajectory_path": str(trajectory_path),
        "topology_path": str(topology_path),
        "provenance_path": str(provenance_path) if provenance_path else None,
        "analysis_parameters": fe_cfg,
        "methodology": {
            "rdf_normalization": "MDTraj periodic 3D pair normalization with V/(N_A*N_B*4*pi*r^2*dr)",
            "shell_boundaries_nm": [
                float(fe_cfg["first_shell_cutoff_nm"]),
                float(fe_cfg["second_shell_cutoff_nm"]),
            ],
            "hbond_criterion": "Luzar-Chandler geometric (r_DA <= cutoff_nm, angle_DHA >= min_angle_deg)",
            "residence_time_definitions": {
                "intermittent": "C_HB(dt) = <h(t)*h(t+dt)>/<h(t)>, integrated over [0, T_max]",
                "continuous": "S_HB(dt) = <h(t)*prod_{k=0..dt} h(t+k)>/<h(t)>, integrated over [0, T_max]",
            },
            "dipole_convention": "mu_hat from OW toward H1-H2 midpoint (minimum-image unwrapped); u_hat from nearest solute heavy atom to OW",
            "tetrahedral_order_convention": "Errington & Debenedetti (2001) q using 4 nearest periodic OW neighbors",
        },
        "distribution_diagnostics": orient_distributions,
    }

    plots: Dict[str, str] = {}
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        features_json = output_dir / f"{molecule_id}_features.json"
        rdf_csv = output_dir / f"{molecule_id}_rdf.csv"
        summary_csv = output_dir / f"{molecule_id}_summary.csv"
        per_frame_csv = output_dir / f"{molecule_id}_per_frame_metrics.csv"
        survival_csv = output_dir / f"{molecule_id}_hbond_survival.csv"
        dipole_csv = output_dir / f"{molecule_id}_dipole_distribution.csv"

        with features_json.open("w", encoding="utf-8") as handle:
            json.dump({"summary": summary_row, "metadata": analysis_metadata}, handle, indent=2)

        with rdf_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["r_angstrom", "g_polar_oxygen", "g_nonpolar_carbon", "g_heavy_total"]
            )
            for row in zip(
                rdf_data["r_angstrom"],
                rdf_data["g_polar_oxygen"],
                rdf_data["g_nonpolar_carbon"],
                rdf_data["g_heavy_total"],
            ):
                writer.writerow(["" if val is None else val for val in row])

        with summary_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(summary_row.keys()))
            writer.writeheader()
            writer.writerow({k: ("" if v is None else v) for k, v in summary_row.items()})

        with per_frame_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "frame",
                    "time_ps",
                    "shell1_waters",
                    "shell1_polar_waters",
                    "shell1_nonpolar_waters",
                    "shell2_waters",
                    "hbonds_total",
                    "hbonds_donor",
                    "hbonds_acceptor",
                ]
            )
            for idx in range(traj.n_frames):
                t_val = idx * dt_ps if dt_ps is not None else ""
                writer.writerow(
                    [
                        idx,
                        t_val,
                        per_frame_shells["shell1_waters"][idx],
                        per_frame_shells["shell1_polar_waters"][idx],
                        per_frame_shells["shell1_nonpolar_waters"][idx],
                        per_frame_shells["shell2_waters"][idx],
                        per_frame_hbonds["hbonds_total"][idx],
                        per_frame_hbonds["hbonds_donor"][idx],
                        per_frame_hbonds["hbonds_acceptor"][idx],
                    ]
                )

        if survival_data["lags_ps"]:
            with survival_csv.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["lag_ps", "intermittent_c_hb", "continuous_s_hb"])
                for row in zip(
                    survival_data["lags_ps"],
                    survival_data["intermittent_c_hb"],
                    survival_data["continuous_s_hb"],
                ):
                    writer.writerow(row)

        if orient_distributions["dipole_hist_centers"]:
            with dipole_csv.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["cos_theta_bin_center", "probability_density"])
                for row in zip(
                    orient_distributions["dipole_hist_centers"],
                    orient_distributions["dipole_hist_density"],
                ):
                    writer.writerow(row)

        plots = _generate_plots(
            molecule_id=molecule_id,
            output_dir=output_dir,
            rdf_data=rdf_data,
            survival_data=survival_data,
            per_frame_shells=per_frame_shells,
            per_frame_hbonds=per_frame_hbonds,
            dt_ps=dt_ps,
        )

    return {
        "summary": summary_row,
        "rdf": rdf_data,
        "survival": survival_data,
        "metadata": analysis_metadata,
        "plots": plots,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract hydration fingerprint features from a completed OpenMM trajectory."
    )
    parser.add_argument("--molecule", required=True, choices=["1-propanol", "2-propanol"])
    parser.add_argument("--trajectory", type=Path, required=True, help="Path to production.dcd")
    parser.add_argument("--topology", type=Path, required=True, help="Path to equilibrated.pdb")
    parser.add_argument("--provenance", type=Path, default=None, help="Optional provenance.json")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output folder for CSV/JSON/plots (defaults to simulation/outputs/features/<molecule>).",
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    args = parser.parse_args()

    out_dir = args.output_dir or (
        Path(__file__).resolve().parent / "outputs" / "features" / args.molecule
    )
    result = extract_features_from_trajectory(
        molecule_id=args.molecule,
        trajectory_path=args.trajectory,
        topology_path=args.topology,
        provenance_path=args.provenance,
        config_path=args.config,
        output_dir=out_dir,
    )
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
