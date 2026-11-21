import json
import os
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("APPDATA", tempfile.mkdtemp())

from miman_ai.ai import commands  # noqa: E402
from miman_ai.ai.agent import Agent  # noqa: E402
from miman_ai.ai.llm import Reply, _calls_from_text  # noqa: E402
from miman_ai.archicad.client import ArchicadClient  # noqa: E402
from miman_ai.archicad.operations import Operations  # noqa: E402
from miman_ai.config import Settings  # noqa: E402
from miman_ai import quantities as qty  # noqa: E402
from miman_ai.docs.reader import Library, read  # noqa: E402
from miman_ai.vision import plan_reader as pr  # noqa: E402
from tests.archicad_sim import start  # noqa: E402

PORT = 19741
HERE = Path(__file__).parent
EXAMPLE = HERE.parent.parent / "miman-plugin" / "examples" / "exercice_II.miman.json"


@pytest.fixture(scope="module")
def sim():
    srv, model = start(PORT)
    yield model
    srv.shutdown()


@pytest.fixture
def env(sim):
    sim.elements.clear(); sim.selection.clear()
    ac = ArchicadClient(PORT); ac.connect()
    s = Settings(llm_base_url="http://127.0.0.1:9/v1")      # no LLM server: fast paths must still work
    return Agent(s, ac, Operations(ac, s)), sim


@pytest.mark.parametrize("text,tool,arg", [
    ("Zid lia hauteur dyal les murs l 3.20 mètres", "set_wall_height", 3.2),
    ("دير ليا علو الحيوط 3.20 متر", "set_wall_height", 3.2),
    ("Augmente l'épaisseur de la dalle à 25 cm", "set_slab_thickness", 0.25),
    ("Change window height to 1.40 m", "set_opening_size", 1.4),
    ("Set door height to 2.20 m", "set_opening_size", 2.2),
    ("Move the ground floor elevation to +0.15 m", "set_story_level", 0.15),
    ("Set the first-floor level to +3.20 m", "set_story_level", 3.2),
    ("Change a roof slope to 30 degrees", "set_roof_slope", 30.0),
])
def test_multilingual_commands(text, tool, arg):
    r = commands.parse(text)
    assert r and r["tool"] == tool and arg in r["args"].values()


def test_creation_sentences_go_to_the_llm():
    assert commands.parse("Crée 4 murs en rectangle de 10 m par 8 m, épaisseur 25 cm, hauteur 3 m") is None
    assert commands.parse("Crée une dalle de 20 cm") is None


def test_tool_calls_written_as_text():
    calls, _ = _calls_from_text('<tool_call>{"name": "create_slab", "arguments": {"thickness": 20 / 100}}</tool_call>', {"create_slab"})
    assert calls[0].arguments["thickness"] == pytest.approx(0.2)


def test_agent_without_llm_still_runs_commands_and_never_guesses(env):
    ag, sim = env
    t = ag.ask("How many walls are there?")
    assert "0 × Wall" in t.text                                   # read from the model, not invented
    ag.ctx.ops.execute(ag.ctx.ops.rectangle_walls(0, 0, 6, 4, 0.2, 3.0))
    t = ag.ask("Mets la hauteur des murs à 3,20 m")
    assert t.actions and "3.20" in t.actions[0].title
    ag.ctx.ops.execute(t.actions[0])
    assert all(e["details"]["height"] == 3.2 for e in sim.elements.values())
    t = ag.ask("Dessine-moi une maison")                          # needs the LLM, which is off
    assert "local AI server is not running" in t.text and not t.actions


def test_quantities_and_exports(env, tmp_path):
    ag, sim = env
    ops = ag.ctx.ops
    ops.execute(ops.rectangle_walls(0, 0, 10, 8, 0.25, 3.0))
    ops.execute(ops.slab([(0, 0), (10, 0), (10, 8), (0, 8)], 0.20))
    q = qty.takeoff(ops.ac)
    assert q["totals"]["wall_length"] == pytest.approx(35.0)
    assert q["totals"]["wall_area"] == pytest.approx(105.0)
    assert q["totals"]["slab_area"] == pytest.approx(80.0)
    assert q["totals"]["concrete_volume"] == pytest.approx(16.0)
    for ext in ("csv", "xlsx", "pdf"):
        p = qty.export(q, tmp_path / f"q.{ext}")
        assert p.stat().st_size > 200


def test_document_library_with_citations(tmp_path):
    (tmp_path / "cctp.txt").write_text("Lot 2 gros oeuvre. Dalle pleine épaisseur 20 cm.\nMurs en agglos de 20.", encoding="utf-8")
    lib = Library(); lib.add(read(tmp_path / "cctp.txt"))
    hits = lib.search("épaisseur dalle")
    assert hits and hits[0][1].doc == "cctp.txt" and hits[0][1].page == 1


class FakeVision:
    """Stands in for the vision model: returns the plan JSON, like the model's answer."""
    def __init__(self, plan): self.plan = plan
    def chat(self, model, messages, **kw):
        assert any(p.get("type") == "image_url" for p in messages[1]["content"])   # the image is sent
        return Reply(json.dumps(self.plan), [], {})


@pytest.mark.skipif(not EXAMPLE.exists(), reason="example plan missing")
def test_image_to_bim_builds_whole_plan(env, tmp_path):
    ag, sim = env
    plan = json.loads(EXAMPLE.read_text())
    img = tmp_path / "plan.png"
    from PIL import Image
    Image.new("RGB", (50, 50), "white").save(img)
    p = pr.read_plan(FakeVision(plan), "vision", img, ocr_text="7.00 3.80 3.20")
    assert len(p["walls"]) == 15 and len(p["doors"]) == 5
    pr.render_preview(p, tmp_path / "prev.png")
    a = pr.plan_action(ag.ctx.ops, p, story=0, wall_height=3.0)
    ag.ctx.ops.execute(a)
    kinds = [e["type"] for e in sim.elements.values()]
    assert kinds.count("Wall") == 15 and kinds.count("Door") == 5 and kinds.count("Window") == 6
    assert kinds.count("Column") == 9 and kinds.count("Slab") == 1 and kinds.count("Zone") == 6
    assert a.verified, a.verify_notes


def test_scale_to_reference_width(env):
    plan = pr.normalize(json.loads(EXAMPLE.read_text()))
    p = pr.scale_to_width(json.loads(json.dumps(plan)), 14.0)       # pretend the building is 14 m wide
    x0, _, x1, _ = pr.bbox(p)
    assert (x1 - x0) + 0.25 == pytest.approx(14.0, abs=0.02)
