import os
import tempfile

import pytest

os.environ.setdefault("APPDATA", tempfile.mkdtemp())  # keep test logs out of the real profile

from miman_ai.archicad.client import ArchicadClient, ArchicadError  # noqa: E402
from miman_ai.archicad.operations import Operations  # noqa: E402
from miman_ai.config import Settings  # noqa: E402
from tests.archicad_sim import start  # noqa: E402

PORT = 19731


@pytest.fixture(scope="module")
def sim():
    srv, model = start(PORT)
    yield model
    srv.shutdown()


@pytest.fixture
def ops(sim):
    sim.elements.clear(); sim.selection.clear(); sim.calls.clear()
    ac = ArchicadClient(PORT)
    ac.connect()
    return Operations(ac, Settings())


def ok_calls(sim):
    return [c for c, _ in sim.calls]


def test_connect_reads_project(ops):
    i = ops.ac.info
    assert i.archicad_version == "27" and i.tapir_version == "1.9.0"
    assert i.project_name == "Test villa" and "CreateWalls" in i.tapir_commands
    assert [s["name"] for s in ops.ac.stories()["stories"]] == ["RDC", "Etage 1"]


def test_milestone_create_wall_verify_undo(ops, sim):
    a = ops.walls([((0, 0), (5, 0))], thickness=0.25, height=3.0, exterior=True)
    assert "1 wall" in a.title and "5.00 m" in a.preview()
    assert not sim.elements                               # nothing happens before execute (confirmation)
    ops.execute(a)
    assert a.result["errors"] == [] and len(a.result["created"]) == 1
    assert a.verified, a.verify_notes
    el = next(iter(sim.elements.values()))
    assert el["type"] == "Wall" and el["details"]["height"] == 3.0
    assert any(l["name"] == "MIMAN-MURS-EXTERIEURS" for l in sim.layers)
    ops.undo(a)
    assert not sim.elements


def test_full_house_then_modify_and_restore(ops, sim):
    ops.execute(ops.rectangle_walls(0, 0, 10, 8, 0.25, 3.0))
    walls = ops.ac.elements_of_type("Wall")
    assert len(walls) == 4
    ops.execute(ops.slab([(0, 0), (10, 0), (10, 8), (0, 8)], 0.20))
    ops.execute(ops.columns([(0.125, 0.125), (9.875, 0.125)], 0.30, 0.50, 3.0))
    ops.execute(ops.beams([((0.125, 0.125), (9.875, 0.125))], 0.25, 0.45))
    d = ops.openings("door", [{"wall": walls[0]["elementId"], "offset": 2.0, "width": 0.9, "height": 2.1}])
    ops.execute(d); assert d.verified, d.verify_notes
    w = ops.openings("window", [{"wall": walls[1]["elementId"], "offset": 3.0, "width": 1.2, "height": 1.1, "sill": 1.1}])
    ops.execute(w); assert w.verified, w.verify_notes
    r = ops.roof([(0, 0), (10, 0), (10, 8), (0, 8)], 30, 0.25)
    ops.execute(r); assert r.result["errors"] == [], r.result
    r2 = ops.roof([(0, 0), (10, 0), (10, 8), (0, 8)], 15, 0.25, pivot=((0, 0), (10, 0)))
    ops.execute(r2); assert r2.result["errors"] == [], r2.result

    m = ops.set_wall_height(3.20)
    assert "3.20" in m.title and len(m.requests[0][1]["wallsWithDetails"]) == 4
    ops.execute(m)
    assert m.verified, m.verify_notes
    assert all(e["details"]["height"] == 3.2 for e in sim.elements.values() if e["type"] == "Wall")
    ops.undo(m)
    assert all(e["details"]["height"] == 3.0 for e in sim.elements.values() if e["type"] == "Wall")

    s = ops.set_slab_thickness(0.25); ops.execute(s); assert s.verified
    o = ops.set_opening_size("window", height=1.4); ops.execute(o); assert o.verified, o.verify_notes
    st = ops.set_story_level(0, level=0.15); ops.execute(st)
    assert sim.stories[0]["level"] == 0.15
    ops.undo(st); assert sim.stories[0]["level"] == 0.0
    assert sim.saved >= 1                                  # project saved before modifications


def test_selection_targets_only_selected(ops, sim):
    ops.execute(ops.rectangle_walls(0, 0, 4, 4, 0.2, 3.0))
    walls = ops.ac.elements_of_type("Wall")
    sim.selection = [walls[0]["elementId"]["guid"]]
    m = ops.set_wall_height(2.5)
    assert len(m.requests[0][1]["wallsWithDetails"]) == 1


def test_unknown_storey_is_an_error(ops):
    with pytest.raises(ArchicadError):
        ops.slab([(0, 0), (1, 0), (1, 1)], 0.2, story=7)


def test_delete_is_marked_destructive(ops):
    ops.execute(ops.rectangle_walls(0, 0, 4, 4, 0.2, 3.0))
    a = ops.delete(ops.ac.elements_of_type("Wall"), "walls")
    assert a.destructive and "deletes" in a.preview()
