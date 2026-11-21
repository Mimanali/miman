"""BIM operations on the open Archicad project.

Every change is first built as an `Action` (what will happen, in words, plus the exact Tapir requests).
The UI shows it, the user confirms, then `execute()` runs it, `verify()` reads the result back from
Archicad and compares it, and `undo_info` keeps what is needed to revert it (created element ids to
delete, or previous values to restore). Units: metres and radians, as the Archicad API uses.
"""
from __future__ import annotations

import json
import logging
import math
import time
import uuid
from dataclasses import dataclass, field

from ..config import app_dir
from .client import ArchicadClient, ArchicadError

log = logging.getLogger("miman.ops")

LAYERS = {
    "wall_ext": "MIMAN-MURS-EXTERIEURS", "wall_int": "MIMAN-CLOISONS", "slab": "MIMAN-DALLES",
    "column": "MIMAN-POTEAUX", "beam": "MIMAN-POUTRES", "door": "MIMAN-PORTES", "window": "MIMAN-FENETRES",
    "roof": "MIMAN-TOITURES", "zone": "MIMAN-ZONES", "light": "MIMAN-ECLAIRAGE", "line": "MIMAN-2D",
}


@dataclass
class Action:
    title: str                                   # short, shown in the preview
    lines: list[str]                             # human-readable details of every change
    requests: list[tuple[str, dict]]             # (Tapir command, parameters), run in order
    kind: str = "create"                         # create | modify | delete | project
    destructive: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    result: dict = field(default_factory=dict)
    undo_info: dict = field(default_factory=dict)
    verified: bool | None = None
    verify_notes: list[str] = field(default_factory=list)
    expect: list[dict] = field(default_factory=list)   # expected values per created/modified element
    # optional callback that fills `requests` lazily (e.g. doors need the ids of walls created just before)
    resolver: object = None

    def preview(self) -> str:
        warn = "\n⚠ This deletes or replaces existing elements." if self.destructive else ""
        return f"{self.title}\n" + "\n".join(f"  • {l}" for l in self.lines) + warn


def _xy(p):
    return {"x": float(p[0]), "y": float(p[1])}


def _ids(res) -> list:
    return [e.get("elementId") for e in res.get("elements", [])]


class Operations:
    def __init__(self, client: ArchicadClient, settings=None):
        self.ac = client
        self.settings = settings
        self.history: list[Action] = []

    # ================================================================== builders (no change yet)
    def walls(self, segments: list[tuple[tuple[float, float], tuple[float, float]]], thickness: float,
              height: float, story: int | None = None, exterior: bool = False, bottom_offset: float = 0.0) -> Action:
        story = self._story(story)
        lay = LAYERS["wall_ext" if exterior else "wall_int"]
        data = [{"begCoordinate": _xy(a), "endCoordinate": _xy(b), "floorIndex": story, "zCoordinate": bottom_offset,
                 "height": height, "thickness": thickness, "structureType": "Basic",
                 "referenceLineLocation": "Center", "_layer": lay} for a, b in segments]
        total = sum(math.dist(a, b) for a, b in segments)
        return Action(
            title=f"Create {len(segments)} wall(s), {thickness * 100:.0f} cm thick, {height:.2f} m high, storey {story}",
            lines=[f"wall {i + 1}: ({a[0]:.2f}, {a[1]:.2f}) → ({b[0]:.2f}, {b[1]:.2f}) m, length {math.dist(a, b):.2f} m"
                   for i, (a, b) in enumerate(segments)] + [f"total length {total:.2f} m, layer {lay}"],
            requests=[("CreateWalls", {"wallsData": data})],
            expect=[{"type": "Wall", "height": height, "thickness": thickness, "beg": a, "end": b} for a, b in segments])

    def rectangle_walls(self, x: float, y: float, width: float, depth: float, thickness: float, height: float,
                        story: int | None = None, exterior: bool = True) -> Action:
        """Closed rectangle of walls whose OUTER faces are x..x+width, y..y+depth (centre lines inset by t/2)."""
        h = thickness / 2
        p = [(x + h, y + h), (x + width - h, y + h), (x + width - h, y + depth - h), (x + h, y + depth - h)]
        a = self.walls([(p[i], p[(i + 1) % 4]) for i in range(4)], thickness, height, story, exterior)
        a.title = f"Create a {width:.2f} × {depth:.2f} m rectangle of walls ({thickness * 100:.0f} cm, {height:.2f} m)"
        return a

    def slab(self, polygon: list[tuple[float, float]], thickness: float, story: int | None = None,
             top_offset: float = 0.0) -> Action:
        story = self._story(story)
        level = self.ac.story_by_index(story)["level"] + top_offset
        area = _area(polygon)
        return Action(
            title=f"Create a slab {thickness * 100:.0f} cm thick, {area:.2f} m², top at {level:+.2f} m",
            lines=[f"outline: " + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in polygon), f"storey {story}"],
            requests=[("CreateSlabs", {"slabsData": [{
                "level": level, "floorIndex": story, "thickness": thickness, "referencePlaneLocation": "Top",
                "polygonCoordinates": [_xy(p) for p in polygon], "_layer": LAYERS["slab"]}]})],
            expect=[{"type": "Slab", "thickness": thickness}])

    def columns(self, centers: list[tuple[float, float]], width: float, depth: float, height: float,
                story: int | None = None) -> Action:
        story = self._story(story)
        level = self.ac.story_by_index(story)["level"]
        return Action(
            title=f"Create {len(centers)} column(s) {width * 100:.0f} × {depth * 100:.0f} cm, {height:.2f} m high",
            lines=[f"column at ({x:.2f}, {y:.2f})" for x, y in centers],
            requests=[("CreateColumns", {"columnsData": [{
                "coordinates": {"x": x, "y": y, "z": level}, "floorIndex": story, "height": height,
                "width": width, "depth": depth, "circleBased": False, "coreAnchor": "Center",
                "_layer": LAYERS["column"]} for x, y in centers]})],
            expect=[{"type": "Column", "height": height} for _ in centers])

    def beams(self, segments, width: float, height: float, story: int | None = None, top_offset: float | None = None) -> Action:
        story = self._story(story)
        st = self.ac.story_by_index(story)
        z = st["level"] + (top_offset if top_offset is not None else (st.get("height") or 3.0))
        return Action(
            title=f"Create {len(segments)} beam(s) {width * 100:.0f} × {height * 100:.0f} cm",
            lines=[f"beam ({a[0]:.2f}, {a[1]:.2f}) → ({b[0]:.2f}, {b[1]:.2f}), reference at {z:+.2f} m" for a, b in segments],
            requests=[("CreateBeams", {"beamsData": [{
                "begCoordinate": _xy(a), "endCoordinate": _xy(b), "zCoordinate": z, "floorIndex": story,
                "width": width, "height": height, "_layer": LAYERS["beam"]} for a, b in segments]})],
            expect=[{"type": "Beam"} for _ in segments])

    def openings(self, kind: str, items: list[dict]) -> Action:
        """kind 'door'|'window'. items: {wall: elementId, offset, width, height, sill}. Offset = distance from the
        wall's start point to the opening centre."""
        cmd, key = ("CreateDoors", "doorsData") if kind == "door" else ("CreateWindows", "windowsData")
        data = [{"ownerWallId": it["wall"], "centerOffset": it["offset"], "width": it["width"],
                 "height": it["height"], "sillHeight": it.get("sill", 0.0), "_layer": LAYERS[kind]} for it in items]
        return Action(
            title=f"Insert {len(items)} {kind}(s)",
            lines=[f"{kind} {it['width']:.2f} × {it['height']:.2f} m" + (f", sill {it.get('sill', 0):.2f} m" if kind == 'window' else "")
                   + f", centre {it['offset']:.2f} m from the wall start" for it in items],
            requests=[(cmd, {key: data})],
            expect=[{"type": kind.capitalize(), "width": it["width"], "height": it["height"]} for it in items])

    def roof(self, polygon, angle_deg: float, thickness: float, story: int | None = None, pivot=None) -> Action:
        story = self._story(story)
        st = self.ac.story_by_index(story)
        level = st["level"] + (st.get("height") or 3.0)
        d = {"level": level, "floorIndex": story, "thickness": thickness,
             "polygonCoordinates": [_xy(p) for p in polygon], "_layer": LAYERS["roof"]}
        if pivot:   # single-plane roof rising on the left of pivot[0] -> pivot[1]
            d["pivotLine"] = {"begCoordinate": _xy(pivot[0]), "endCoordinate": _xy(pivot[1])}
            d["angle"] = math.radians(angle_deg)
        else:       # multi-plane (hip) roof: every edge rises at this slope up to the ridge
            d["levels"] = [{"levelHeight": 10.0, "levelAngle": math.radians(angle_deg)}]
        return Action(title=f"Create a roof, slope {angle_deg:.0f}°, {thickness * 100:.0f} cm, base at {level:+.2f} m",
                      lines=[f"footprint {_area(polygon):.2f} m²", "single plane" if pivot else "multi-plane (hip)"],
                      requests=[("CreateRoofs", {"roofsData": [d]})], expect=[{"type": "Roof"}])

    # ------------------------------------------------------------------ modifications
    def set_wall_height(self, height: float, elements: list[dict] | None = None, story: int | None = None) -> Action:
        targets = self._targets("Wall", elements, story)
        old = self._details_map(targets)
        return Action(
            title=f"Set the height of {len(targets)} wall(s) to {height:.2f} m",
            lines=[f"wall {i + 1}: {old.get(_g(t), {}).get('height', '?')} m → {height:.2f} m" for i, t in enumerate(targets)],
            requests=[("ModifyWalls", {"wallsWithDetails": [{"elementId": t["elementId"], "height": height} for t in targets]})],
            kind="modify",
            undo_info={"command": "ModifyWalls", "key": "wallsWithDetails",
                       "items": [{"elementId": t["elementId"], "height": old[_g(t)]["height"]} for t in targets if "height" in old.get(_g(t), {})]},
            expect=[{"guid": _g(t), "height": height} for t in targets])

    def set_slab_thickness(self, thickness: float, elements=None, story=None) -> Action:
        targets = self._targets("Slab", elements, story)
        old = self._details_map(targets)
        return Action(
            title=f"Set the thickness of {len(targets)} slab(s) to {thickness * 100:.0f} cm",
            lines=[f"slab {i + 1}: {old.get(_g(t), {}).get('thickness', '?')} m → {thickness:.3f} m" for i, t in enumerate(targets)],
            requests=[("ModifySlabs", {"slabsWithDetails": [{"elementId": t["elementId"], "thickness": thickness} for t in targets]})],
            kind="modify",
            undo_info={"command": "ModifySlabs", "key": "slabsWithDetails",
                       "items": [{"elementId": t["elementId"], "thickness": old[_g(t)]["thickness"]} for t in targets if "thickness" in old.get(_g(t), {})]},
            expect=[{"guid": _g(t), "thickness": thickness} for t in targets])

    def set_opening_size(self, kind: str, width: float | None = None, height: float | None = None,
                         sill: float | None = None, elements=None, story=None) -> Action:
        etype = "Door" if kind == "door" else "Window"
        cmd, key = ("ModifyDoors", "doorsWithDetails") if kind == "door" else ("ModifyWindows", "windowsWithDetails")
        targets = self._targets(etype, elements, story)
        old = self._details_map(targets)
        change = {k: v for k, v in (("width", width), ("height", height), ("sillHeight", sill)) if v is not None}
        return Action(
            title=f"Change {len(targets)} {kind}(s): " + ", ".join(f"{k} {v:.2f} m" for k, v in change.items()),
            lines=[f"{kind} {i + 1}: " + ", ".join(f"{k} {old.get(_g(t), {}).get(k, '?')} → {v:.2f}" for k, v in change.items())
                   for i, t in enumerate(targets)],
            requests=[(cmd, {key: [{"elementId": t["elementId"], **change} for t in targets]})], kind="modify",
            undo_info={"command": cmd, "key": key, "items": [
                {"elementId": t["elementId"], **{k: old[_g(t)][k] for k in change if k in old.get(_g(t), {})}} for t in targets]},
            expect=[{"guid": _g(t), **change} for t in targets])

    def set_column_size(self, width: float, depth: float, elements=None, story=None) -> Action:
        targets = self._targets("Column", elements, story)
        return Action(title=f"Set {len(targets)} column(s) to {width * 100:.0f} × {depth * 100:.0f} cm",
                      lines=[f"{len(targets)} column(s)"], kind="modify",
                      requests=[("ModifyColumns", {"columnsWithDetails": [
                          {"elementId": t["elementId"], "width": width, "depth": depth} for t in targets]})])

    def set_roof_slope(self, angle_deg: float, elements=None, story=None) -> Action:
        targets = self._targets("Roof", elements, story)
        return Action(title=f"Set the slope of {len(targets)} roof(s) to {angle_deg:.0f}°", lines=["single-plane roofs only"],
                      kind="modify", requests=[("ModifyRoofs", {"roofsWithDetails": [
                          {"elementId": t["elementId"], "angle": math.radians(angle_deg)} for t in targets]})])

    def set_story_level(self, index: int, level: float | None = None, name: str | None = None,
                        new_story: bool = False) -> Action:
        st = self.ac.stories()["stories"]
        new = [{"index": s["index"], "level": s["level"], "name": s.get("name", ""),
                "dispOnSections": s.get("dispOnSections", True)} for s in st]
        if new_story:
            new.append({"index": index, "level": level, "name": name or f"Niveau {index}", "dispOnSections": True})
            line = f"new storey {index} '{name or ''}' at {level:+.2f} m"
        else:
            s = next((s for s in new if s["index"] == index), None)
            if not s:
                raise ArchicadError(f"No storey {index}.")
            line = f"storey {index} '{s['name']}': {s['level']:+.2f} m → {level if level is not None else s['level']:+.2f} m"
            if level is not None:
                s["level"] = level
            if name:
                s["name"] = name
        return Action(title="Change the storey structure", lines=[line], kind="project",
                      requests=[("SetStories", {"stories": sorted(new, key=lambda s: s["index"])})],
                      undo_info={"command": "SetStories", "stories": [
                          {"index": s["index"], "level": s["level"], "name": s.get("name", ""),
                           "dispOnSections": s.get("dispOnSections", True)} for s in st]})

    def delete(self, elements: list[dict], label: str = "elements") -> Action:
        return Action(title=f"Delete {len(elements)} {label}", lines=[f"{len(elements)} element(s) will be removed"],
                      kind="delete", destructive=True,
                      requests=[("DeleteElements", {"elements": [{"elementId": e["elementId"]} for e in elements]})])

    # ================================================================== execution
    def execute(self, action: Action, backup: bool = True) -> Action:
        self.ac.ensure()
        if backup and action.kind in ("modify", "delete", "project") and self.settings and self.settings.backup_before_changes:
            self._backup_note(action)
        if callable(action.resolver):
            action.requests = action.resolver()
        def layer_names(params):
            return {d["_layer"] for v in params.values() if isinstance(v, list)
                    for d in v if isinstance(d, dict) and "_layer" in d}
        first = set().union(*[layer_names(p) for _, p in action.requests if not callable(p)] or [set()])
        layers = self.ac.ensure_layers(sorted(first)) if first else {}
        created, errors, steps = [], [], []
        for cmd, params in action.requests:
            if callable(params):            # step that needs the ids created by earlier steps
                params = params(steps)
            params = json.loads(json.dumps(params))
            missing = layer_names(params) - set(layers)
            if missing:
                layers.update(self.ac.ensure_layers(sorted(missing)))
            for v in params.values():
                if isinstance(v, list):
                    for d in v:
                        if isinstance(d, dict) and "_layer" in d:
                            lay = d.pop("_layer")
                            if lay in layers:
                                d["layerIndex"] = layers[lay]
            if not any(isinstance(v, list) and v for v in params.values()):
                steps.append([]); continue
            res = self.ac.tapir(cmd, params)
            steps.append(_ids(res) if isinstance(res, dict) else [])
            for e in res.get("elements", []) if isinstance(res, dict) else []:
                (created.append(e["elementId"]) if "elementId" in e else errors.append(e.get("error", e)))
            for r in res.get("executionResults", []) if isinstance(res, dict) else []:
                if not r.get("success", True):
                    errors.append(r.get("error", r))
        action.result = {"created": created, "errors": errors, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        if action.kind == "create":
            action.undo_info = {"delete": created}
        self.verify(action)
        self.history.append(action)
        self._log(action)
        return action

    def verify(self, action: Action) -> bool:
        """Reads the elements back from Archicad and checks them against what was asked."""
        notes, ok = [], True
        if action.result.get("errors"):
            ok = False
            notes += [f"Archicad error: {e.get('message', e) if isinstance(e, dict) else e}" for e in action.result["errors"]]
        if action.kind == "create":
            ids = action.result.get("created", [])
            det = self.ac.details([{"elementId": i} for i in ids]) if ids else []
            if len(det) != len(action.expect):
                notes.append(f"{len(det)} element(s) found in Archicad, {len(action.expect)} expected.")
                ok = ok and len(det) == len(action.expect)
            for d, exp in zip(det, action.expect):
                if "error" in d:
                    ok = False; notes.append(f"cannot read back: {d['error']}"); continue
                if d.get("type") and exp.get("type") and d["type"] != exp["type"]:
                    ok = False; notes.append(f"type {d['type']} instead of {exp['type']}")
                ok &= _cmp(d.get("details", {}), exp, notes)
        elif action.kind == "modify" and action.expect:
            det = self.ac.details([{"elementId": {"guid": e["guid"]}} for e in action.expect])
            for d, exp in zip(det, action.expect):
                ok &= _cmp(d.get("details", {}), exp, notes)
        action.verified, action.verify_notes = ok, notes or ["Checked in Archicad: everything as requested."]
        return ok

    def undo(self, action: Action) -> str:
        if action.kind == "create" and action.undo_info.get("delete"):
            self.ac.tapir("DeleteElements", {"elements": [{"elementId": i} for i in action.undo_info["delete"]]})
            return f"Removed the {len(action.undo_info['delete'])} element(s) created by '{action.title}'."
        if action.undo_info.get("command") == "SetStories":
            self.ac.tapir("SetStories", {"stories": action.undo_info["stories"]})
            return "Storeys restored."
        if action.undo_info.get("command") and action.undo_info.get("items"):
            self.ac.tapir(action.undo_info["command"], {action.undo_info["key"]: action.undo_info["items"]})
            return f"Previous values restored for {len(action.undo_info['items'])} element(s)."
        return "This action cannot be undone by MIMAN AI: use Ctrl+Z in Archicad."

    # ================================================================== helpers
    def _story(self, story):
        return self.ac.current_story()["index"] if story is None else int(story)

    def _targets(self, etype: str, elements, story) -> list[dict]:
        if elements:
            dets = self.ac.details(elements)
            sel = [e for e, d in zip(elements, dets) if d.get("type") == etype]
        else:
            sel_all = self.ac.selected()
            dets = self.ac.details(sel_all) if sel_all else []
            sel = [e for e, d in zip(sel_all, dets) if d.get("type") == etype]
            if not sel:   # nothing selected: all of that type (on the storey if given)
                allx = self.ac.elements_of_type(etype)
                dets = self.ac.details(allx)
                sel = [e for e, d in zip(allx, dets) if story is None or d.get("floorIndex") == story]
        if not sel:
            raise ArchicadError(f"No {etype.lower()} found (select some in Archicad or check the storey).")
        return sel

    def _details_map(self, targets):
        return {_g(t): d.get("details", {}) for t, d in zip(targets, self.ac.details(targets))}

    def _backup_note(self, action):
        info = self.ac.info
        if info and not info.is_untitled and not info.is_teamwork:
            try:
                self.ac.save_project()
                action.verify_notes.append("Project saved before the change (Archicad keeps its own .bak copy).")
            except Exception as e:
                log.warning("save before change failed: %s", e)

    def _log(self, action):
        p = app_dir() / "logs" / "actions.jsonl"
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": action.id, "title": action.title, "kind": action.kind, "result": action.result,
                                "verified": action.verified, "notes": action.verify_notes,
                                "undo": action.undo_info}, default=str) + "\n")


def _g(e):
    return e["elementId"]["guid"]


def _area(poly):
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))) / 2


def _cmp(d: dict, exp: dict, notes: list) -> bool:
    ok = True
    for k, key in (("height", "height"), ("width", "width"), ("sillHeight", "sillHeight")):
        if k in exp and key in d and abs(d[key] - exp[k]) > 1e-3:
            ok = False; notes.append(f"{k}: {d[key]:.3f} in Archicad, {exp[k]:.3f} asked")
    if "thickness" in exp:
        t = d.get("thickness", d.get("begThickness"))
        if t is not None and abs(t - exp["thickness"]) > 1e-3:
            ok = False; notes.append(f"thickness: {t:.3f} in Archicad, {exp['thickness']:.3f} asked")
    if "beg" in exp and "begCoordinate" in d:
        b, e = d["begCoordinate"], d["endCoordinate"]
        if math.dist((b["x"], b["y"]), exp["beg"]) > 1e-3 or math.dist((e["x"], e["y"]), exp["end"]) > 1e-3:
            ok = False; notes.append("wall end points differ from the request")
    return ok
