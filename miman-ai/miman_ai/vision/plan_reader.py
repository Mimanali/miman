"""Image / PDF plan → structured geometry → Archicad elements.

1. The page is rendered and OCR'd (offline) to collect the printed dimension strings.
2. The local vision model (e.g. Qwen2.5-VL in Ollama) reads the image together with that OCR text and returns
   the plan model (walls on centre lines, openings, columns, rooms, lighting symbols) as JSON.
3. The geometry is cleaned (walls squared, corners joined, partitions extended to the wall they meet).
4. If the user gives a reference dimension (e.g. "the overall width is 7.00 m") the plan is scaled to it.
5. A preview image is drawn; only after confirmation is the plan built in Archicad.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

from ..ai.llm import LocalLLM, image_part
from ..archicad.operations import LAYERS, Action, Operations, _xy
from ..docs.reader import find_dimensions, ocr_image
from . import plan_core as core

log = logging.getLogger("miman.vision")
normalize, sanitize, summary, parse_answer = core.normalize, core.sanitize, core.summary, core.parse_answer
PLAN_SCHEMA, SYSTEM = core.PLAN_SCHEMA, core.SYSTEM


def read_plan(llm: LocalLLM, model: str, image: Path, notes: str = "", ocr_text: str | None = None) -> dict:
    if ocr_text is None:
        try:
            ocr_text = ocr_image(Path(image))
        except Exception as e:
            log.warning("OCR failed: %s", e); ocr_text = ""
    dims = find_dimensions(ocr_text)
    prompt = ("Convert this floor plan into the structured model."
              + (f"\nText read on the drawing by OCR (use it for the dimensions): {ocr_text[:3000]}" if ocr_text else "")
              + (f"\nDimension values found: {', '.join(dims[:80])}" if dims else "")
              + (f"\nNotes from the architect: {notes}" if notes else "")
              + "\nNever invent a dimension that is not readable: if you must estimate, say so in warnings.")
    reply = llm.chat(model, [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": [image_part(image), {"type": "text", "text": prompt}]}],
                     json_schema=PLAN_SCHEMA, temperature=0.1, max_tokens=12000)
    plan = parse_answer(reply.text)
    if not dims:
        plan["warnings"].append("No dimension could be read on the drawing: give a reference dimension "
                                "(e.g. 'the overall width is 7.00 m') before building.")
    return normalize(plan)


def bbox(plan) -> tuple[float, float, float, float]:
    pts = [p for w in plan["walls"] for p in (w["start"], w["end"])]
    if not pts:
        return 0, 0, 0, 0
    xs, ys = [p["x"] for p in pts], [p["y"] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def rescale(plan: dict, factor: float) -> dict:
    """Uniform scale about the origin (used with a reference dimension). Thicknesses are kept."""
    def s(p):
        p["x"] *= factor; p["y"] *= factor
    for w in plan["walls"]:
        s(w["start"]); s(w["end"])
    for k in ("doors", "windows"):
        for o in plan[k]:
            s(o["center"]); o["offset"] = o.get("offset", 0) * factor
    for c in plan["columns"]:
        s(c["center"])
    for r in plan["rooms"]:
        for p in r["polygon"]:
            s(p)
    for f in plan["fixtures"]:
        s(f["position"])
    for r in plan["rails"]:
        for p in r["points"]:
            s(p)
    plan["warnings"].append(f"Scaled ×{factor:.4f} to the reference dimension.")
    return plan


def scale_to_width(plan: dict, width_m: float) -> dict:
    x0, _, x1, _ = bbox(plan)
    ext = max((w["thickness"] for w in plan["walls"] if w["exterior"]), default=0)
    cl = x1 - x0                   # outer width = centre-line width + one exterior thickness (thickness is kept)
    return rescale(plan, (width_m - ext) / cl) if cl > 0 else plan


def plan_action(ops: Operations, plan: dict, story: int | None = None, wall_height: float = 3.0,
                ext_thickness: float | None = None, int_thickness: float | None = None,
                slab_thickness: float | None = 0.20, zones: bool = True, origin=(0.0, 0.0)) -> Action:
    """One confirmable action that builds the whole plan (walls, then doors/windows in those walls, columns,
    slab, zones)."""
    story = ops._story(story)
    level = ops.ac.story_by_index(story)["level"]
    ox, oy = origin
    P = lambda p: {"x": p["x"] + ox, "y": p["y"] + oy}
    walls = plan["walls"]
    for w in walls:
        if w["exterior"] and ext_thickness:
            w["thickness"] = ext_thickness
        if not w["exterior"] and int_thickness:
            w["thickness"] = int_thickness
    wall_data = [{"begCoordinate": P(w["start"]), "endCoordinate": P(w["end"]), "floorIndex": story,
                  "zCoordinate": 0.0, "height": wall_height, "thickness": w["thickness"], "structureType": "Basic",
                  "referenceLineLocation": "Center", "_layer": LAYERS["wall_ext" if w["exterior"] else "wall_int"]}
                 for w in walls]
    index = {w["id"]: i for i, w in enumerate(walls)}

    def openings(kind):
        items = plan["doors" if kind == "door" else "windows"]
        cmd, key = ("CreateDoors", "doorsData") if kind == "door" else ("CreateWindows", "windowsData")

        def build(steps):
            wall_ids = steps[0]
            out = []
            for o in items:
                i = index.get(o["wall_id"])
                if i is None or i >= len(wall_ids) or not wall_ids[i]:
                    continue
                out.append({"ownerWallId": wall_ids[i], "centerOffset": o["offset"], "width": o["width"],
                            "height": o["height"], "sillHeight": o.get("sill_height", 0.0), "_layer": LAYERS[kind]})
            return {key: out}
        return cmd, build

    reqs: list = [("CreateWalls", {"wallsData": wall_data}), openings("door"), openings("window"),
                  ("CreateColumns", {"columnsData": [{
                      "coordinates": {**P(c["center"]), "z": level}, "floorIndex": story, "height": wall_height,
                      "width": c["width"], "depth": c["depth"], "circleBased": False, "coreAnchor": "Center",
                      "_layer": LAYERS["column"]} for c in plan["columns"]]})]
    outline = core._outer_outline(plan) if slab_thickness else None
    if outline:
        reqs.append(("CreateSlabs", {"slabsData": [{"level": level, "floorIndex": story, "thickness": slab_thickness,
                                                    "referencePlaneLocation": "Top", "polygonCoordinates": [P(p) for p in outline],
                                                    "_layer": LAYERS["slab"]}]}))
    if zones and plan["rooms"]:
        reqs.append(("CreateZones", {"zonesData": [{
            "name": r["name"], "numberStr": str(i + 1), "floorIndex": story, "allowOverlap": True,
            "stampPosition": P({"x": sum(p["x"] for p in r["polygon"]) / len(r["polygon"]),
                                "y": sum(p["y"] for p in r["polygon"]) / len(r["polygon"])}),
            "geometry": {"polygonCoordinates": [P(p) for p in r["polygon"]]}, "_layer": LAYERS["zone"]}
            for i, r in enumerate(plan["rooms"])]}))
    x0, y0, x1, y1 = bbox(plan)
    expect = ([{"type": "Wall", "height": wall_height} for _ in walls] + [{"type": "Door"} for _ in plan["doors"]]
              + [{"type": "Window"} for _ in plan["windows"]] + [{"type": "Column"} for _ in plan["columns"]]
              + ([{"type": "Slab"}] if outline else []) + ([{"type": "Zone"} for _ in plan["rooms"]] if zones else []))
    return Action(
        title=f"Build the plan '{plan.get('title', '')}' on storey {story}",
        lines=[summary(plan), f"footprint ≈ {x1 - x0 + 0.25:.2f} × {y1 - y0 + 0.25:.2f} m, wall height {wall_height:.2f} m",
               "slab: " + (f"{slab_thickness * 100:.0f} cm under the outline" if outline else "none")]
              + [f"⚠ {w}" for w in plan.get("warnings", [])[:8]],
        requests=reqs, expect=expect)


def render_preview(plan: dict, out: Path, size: int = 900) -> Path:
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = bbox(plan)
    if x1 <= x0:
        x1, y1 = x0 + 1, y0 + 1
    pad = 40
    s = (size - 2 * pad) / max(x1 - x0, y1 - y0)
    W, H = int((x1 - x0) * s + 2 * pad), int((y1 - y0) * s + 2 * pad)
    im = Image.new("RGB", (W, H), (11, 22, 41)); d = ImageDraw.Draw(im)
    T = lambda p: (pad + (p["x"] - x0) * s, H - pad - (p["y"] - y0) * s)
    for r in plan["rooms"]:
        d.polygon([T(p) for p in r["polygon"]], fill=(22, 40, 70))
        cx = sum(p["x"] for p in r["polygon"]) / len(r["polygon"]); cy = sum(p["y"] for p in r["polygon"]) / len(r["polygon"])
        d.text(T({"x": cx, "y": cy}), r["name"], fill=(220, 200, 140), anchor="mm")
    for w in plan["walls"]:
        d.line([T(w["start"]), T(w["end"])], fill=(230, 230, 235) if w["exterior"] else (160, 170, 185),
               width=max(2, int(w["thickness"] * s)))
    by = {w["id"]: w for w in plan["walls"]}
    for k, col in (("doors", (212, 160, 60)), ("windows", (90, 170, 255))):
        for o in plan[k]:
            w = by.get(o["wall_id"])
            if not w:
                continue
            L = math.dist((w["start"]["x"], w["start"]["y"]), (w["end"]["x"], w["end"]["y"]))
            ux, uy = (w["end"]["x"] - w["start"]["x"]) / L, (w["end"]["y"] - w["start"]["y"]) / L
            c = (w["start"]["x"] + ux * o["offset"], w["start"]["y"] + uy * o["offset"])
            a = {"x": c[0] - ux * o["width"] / 2, "y": c[1] - uy * o["width"] / 2}
            b = {"x": c[0] + ux * o["width"] / 2, "y": c[1] + uy * o["width"] / 2}
            d.line([T(a), T(b)], fill=col, width=max(3, int(w["thickness"] * s)))
    for c in plan["columns"]:
        a = T({"x": c["center"]["x"] - c["width"] / 2, "y": c["center"]["y"] - c["depth"] / 2})
        b = T({"x": c["center"]["x"] + c["width"] / 2, "y": c["center"]["y"] + c["depth"] / 2})
        d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], fill=(0, 0, 0), outline=(212, 175, 55))
    for f in plan["fixtures"]:
        x, y = T(f["position"]); d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(255, 90, 90), width=2)
    im.save(out)
    return out
