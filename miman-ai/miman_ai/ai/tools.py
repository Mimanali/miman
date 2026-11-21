"""Tools the AI can call. Read-only tools run immediately; tools that change the project return an `Action`
that is shown as a preview and only runs after the user confirms."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..archicad.client import ArchicadError
from ..archicad.operations import Action
from ..config import app_dir
from .. import quantities as qty

PT = {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}}, "required": ["x", "y"]}
SEG = {"type": "object", "properties": {"x1": {"type": "number"}, "y1": {"type": "number"},
                                        "x2": {"type": "number"}, "y2": {"type": "number"}},
       "required": ["x1", "y1", "x2", "y2"]}
STORY = {"type": "integer", "description": "storey index (0 = ground floor). Omit for the current storey."}


def _fn(name, desc, props, req=()):
    return {"type": "function", "function": {"name": name, "description": desc,
                                             "parameters": {"type": "object", "properties": props, "required": list(req)}}}


SCHEMAS = [
    # ---- reading (immediate)
    _fn("get_project_info", "Archicad version, project name, storeys with levels, number of selected elements.", {}),
    _fn("get_selection", "Details (type, storey, dimensions) of the elements selected in Archicad.", {}),
    _fn("count_elements", "Count elements of a type (Wall, Slab, Column, Beam, Door, Window, Roof, Zone, Stair, Object, Lamp).",
        {"element_type": {"type": "string"}, "story": STORY}, ["element_type"]),
    _fn("get_quantities", "Quantity takeoff from the real project: wall length/area/volume, slab area/volume, concrete, "
        "columns, beams, doors, windows, room areas.", {"story": STORY}),
    _fn("export_quantities", "Write the quantity takeoff to a file.",
        {"format": {"type": "string", "enum": ["xlsx", "csv", "pdf"]}, "story": STORY}, ["format"]),
    _fn("search_library", "Search the library parts loaded in the project (only existing parts can be used).",
        {"kind": {"type": "string", "enum": ["Door", "Window", "Lamp", "Object"]}, "contains": {"type": "string"}}, ["kind"]),
    _fn("search_documents", "Search the uploaded documents (PDF, images, DOCX, DXF, IFC); returns passages with [file p.N].",
        {"query": {"type": "string"}}, ["query"]),
    _fn("capture_view", "Save an image of what the current Archicad window shows.", {}),
    # ---- changes (preview + confirmation)
    _fn("create_walls", "Create straight walls from centre-line segments (metres).",
        {"segments": {"type": "array", "items": SEG}, "thickness": {"type": "number"}, "height": {"type": "number"},
         "exterior": {"type": "boolean"}, "story": STORY}, ["segments", "thickness", "height"]),
    _fn("create_rectangle_walls", "Create 4 walls forming a rectangle; x,y = outer bottom-left corner, width/depth = outer size.",
        {"x": {"type": "number"}, "y": {"type": "number"}, "width": {"type": "number"}, "depth": {"type": "number"},
         "thickness": {"type": "number"}, "height": {"type": "number"}, "story": STORY},
        ["width", "depth", "thickness", "height"]),
    _fn("create_slab", "Create a slab from an outline (points in metres).",
        {"points": {"type": "array", "items": PT}, "thickness": {"type": "number"}, "story": STORY}, ["points", "thickness"]),
    _fn("create_columns", "Create rectangular columns at points.",
        {"points": {"type": "array", "items": PT}, "width": {"type": "number"}, "depth": {"type": "number"},
         "height": {"type": "number"}, "story": STORY}, ["points", "width", "depth", "height"]),
    _fn("create_beams", "Create beams along segments.",
        {"segments": {"type": "array", "items": SEG}, "width": {"type": "number"}, "height": {"type": "number"},
         "story": STORY}, ["segments", "width", "height"]),
    _fn("add_openings", "Insert doors or windows in the wall SELECTED in Archicad. offset = distance from the wall start to the opening centre.",
        {"kind": {"type": "string", "enum": ["door", "window"]}, "offsets": {"type": "array", "items": {"type": "number"}},
         "width": {"type": "number"}, "height": {"type": "number"}, "sill": {"type": "number"}},
        ["kind", "offsets", "width", "height"]),
    _fn("create_roof", "Create a roof over an outline. single_plane=true makes a shed roof rising from the first edge.",
        {"points": {"type": "array", "items": PT}, "slope_deg": {"type": "number"}, "thickness": {"type": "number"},
         "single_plane": {"type": "boolean"}, "story": STORY}, ["points", "slope_deg"]),
    _fn("set_wall_height", "Change wall height (selected walls, else all walls of the storey / project).",
        {"height": {"type": "number"}, "story": STORY}, ["height"]),
    _fn("set_slab_thickness", "Change slab thickness (selected slabs, else all of the storey / project).",
        {"thickness": {"type": "number"}, "story": STORY}, ["thickness"]),
    _fn("set_opening_size", "Change width/height/sill of doors or windows (selected, else all).",
        {"kind": {"type": "string", "enum": ["door", "window"]}, "width": {"type": "number"}, "height": {"type": "number"},
         "sill": {"type": "number"}, "story": STORY}, ["kind"]),
    _fn("set_column_size", "Change the section of columns (selected, else all).",
        {"width": {"type": "number"}, "depth": {"type": "number"}, "story": STORY}, ["width", "depth"]),
    _fn("set_roof_slope", "Change the slope of single-plane roofs (selected, else all).", {"angle_deg": {"type": "number"}}, ["angle_deg"]),
    _fn("set_story_level", "Change the elevation (absolute level in metres) and/or name of a storey.",
        {"index": {"type": "integer"}, "level": {"type": "number"}, "name": {"type": "string"}}, ["index"]),
    _fn("add_story", "Add a storey.", {"index": {"type": "integer"}, "level": {"type": "number"}, "name": {"type": "string"}},
        ["index", "level"]),
    _fn("delete_selected", "Delete the elements selected in Archicad (always asks for confirmation).", {}),
    _fn("build_plan_from_file", "Read an uploaded plan image/PDF with the vision model and build it in Archicad "
        "(walls, doors, windows, columns, slab, rooms). Give the outer building width if the drawing has no readable scale.",
        {"file_name": {"type": "string"}, "page": {"type": "integer"}, "wall_height": {"type": "number"},
         "exterior_thickness": {"type": "number"}, "interior_thickness": {"type": "number"},
         "slab_thickness": {"type": "number"}, "reference_width": {"type": "number"}, "story": STORY}, ["file_name"]),
]
ACTION_TOOLS = {s["function"]["name"] for s in SCHEMAS[8:]}


class ToolContext:
    def __init__(self, client, ops, library, llm=None, settings=None):
        self.ac, self.ops, self.library, self.llm, self.settings = client, ops, library, llm, settings
        self.last_plan = None
        self.files_written: list[Path] = []


def run(ctx: ToolContext, name: str, args: dict):
    """Returns (text_result_for_the_model, Action|None)."""
    if "__invalid_json__" in args:
        return f"Error: the arguments were not valid JSON: {args['__invalid_json__'][:200]}", None
    f = globals().get("t_" + name)
    if not f:
        return f"Error: unknown tool {name}", None
    try:
        r = f(ctx, **args)
    except TypeError as e:
        return f"Error: wrong arguments for {name}: {e}", None
    except ArchicadError as e:
        return f"Archicad: {e}", None
    except Exception as e:
        return f"Error in {name}: {e}", None
    if isinstance(r, Action):
        return f"PREPARED, waiting for the user's confirmation: {r.title}", r
    return (r if isinstance(r, str) else json.dumps(r, ensure_ascii=False, default=str))[:8000], None


def _need(ctx):
    ctx.ac.ensure()


# ------------------------------------------------------------------ reading tools
def t_get_project_info(ctx):
    _need(ctx)
    i = ctx.ac.info
    st = ctx.ac.stories()
    return {"archicad": i.archicad_version, "build": i.build, "tapir": i.tapir_version, "project": i.project_name or "(untitled)",
            "current_storey": st.get("actStory"), "storeys": [{"index": s["index"], "name": s.get("name"), "level_m": s["level"],
                                                               "height_m": s.get("height")} for s in st["stories"]],
            "selected_elements": len(ctx.ac.selected())}


def t_get_selection(ctx):
    _need(ctx)
    sel = ctx.ac.selected()
    out = []
    for d in ctx.ac.details(sel)[:50]:
        x = d.get("details", {}) or {}
        keep = {k: x[k] for k in ("height", "begThickness", "thickness", "width", "depth", "sillHeight", "level", "name",
                                  "begCoordinate", "endCoordinate", "angle") if k in x}
        out.append({"type": d.get("type"), "storey": d.get("floorIndex"), **keep})
    return {"count": len(sel), "elements": out}


def t_count_elements(ctx, element_type, story=None):
    _need(ctx)
    els = ctx.ac.elements_of_type(element_type[:1].upper() + element_type[1:])
    if story is not None:
        els = [e for e, d in zip(els, ctx.ac.details(els)) if d.get("floorIndex") == story]
    return {"type": element_type, "storey": story if story is not None else "all", "count": len(els)}


def t_get_quantities(ctx, story=None):
    _need(ctx)
    q = qty.takeoff(ctx.ac, story)
    return qty.summary_text(q)


def t_export_quantities(ctx, format, story=None):
    _need(ctx)
    q = qty.takeoff(ctx.ac, story)
    p = qty.export(q, app_dir() / "reports" / f"quantites_{time.strftime('%Y%m%d_%H%M%S')}.{format}")
    ctx.files_written.append(p)
    return f"Saved {p}\n" + qty.summary_text(q)


def t_search_library(ctx, kind, contains=""):
    _need(ctx)
    parts = ctx.ac.library_parts(kind, contains)
    if not parts:
        return f"No {kind} library part containing '{contains}' is loaded in this project."
    return {"kind": kind, "found": len(parts), "parts": parts[:40]}


def t_search_documents(ctx, query):
    hits = ctx.library.search(query, 6)
    if not hits:
        return "Nothing found in the uploaded documents." if ctx.library.docs else "No document uploaded."
    return "\n".join(f"[{c.doc} p.{c.page}{' OCR' if c.source == 'ocr' else ''}] …{snip}…" for s, c, snip in hits)


def t_capture_view(ctx):
    _need(ctx)
    p = app_dir() / "reports" / f"vue_{time.strftime('%Y%m%d_%H%M%S')}.png"
    ctx.ac.save_window_image(str(p))
    ctx.files_written.append(p)
    return f"Saved the current Archicad window to {p}"


# ------------------------------------------------------------------ change tools (return Actions)
def _segs(segments):
    return [((s["x1"], s["y1"]), (s["x2"], s["y2"])) for s in segments]


def _pts(points):
    return [(p["x"], p["y"]) for p in points]


def _check(**kv):
    for k, (v, lo, hi) in kv.items():
        if v is None:
            continue
        if not lo <= v <= hi:
            raise ValueError(f"{k} = {v} m looks wrong (expected between {lo} and {hi} m). Units are metres.")


def t_create_walls(ctx, segments, thickness, height, exterior=False, story=None):
    _need(ctx); _check(thickness=(thickness, 0.03, 1.5), height=(height, 0.3, 30))
    return ctx.ops.walls(_segs(segments), thickness, height, story, exterior)


def t_create_rectangle_walls(ctx, width, depth, thickness, height, x=0.0, y=0.0, story=None):
    _need(ctx); _check(thickness=(thickness, 0.03, 1.5), height=(height, 0.3, 30))
    return ctx.ops.rectangle_walls(x, y, width, depth, thickness, height, story)


def t_create_slab(ctx, points, thickness, story=None):
    _need(ctx); _check(thickness=(thickness, 0.05, 2))
    return ctx.ops.slab(_pts(points), thickness, story)


def t_create_columns(ctx, points, width, depth, height, story=None):
    _need(ctx); _check(width=(width, 0.1, 3), depth=(depth, 0.1, 3), height=(height, 0.3, 30))
    return ctx.ops.columns(_pts(points), width, depth, height, story)


def t_create_beams(ctx, segments, width, height, story=None):
    _need(ctx); _check(width=(width, 0.1, 2), height=(height, 0.1, 3))
    return ctx.ops.beams(_segs(segments), width, height, story)


def t_add_openings(ctx, kind, offsets, width, height, sill=None):
    _need(ctx)
    sel = ctx.ac.selected()
    walls = [e for e, d in zip(sel, ctx.ac.details(sel)) if d.get("type") == "Wall"]
    if not walls:
        return "Select the wall in Archicad first, then ask again."
    return ctx.ops.openings(kind, [{"wall": walls[0]["elementId"], "offset": o, "width": width, "height": height,
                                    "sill": sill if sill is not None else (0.0 if kind == "door" else 1.0)} for o in offsets])


def t_create_roof(ctx, points, slope_deg, thickness=0.25, single_plane=False, story=None):
    _need(ctx)
    pts = _pts(points)
    return ctx.ops.roof(pts, slope_deg, thickness, story, pivot=(pts[0], pts[1]) if single_plane else None)


def t_set_wall_height(ctx, height, story=None):
    _need(ctx); _check(height=(height, 0.3, 30))
    return ctx.ops.set_wall_height(height, story=story)


def t_set_slab_thickness(ctx, thickness, story=None):
    _need(ctx); _check(thickness=(thickness, 0.05, 2))
    return ctx.ops.set_slab_thickness(thickness, story=story)


def t_set_opening_size(ctx, kind, width=None, height=None, sill=None, story=None):
    _need(ctx)
    if width is None and height is None and sill is None:
        return "Say which size to change (width, height or sill)."
    return ctx.ops.set_opening_size(kind, width, height, sill, story=story)


def t_set_column_size(ctx, width, depth, story=None):
    _need(ctx)
    return ctx.ops.set_column_size(width, depth, story=story)


def t_set_roof_slope(ctx, angle_deg):
    _need(ctx)
    return ctx.ops.set_roof_slope(angle_deg)


def t_set_story_level(ctx, index, level=None, name=None):
    _need(ctx)
    return ctx.ops.set_story_level(index, level, name)


def t_add_story(ctx, index, level, name=None):
    _need(ctx)
    return ctx.ops.set_story_level(index, level, name, new_story=True)


def t_delete_selected(ctx):
    _need(ctx)
    sel = ctx.ac.selected()
    if not sel:
        return "Nothing is selected in Archicad."
    return ctx.ops.delete(sel, "selected element(s)")


def t_build_plan_from_file(ctx, file_name, page=1, wall_height=None, exterior_thickness=None, interior_thickness=None,
                           slab_thickness=None, reference_width=None, story=None):
    from ..vision import plan_reader as pr
    _need(ctx)
    doc = next((d for d in ctx.library.docs if d.path.name.lower() == file_name.lower()
                or file_name.lower() in d.path.name.lower()), None)
    if not doc:
        return f"No uploaded file named '{file_name}'. Uploaded: {', '.join(d.path.name for d in ctx.library.docs) or 'none'}"
    img = doc.page_images.get(page)
    if not img:
        return f"{doc.path.name} has no page {page} that can be read as a drawing."
    ocr = next((c.text for c in doc.chunks if c.page == page and c.source == "ocr"), None)
    plan = pr.read_plan(ctx.llm, ctx.settings.vision_model, img, ocr_text=ocr)
    if reference_width:
        plan = pr.scale_to_width(plan, reference_width)
    if not plan["walls"]:
        return "The vision model found no walls in this drawing. " + "; ".join(plan.get("warnings", []))
    ctx.last_plan = plan
    prev = pr.render_preview(plan, app_dir() / "plans" / f"apercu_{doc.path.stem}_p{page}.png")
    ctx.files_written.append(prev)
    s = ctx.settings
    a = pr.plan_action(ctx.ops, plan, story, wall_height or s.default_wall_height, exterior_thickness,
                       interior_thickness, slab_thickness if slab_thickness is not None else s.default_slab_thickness)
    a.lines.append(f"preview image: {prev}")
    return a
