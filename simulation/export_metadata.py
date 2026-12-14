"""Timing and cell checks for this project's little-endian OpenMM DCDs."""

import math
import struct
from pathlib import Path

import numpy as np


def dcd_timing(path, first, interval, frames, timestep_fs):
    """Return (stored, physical) terminal steps. ISTART is the first saved step."""
    with Path(path).open("rb") as stream:
        header = stream.read(276)
    # OpenMM writes an 84-byte CORD record, two 80-byte titles and NATOM.
    if (
        len(header) != 276
        or header[:8] != b"\x54\0\0\0CORD"
        or struct.unpack_from("<3i", header, 88) != (84, 164, 2)
        or struct.unpack_from("<i", header, 260)[0] != 164
    ):
        raise ValueError("Expected a little-endian OpenMM DCD")
    n, start, stride, terminal = struct.unpack_from("<4i", header, 8)
    delta, periodic = struct.unpack_from("<fi", header, 44)
    left, atoms, right = struct.unpack_from("<3i", header, 264)
    if (
        (start, stride, n) != (first, interval, frames)
        or min(stride, n, atoms) <= 0
        or periodic != 1
        or (left, right) != (4, 4)
        or not math.isclose(delta * 48.88821, timestep_fs, abs_tol=1e-6)
        or Path(path).stat().st_size != 276 + n * (56 + 3 * (8 + 4 * atoms))
    ):
        raise ValueError(
            "DCD timing, periodic flag or record length disagrees with protocol"
        )
    return terminal, start + (n - 1) * stride


def finish_chunk(path, first, interval, frames, timestep_fs, current_step):
    """Normalize the closed writer's NSTEP before capturing the restart header."""
    stored, actual = dcd_timing(path, first, interval, frames, timestep_fs)
    if actual != current_step:
        raise ValueError("Last DCD sample disagrees with the simulation step")
    if stored != actual:
        with Path(path).open("r+b") as stream:
            stream.seek(20)
            stream.write(struct.pack("<i", actual))


def write_state_pdb(pdb, topology, state, path, unit):
    """PDBFile reads CRYST1 from Topology, while a barostat updates State."""
    vectors = state.getPeriodicBoxVectors()
    topology.setPeriodicBoxVectors(vectors)
    with Path(path).open("w", encoding="utf-8") as stream:
        pdb.writeFile(topology, state.getPositions(), stream)
    box = state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(unit.nanometer)
    return np.diag(box).tolist()


def check_pdb_box(path, expected_nm):
    with Path(path).open(encoding="utf-8") as stream:
        line = next((line for line in stream if line.startswith("CRYST1")), None)
    if not line:
        raise ValueError(f"Missing CRYST1 in {path}")
    lengths = [float(line[i : i + 9]) / 10 for i in (6, 15, 24)]
    angles = [float(line[i : i + 7]) for i in (33, 40, 47)]
    # PDB rounds to 0.001 angstrom. These runs use orthogonal cells.
    if (
        not np.allclose(lengths, expected_nm, atol=0.000050001, rtol=0)
        or angles != [90] * 3
    ):
        raise ValueError(f"Incorrect CRYST1 in {path}")


def validate_production(directory, trajectory, states, provenance):
    """Check production records independently of the equilibration snapshot."""
    p = provenance["preset_parameters"]
    dt = provenance["scientific_parameters"]["timestep_fs"]
    base = p["nvt_steps"] + p["npt_steps"]
    interval = p["dcd_report_interval"]
    total = p["production_steps"]
    frames = total // interval
    terminal, last = dcd_timing(
        directory / "production.dcd", base + interval, interval, frames, dt
    )
    if terminal != last or last != base + total or trajectory.n_frames != frames:
        raise ValueError("DCD terminal step or frame count mismatch")
    steps = base + np.arange(1, frames + 1) * interval
    rows = states.set_index(states.columns[0]).loc[steps]
    if not np.allclose(rows.iloc[:, 0], steps * dt / 1000, atol=1e-6, rtol=0):
        raise ValueError("DCD times disagree with state log")
    if not np.allclose(trajectory.unitcell_angles, 90, atol=1e-4, rtol=0):
        raise ValueError("Expected orthogonal DCD cells")
    lengths = trajectory.unitcell_lengths
    if not np.allclose(lengths, lengths[:, :1], atol=1e-6, rtol=0):
        raise ValueError("Expected cubic DCD cells for this protocol")
    if not np.allclose(
        trajectory.unitcell_volumes, rows["Box Volume (nm^3)"], rtol=2e-6
    ):
        raise ValueError("DCD periodic volumes disagree with state log")
    if not np.allclose(
        trajectory.unitcell_lengths[-1], provenance["final_box_nm"], atol=1e-6, rtol=0
    ):
        raise ValueError("Final periodic vectors disagree with DCD")
    check_pdb_box(directory / "final.pdb", provenance["final_box_nm"])


def validate_export(directory, trajectory, states, provenance):
    """Require both recorded snapshots before extracting a new run."""
    validate_production(directory, trajectory, states, provenance)
    if "equilibrated_box_nm" not in provenance:
        raise ValueError(
            "Missing equilibration box. Preserve legacy topology references unchanged."
        )
    check_pdb_box(directory / "equilibrated.pdb", provenance["equilibrated_box_nm"])
