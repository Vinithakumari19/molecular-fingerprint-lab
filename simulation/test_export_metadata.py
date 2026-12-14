"""Small writer fixtures only. No integrator is stepped and no MD inputs are used."""

import struct
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from simulation.export_metadata import (
    check_pdb_box,
    dcd_timing,
    finish_chunk,
    validate_export,
    write_state_pdb,
)


def fixture_dcd(path):
    # Same little-endian layout as OpenMM 8.2, one atom and four frames.
    header = bytearray(276)
    struct.pack_into("<i4s4i", header, 0, 84, b"CORD", 4, 150, 50, 450)
    struct.pack_into("<fi", header, 44, 2 / 48.88821, 1)
    struct.pack_into("<3i", header, 88, 84, 164, 2)
    struct.pack_into("<4i", header, 260, 164, 4, 1, 4)
    frame = struct.pack("<i6di", 48, 30, 0, 30, 0, 0, 30, 48)
    frame += struct.pack("<ifi", 4, 1.0, 4) * 3
    path.write_bytes(header + frame * 4)


def test_only_terminal_step_changes(tmp_path):
    path = tmp_path / "production.dcd"
    fixture_dcd(path)
    original = path.read_bytes()
    assert dcd_timing(path, 150, 50, 4, 2) == (450, 300)
    with pytest.raises(ValueError, match="simulation step"):
        finish_chunk(path, 150, 50, 4, 2, 350)
    assert path.read_bytes() == original
    finish_chunk(path, 150, 50, 4, 2, 300)
    assert path.read_bytes() == original[:20] + struct.pack("<i", 300) + original[24:]


@pytest.mark.parametrize(
    "params", [(151, 50, 4, 2), (150, 51, 4, 2), (150, 50, 3, 2), (150, 50, 4, 1)]
)
def test_invalid_timing_fails_closed(tmp_path, params):
    path = tmp_path / "production.dcd"
    fixture_dcd(path)
    original = path.read_bytes()
    with pytest.raises(ValueError):
        finish_chunk(path, *params, 300)
    assert original == path.read_bytes()


def test_reject_stale_metadata_before_extraction(tmp_path):
    path = tmp_path / "production.dcd"
    fixture_dcd(path)
    p = {
        "preset_parameters": {
            "nvt_steps": 50,
            "npt_steps": 50,
            "dcd_report_interval": 50,
            "production_steps": 200,
        },
        "scientific_parameters": {"timestep_fs": 2},
        "final_box_nm": [3] * 3,
        "equilibrated_box_nm": [3] * 3,
    }
    tr = SimpleNamespace(
        n_frames=4,
        unitcell_angles=np.full((4, 3), 90.0),
        unitcell_volumes=np.full(4, 27.0),
        unitcell_lengths=np.full((4, 3), 3.0),
    )
    states = pd.DataFrame(
        {
            "Step": [150, 200, 250, 300],
            "Time (ps)": [0.3, 0.4, 0.5, 0.6],
            "Box Volume (nm^3)": [27.0] * 4,
        }
    )
    for name in ["final.pdb", "equilibrated.pdb"]:
        (tmp_path / name).write_text("CRYST1" + "   30.000" * 3 + "  90.00" * 3 + "\n")
    with pytest.raises(ValueError, match="terminal"):
        validate_export(tmp_path, tr, states, p)
    finish_chunk(path, 150, 50, 4, 2, 300)
    validate_export(tmp_path, tr, states, p)
    legacy = dict(p)
    del legacy["equilibrated_box_nm"]
    with pytest.raises(ValueError, match="Missing equilibration box"):
        validate_export(tmp_path, tr, states, legacy)
    tr.unitcell_lengths[1] = [1.5, 6, 3]
    with pytest.raises(ValueError, match="cubic"):
        validate_export(tmp_path, tr, states, p)
    tr.unitcell_lengths[1] = [3] * 3
    for column, error in [("Time (ps)", "times"), ("Box Volume (nm^3)", "volumes")]:
        damaged = states.copy()
        damaged.loc[1, column] += 1
        with pytest.raises(ValueError, match=error):
            validate_export(tmp_path, tr, damaged, p)
    for name in ["equilibrated.pdb", "final.pdb"]:
        pdb = tmp_path / name
        original = pdb.read_bytes()
        pdb.write_text("CRYST1" + "   33.382" * 3 + "  90.00" * 3 + "\n")
        with pytest.raises(ValueError, match="CRYST1"):
            validate_export(tmp_path, tr, states, p)
        pdb.write_bytes(original)


def test_openmm_append_and_state_pdb(tmp_path):
    """Use the actual exporter and a reader when the optional MD stack is present."""
    md = pytest.importorskip("mdtraj")
    pytest.importorskip("openmm")
    from openmm import Vec3, app, unit

    top = app.Topology()
    top.addAtom("C", app.element.carbon, top.addResidue("UNK", top.addChain()))
    top.setUnitCellDimensions(Vec3(4, 4, 4) * unit.nanometer)
    sim = SimpleNamespace(
        topology=top, integrator=SimpleNamespace(getStepSize=lambda: 0.002)
    )
    state = SimpleNamespace(
        getPeriodicBoxVectors=lambda asNumpy=False: unit.Quantity(
            np.eye(3) * 3 if asNumpy else tuple(Vec3(*v) for v in np.eye(3) * 3),
            unit.nanometer,
        ),
        getPositions=lambda asNumpy=False: unit.Quantity(
            np.array([[0.1, 0.2, 0.3]]), unit.nanometer
        ),
    )
    dcd = tmp_path / "production.dcd"
    for chunk in range(2):
        reporter = app.DCDReporter(str(dcd), 50, append=bool(chunk))
        for i in range(2):
            sim.currentStep = 150 + (chunk * 2 + i) * 50
            reporter.report(sim, state)
        reporter._out.close()
        finish_chunk(dcd, 150, 50, (chunk + 1) * 2, 2, sim.currentStep)
        assert dcd_timing(dcd, 150, 50, (chunk + 1) * 2, 2) == (
            sim.currentStep,
            sim.currentStep,
        )
    pdb = tmp_path / "final.pdb"
    assert write_state_pdb(app.PDBFile, top, state, pdb, unit) == [3, 3, 3]
    check_pdb_box(pdb, [3] * 3)
    trajectory = md.load(str(dcd), top=str(pdb))
    assert trajectory.n_frames == 4
    np.testing.assert_allclose(trajectory.unitcell_lengths, 3)
    np.testing.assert_allclose(trajectory.xyz[:, 0, 2], 0.3)
