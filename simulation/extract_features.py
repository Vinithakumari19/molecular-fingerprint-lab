"""Hydration fingerprint feature extraction from OpenMM MD trajectories.

Mathematical Definitions & Cutoffs
----------------------------------
All distances use periodic minimum-image conventions in nanometers (nm) unless
explicitly converted to Angstroms (1 nm = 10 A).

1. Radial Distribution Function g(r):
   g_{AB}(r) = (V / (N_A * N_B)) * <sum_{i in A, j in B} delta(r - r_ij)> / (4*pi*r^2*dr)
   Computed for:
     - Solute polar oxygen (O) to water oxygen (OW): g_polar(r)
     - Solute carbon atoms (C) to water oxygen (OW): g_carbon(r)
     - All solute heavy atoms to water oxygen (OW): g_heavy(r)

2. First & Second Hydration-Shell Occupancy:
   Let d_i(t) = min_{a in solute_heavy} r(OW_i, a; t).
     - 1st shell: d_i(t) <= r_1 (default 0.35 nm = 3.5 A)
     - 2nd shell: r_1 < d_i(t) <= r_2 (default 0.55 nm = 5.5 A)
   Also partitioned into polar-site waters (min distance to solute O/N <= 0.35 nm)
   and nonpolar-only 1st-shell waters (near solute C but > 0.35 nm from O/N).

3. Solute-Water Hydrogen Bonds & Residence Time:
   Geometric Luzar-Chandler criterion:
     - Donor-Acceptor distance r(D...A) <= 0.35 nm (3.5 A)
     - Donor-Hydrogen-Acceptor angle angle(D-H...A) >= 150.0 degrees
   Tracked separately for solute-as-donor (O_solute-H...O_water) and
   solute-as-acceptor (O_water-H...O_solute).
   Intermittent H-bond autocorrelation:
     C_HB(dt) = <h(t) * h(t + dt)> / <h(t)>
   where h(t) in {0, 1} indicates whether a specific donor-acceptor pair is bonded.
   Integrated residence time: tau_HB = integral_0^{T_max} C_HB(dt) d(dt) [ps].

4. Water Dipole Orientation <cos(theta)>:
   For each 1st-shell water molecule, let mu_hat be the unit vector from OW to
   the H1-H2 midpoint, and u_hat be the unit vector from the nearest solute heavy
   atom to OW. Reports ensemble mean <mu_hat . u_hat>.

5. Local Tetrahedral Order Parameter q (Errington & Debenedetti, Nature 2001):
   For each 1st-shell water oxygen i with 4 nearest water-oxygen neighbors j=1..4:
     q_i = 1 - (3/8) * sum_{j=1}^{3} sum_{k=j+1}^{4} (cos(psi_{ijk}) + 1/3)^2
   where psi_{ijk} is the angle between vectors OW_i -> OW_j and OW_i -> OW_k.
   (q = 1 for a perfect tetrahedron; q = 0 for an ideal gas.)
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from prepare_molecule import DEFAULT_CONFIG_PATH, load_simulation_config


def _import_analysis_libs():
    """Import MDTraj at runtime with an informative error if unavailable."""
    try:
        import mdtraj as md
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "mdtraj is required for trajectory analysis. Run feature extraction in the "
            "configured Google Colab or Linux conda-forge environment."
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


def _minimum_image_vectors(
    coords: np.ndarray, pairs: np.ndarray, box_lengths: np.ndarray
) -> np.ndarray:
    """Compute orthorhombic periodic minimum-image displacement vectors (nm)."""
    diff = coords[pairs[:, 1]] - coords[pairs[:, 0]]
    diff -= box_lengths * np.round(diff / box_lengths)
    return diff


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

    def _rdf_for(group: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        if len(group) == 0:
            r_grid = np.arange(r_min_nm + 0.5 * bin_width_nm, r_max_nm, bin_width_nm)
            return r_grid, np.zeros_like(r_grid)
        pairs = np.array([(a, w) for a in group for w in water_o], dtype=int)
        return md.compute_rdf(
            traj,
            pairs=pairs,
            r_range=(r_min_nm, r_max_nm),
            bin_width=bin_width_nm,
            periodic=True,
        )

    r_nm, g_polar = _rdf_for(selections["solute_o"])
    _, g_carbon = _rdf_for(selections["solute_c"])
    _, g_heavy = _rdf_for(selections["solute_heavy"])

    def _peak_metrics(g_vals: np.ndarray) -> Dict[str, Optional[float]]:
        if len(g_vals) == 0 or float(np.max(g_vals)) == 0.0:
            return {"peak_height": None, "peak_r_angstrom": None, "min1_r_angstrom": None}
        peak_idx = int(np.argmax(g_vals))
        post_peak = g_vals[peak_idx:]
        min_rel_idx = int(np.argmin(post_peak[: min(len(post_peak), 40)]))
        min_idx = peak_idx + min_rel_idx
        return {
            "peak_height": float(g_vals[peak_idx]),
            "peak_r_angstrom": float(r_nm[peak_idx] * 10.0),
            "min1_r_angstrom": float(r_nm[min_idx] * 10.0),
        }

    return {
        "r_angstrom": (r_nm * 10.0).tolist(),
        "g_polar_oxygen": g_polar.tolist(),
        "g_nonpolar_carbon": g_carbon.tolist(),
        "g_heavy_total": g_heavy.tolist(),
        "polar_summary": _peak_metrics(g_polar),
        "carbon_summary": _peak_metrics(g_carbon),
    }


def compute_shell_occupancy(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    first_cutoff_nm: float,
    second_cutoff_nm: float,
) -> Tuple[Dict[str, float], np.ndarray]:
    """Compute 1st and 2nd hydration-shell water counts and per-frame mask."""
    water_o = selections["water_o"]
    solute_heavy = selections["solute_heavy"]
    solute_o = selections["solute_o"]

    pairs = np.array([(w, s) for w in water_o for s in solute_heavy], dtype=int)
    dists = md.compute_distances(traj, pairs, periodic=True)
    dists = dists.reshape(traj.n_frames, len(water_o), len(solute_heavy))

    min_heavy_dist = np.min(dists, axis=2)
    shell1_mask = min_heavy_dist <= first_cutoff_nm
    shell2_mask = (min_heavy_dist > first_cutoff_nm) & (min_heavy_dist <= second_cutoff_nm)

    shell1_counts = np.sum(shell1_mask, axis=1)
    shell2_counts = np.sum(shell2_mask, axis=1)

    polar_counts = np.zeros(traj.n_frames, dtype=float)
    if len(solute_o) > 0:
        o_mask_indices = [i for i, idx in enumerate(solute_heavy) if idx in set(solute_o)]
        min_polar_dist = np.min(dists[:, :, o_mask_indices], axis=2)
        polar_mask = min_polar_dist <= first_cutoff_nm
        polar_counts = np.sum(polar_mask, axis=1)

    nonpolar_counts = np.maximum(shell1_counts - polar_counts, 0.0)

    metrics = {
        "water_count": float(np.mean(shell1_counts)),
        "water_count_std": float(np.std(shell1_counts)),
        "shell1_polar_waters": float(np.mean(polar_counts)),
        "shell1_nonpolar_waters": float(np.mean(nonpolar_counts)),
        "shell2_waters": float(np.mean(shell2_counts)),
    }
    return metrics, shell1_mask


def compute_solute_water_hbonds(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    water_triplets: np.ndarray,
    da_cutoff_nm: float,
    min_angle_deg: float,
    max_lag_frames: int,
) -> Dict[str, float]:
    """Compute solute-water H-bond counts (donor/acceptor) and residence time."""
    # Build solute O-H donor pairs from topology bonds
    solute_donor_pairs: List[Tuple[int, int]] = []
    solute_o_set = set(selections["solute_o"].tolist())
    solute_h_set = set(selections["solute_h"].tolist())
    for a1, a2 in traj.topology.bonds:
        i1, i2 = a1.index, a2.index
        if i1 in solute_o_set and i2 in solute_h_set:
            solute_donor_pairs.append((i1, i2))
        elif i2 in solute_o_set and i1 in solute_h_set:
            solute_donor_pairs.append((i2, i1))

    # Candidate triplets: (Donor, H, Acceptor)
    donor_triplets = np.array(
        [[d, h, int(wo)] for d, h in solute_donor_pairs for wo in water_triplets[:, 0]],
        dtype=int,
    )
    acceptor_triplets = np.array(
        [
            [int(wo), int(wh), int(so)]
            for wo, h1, h2 in water_triplets
            for wh in (h1, h2)
            for so in selections["solute_o"]
        ],
        dtype=int,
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

    donor_counts = np.sum(donor_bonded, axis=1)
    acceptor_counts = np.sum(acceptor_bonded, axis=1)
    total_counts = donor_counts + acceptor_counts

    # Intermittent H-bond autocorrelation C_HB(dt)
    combined = np.concatenate([donor_bonded, acceptor_bonded], axis=1).astype(float)
    residence_ps = 0.0
    if combined.shape[1] > 0 and traj.n_frames > 1 and float(np.mean(combined)) > 0:
        dt_ps = float(traj.timestep) if traj.timestep else 1.0
        n_lags = min(max_lag_frames, traj.n_frames - 1)
        denom = float(np.mean(combined))
        acf = [1.0]
        for lag in range(1, n_lags + 1):
            corr = float(np.mean(combined[:-lag] * combined[lag:])) / denom
            acf.append(corr)
        residence_ps = float(np.trapz(acf, dx=dt_ps))

    return {
        "hydrogen_bonds": float(np.mean(total_counts)),
        "hbonds_std": float(np.std(total_counts)),
        "hbonds_donor": float(np.mean(donor_counts)),
        "hbonds_acceptor": float(np.mean(acceptor_counts)),
        "hbond_residence_ps": residence_ps,
    }


def compute_orientation_and_tetrahedrality(
    md: Any,
    traj: Any,
    selections: Dict[str, np.ndarray],
    water_triplets: np.ndarray,
    shell1_mask: np.ndarray,
) -> Dict[str, float]:
    """Compute 1st-shell water dipole alignment <cos(theta)> and tetrahedral order q."""
    water_o = water_triplets[:, 0]
    solute_heavy = selections["solute_heavy"]

    # Nearest solute heavy atom index per water per frame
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

        # Dipole orientation for 1st-shell waters
        for w_pos in shell_indices:
            wo_idx, h1_idx, h2_idx = water_triplets[w_pos]
            h_mid = 0.5 * (coords[h1_idx] + coords[h2_idx])
            dipole_vec = h_mid - coords[wo_idx]
            dipole_vec -= box * np.round(dipole_vec / box)
            d_norm = float(np.linalg.norm(dipole_vec))

            s_atom = solute_heavy[nearest_solute_pos_idx[frame_idx, w_pos]]
            radial_vec = coords[wo_idx] - coords[s_atom]
            radial_vec -= box * np.round(radial_vec / box)
            r_norm = float(np.linalg.norm(radial_vec))

            if d_norm > 1e-6 and r_norm > 1e-6:
                cos_thetas.append(float(np.dot(dipole_vec, radial_vec) / (d_norm * r_norm)))

        # Tetrahedral order q among water oxygens for each 1st-shell water
        if len(water_o) >= 5:
            ow_coords = coords[water_o]
            for w_pos in shell_indices:
                delta = ow_coords - ow_coords[w_pos]
                delta -= box * np.round(delta / box)
                ow_dists = np.linalg.norm(delta, axis=1)
                neighbor_idx = np.argsort(ow_dists)[1:5]
                vecs = delta[neighbor_idx]
                norms = np.linalg.norm(vecs, axis=1, keepdims=True)
                unit_vecs = vecs / np.maximum(norms, 1e-8)

                q_sum = 0.0
                for j in range(3):
                    for k in range(j + 1, 4):
                        cos_psi = float(np.dot(unit_vecs[j], unit_vecs[k]))
                        q_sum += (cos_psi + 1.0 / 3.0) ** 2
                q_values.append(1.0 - (3.0 / 8.0) * q_sum)

    return {
        "dipole_cos_theta_shell1": float(np.mean(cos_thetas)) if cos_thetas else 0.0,
        "tetrahedral_order_q_shell1": float(np.mean(q_values)) if q_values else 0.0,
    }


def extract_features_from_trajectory(
    molecule_id: str,
    trajectory_path: Path,
    topology_path: Path,
    provenance_path: Optional[Path] = None,
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Extract all hydration fingerprint observables from one MD trajectory."""
    md = _import_analysis_libs()
    config = load_simulation_config(config_path)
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
    if "preset_parameters" in provenance:
        traj.time = np.arange(traj.n_frames) * sci["timestep_fs"] * provenance["preset_parameters"]["dcd_report_interval"] / 1000
    selections = _select_solute_and_water_indices(traj)
    water_triplets = _build_water_triplets(traj)

    rdf_data = compute_rdfs(
        md,
        traj,
        selections,
        r_min_nm=float(fe_cfg["rdf_r_min_nm"]),
        r_max_nm=float(fe_cfg["rdf_r_max_nm"]),
        bin_width_nm=float(fe_cfg["rdf_bin_width_nm"]),
    )
    shell_metrics, shell1_mask = compute_shell_occupancy(
        md,
        traj,
        selections,
        first_cutoff_nm=float(fe_cfg["first_shell_cutoff_nm"]),
        second_cutoff_nm=float(fe_cfg["second_shell_cutoff_nm"]),
    )
    hbond_metrics = compute_solute_water_hbonds(
        md,
        traj,
        selections,
        water_triplets,
        da_cutoff_nm=float(fe_cfg["hbond_donor_acceptor_cutoff_nm"]),
        min_angle_deg=float(fe_cfg["hbond_dha_min_angle_deg"]),
        max_lag_frames=int(fe_cfg["hbond_residence_max_lag_frames"]),
    )
    orient_metrics = compute_orientation_and_tetrahedrality(
        md, traj, selections, water_triplets, shell1_mask
    )

    polar_peak = rdf_data["polar_summary"]
    carbon_peak = rdf_data["carbon_summary"]

    summary_row = {
        "molecule_id": molecule_id,
        "molecule": molecule_id,
        "category": "alcohol",
        "force_field": provenance.get("scientific_parameters", {}).get(
            "force_field_name", sci["force_field_name"]
        ),
        "water_model": sci["water_model"],
        "temperature_k": float(sci["temperature_k"]),
        "preset": provenance.get("preset", "unknown"),
        "is_production_scientific_data": provenance.get(
            "is_production_scientific_data", False
        ),
        "replicate_id": provenance.get("seed", "unknown"),
        "n_frames": int(traj.n_frames),
        **shell_metrics,
        "rdf_peak": polar_peak["peak_height"] or 0.0,
        "rdf_peak_r_angstrom": polar_peak["peak_r_angstrom"] or 0.0,
        "rdf_min1_r_angstrom": polar_peak["min1_r_angstrom"] or 0.0,
        "rdf_carbon_peak": carbon_peak["peak_height"] or 0.0,
        **hbond_metrics,
        **orient_metrics,
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        features_json = output_dir / f"{molecule_id}_features.json"
        rdf_csv = output_dir / f"{molecule_id}_rdf.csv"
        summary_csv = output_dir / f"{molecule_id}_summary.csv"

        with features_json.open("w", encoding="utf-8") as handle:
            json.dump(summary_row, handle, indent=2)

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
                writer.writerow(row)

        with summary_csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(summary_row.keys()))
            writer.writeheader()
            writer.writerow(summary_row)

    return {"summary": summary_row, "rdf": rdf_data}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract hydration fingerprint features from a completed OpenMM trajectory."
    )
    parser.add_argument("--molecule", required=True, choices=["1-propanol", "2-propanol"])
    parser.add_argument("--trajectory", type=Path, required=True, help="Path to production.dcd")
    parser.add_argument("--topology", type=Path, required=True, help="Path to equilibrated.pdb")
    parser.add_argument("--provenance", type=Path, default=None, help="Optional provenance.json")
    parser.add_argument("--output-dir", type=Path, required=True, help="Output folder for CSV/JSON")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    args = parser.parse_args()

    result = extract_features_from_trajectory(
        molecule_id=args.molecule,
        trajectory_path=args.trajectory,
        topology_path=args.topology,
        provenance_path=args.provenance,
        config_path=args.config,
        output_dir=args.output_dir,
    )
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
