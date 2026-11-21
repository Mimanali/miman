# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""
miman: draws any floor plan (PDF or image) automatically in ArchiCAD.

  1. You pick a PDF or an image of a plan (scan, photo, CAD export, hand sketch).
  2. Claude reads it (dimensions, walls, doors, windows, columns, rooms, and the
     lighting symbols if there is a legend) and returns a structured plan:
       - FREE: with your own Claude.ai account. miman copies a prompt, you paste it in
         claude.ai together with the plan, and paste Claude's answer back into miman.
       - optional: automatically, with an Anthropic API key (paid per use).
  3. miman shows a preview; you check it, choose the storey, and press "Draw".
  4. miman builds it in ArchiCAD through the Tapir add-on, each element type on
     its own layer: walls, columns, doors, windows, slab, zones, lamps from the
     ArchiCAD library.

Requirements on the laptop:
  - ArchiCAD 25-29 with the free Tapir add-on (https://github.com/ENZYME-APD/tapir-archicad-automation)
  - a Claude.ai account (free plan works); no API key needed
  - Python 3.10+ (standard library only). Optional API mode: `pip install anthropic`

Usage:
  In ArchiCAD: Tapir > Tapir Palette > Add > miman.py, then run it (opens the miman window).
  Terminal:    python miman.py                      (window)
               python miman.py plan.pdf --no-gui    (console)
               python miman.py --from-json plan.miman.json   (rebuild from a saved/edited plan)
               python miman.py --undo               (removes the last drawing)
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import mimetypes
import os
import sys
import urllib.request
from pathlib import Path

APP = "miman"
HOME = Path.home() / ".miman"
CONFIG = HOME / "config.json"
LAST_BUILD = HOME / "last_build.json"
LIB_CHOICES = HOME / "library_choices.json"
MODEL = "claude-opus-5-5"

# --------------------------------------------------------------------------------------------
# Plan model (what Claude returns). Units: metres, X to the right, Y up, origin = bottom-left
# corner of the building's outer outline.
# --------------------------------------------------------------------------------------------
PT = {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
      "required": ["x", "y"], "additionalProperties": False}
FIXTURE_TYPES = ["spot", "waterproof_spot", "projector", "pendant", "wall_light", "panel",
                 "linear_spot", "ceiling_light", "other_light"]
PLAN_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "scale_reasoning", "walls", "doors", "windows", "columns", "rooms",
                 "fixtures", "rails", "warnings"],
    "properties": {
        "title": {"type": "string", "description": "Short name of the plan / level."},
        "scale_reasoning": {"type": "string",
                            "description": "Which printed dimensions you used to fix the scale and origin."},
        "walls": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "start", "end", "thickness", "exterior"],
            "properties": {
                "id": {"type": "string"},
                "start": PT, "end": PT,
                "thickness": {"type": "number"},
                "exterior": {"type": "boolean"}}}},
        "doors": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["wall_id", "center", "width", "height"],
            "properties": {"wall_id": {"type": "string"}, "center": PT,
                           "width": {"type": "number"}, "height": {"type": "number"}}}},
        "windows": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["wall_id", "center", "width", "sill_height", "height"],
            "properties": {"wall_id": {"type": "string"}, "center": PT, "width": {"type": "number"},
                           "sill_height": {"type": "number"}, "height": {"type": "number"}}}},
        "columns": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["center", "width", "depth"],
            "properties": {"center": PT, "width": {"type": "number"}, "depth": {"type": "number"}}}},
        "rooms": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "polygon"],
            "properties": {"name": {"type": "string"}, "polygon": {"type": "array", "items": PT}}}},
        "fixtures": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["type", "position", "length", "width", "angle_deg"],
            "properties": {"type": {"type": "string", "enum": FIXTURE_TYPES}, "position": PT,
                           "length": {"type": "number"}, "width": {"type": "number"},
                           "angle_deg": {"type": "number"}}}},
        "rails": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["points"],
            "properties": {"points": {"type": "array", "items": PT}}}},
        "warnings": {"type": "array", "items": {"type": "string"}},
    },
}

SYSTEM = """You convert architectural floor plans (PDF exports, scans, photos, sketches) into a precise
structured model that a program will build in ArchiCAD. Accuracy of geometry matters more than anything.

Coordinates: metres, X to the right, Y up (as the plan is read, text upright), origin (0,0) at the
bottom-left corner of the building's outer outline (the minimum X and minimum Y of the outer faces).

Method:
1. Find the printed dimension chains (overall, partial, interior). They are the source of truth: derive every
   coordinate from them by adding up the chains. Only estimate from the drawing where no dimension exists,
   and say so in warnings. Dimensions are usually in metres (e.g. 3.80) or centimetres (e.g. 380); a
   lone ".25" or "25" next to a wall is usually its thickness.
2. Walls: give each wall's CENTRE LINE (start, end) and its thickness. Exterior walls follow the outer
   outline; put their centre line at half the thickness inside the outer face. Make walls meet exactly:
   a wall ends on the centre line of the wall it joins (same coordinates, no gaps, no overlaps longer than a
   half-thickness). One straight wall per segment between corners; do not split a wall at doors/windows.
3. Doors and windows: reference the host wall id, give the CENTRE point of the opening on that wall's centre
   line, the clear width (from the dimension or the door leaf), height (doors 2.10 unless written; windows:
   2.20 minus the sill), and for windows the sill height ("allège"). Doors have no sill.
4. Columns: filled squares/rectangles (poteaux) as centre + size.
5. Rooms: name (as written, else a sensible French name like "Chambre", "Séjour", "Cuisine", "SDB",
   "Dégagement") and the polygon of the interior faces, counter-clockwise.
6. Electrical / lighting symbols (if the plan has them, usually with a legend): one fixture per symbol,
   mapped to the closest type: spot (small circle), waterproof_spot (circle in a square / "étanche"),
   projector (square with an X), pendant ("suspension", circle with an X in a room), wall_light ("applique",
   on a wall), panel (rectangle/square "panel"), linear_spot (bar with several spots, "spot laser"),
   ceiling_light, other_light. length/width in metres (0 for point symbols), angle_deg of the long axis.
   A double symbol "oo" is two spots. Magnetic or LED rails drawn as lines go in rails (polyline points).
7. Ignore furniture, hatching, text labels, section marks and the drawing frame.
8. List anything uncertain (illegible dimension, guessed scale, ambiguous symbol) in warnings.
Return only the JSON object."""


# --------------------------------------------------------------------------------------------
# Config / API key
# --------------------------------------------------------------------------------------------
def load_config() -> dict:
    try:
        return json.loads(CONFIG.read_text())
    except Exception:
        return {}


def save_config(cfg: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=1))
    try:
        os.chmod(CONFIG, 0o600)
    except OSError:
        pass


def api_key(ask) -> str | None:
    """Env var first, then ~/.miman/config.json, else ask once (the SDK also reads `ant auth login` profiles)."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return os.environ["ANTHROPIC_API_KEY"]
    cfg = load_config()
    if cfg.get("anthropic_api_key"):
        return cfg["anthropic_api_key"]
    key = ask("Anthropic API key (console.anthropic.com > API keys).\n"
              "It is stored only on this computer in ~/.miman/config.json:")
    if key:
        cfg["anthropic_api_key"] = key.strip()
        save_config(cfg)
        return key.strip()
    return None


# --------------------------------------------------------------------------------------------
# 1. Analyse the PDF / image with Claude
# --------------------------------------------------------------------------------------------
def file_block(path: Path) -> dict:
    data = path.read_bytes()
    mime = mimetypes.guess_type(path.name)[0] or ""
    if path.suffix.lower() == ".pdf" or mime == "application/pdf":
        return {"type": "document",
                "source": {"type": "base64", "media_type": "application/pdf",
                           "data": base64.standard_b64encode(data).decode()}}
    if mime not in ("image/png", "image/jpeg", "image/gif", "image/webp"):
        raise ValueError(f"Unsupported file type: {path.name} (use PDF, PNG, JPG, GIF or WEBP)")
    if len(data) > 4_500_000:  # the API takes images up to 5 MB: shrink big photos
        try:
            from io import BytesIO
            from PIL import Image
            im = Image.open(BytesIO(data)).convert("RGB")
            im.thumbnail((2400, 2400))
            buf = BytesIO(); im.save(buf, "JPEG", quality=90)
            data, mime = buf.getvalue(), "image/jpeg"
        except ImportError:
            raise ValueError("Image larger than 5 MB: reduce it, or `pip install pillow` so miman can.")
    return {"type": "image", "source": {"type": "base64", "media_type": mime,
                                        "data": base64.standard_b64encode(data).decode()}}


def analyse(path: Path, key: str | None, extra_notes: str = "", log=print) -> dict:
    import anthropic

    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
    user = [file_block(path),
            {"type": "text", "text": "Convert this plan into the structured model."
                                     + (f"\nNotes from the architect: {extra_notes}" if extra_notes else "")}]
    log(f"Reading {path.name} with Claude (this can take a minute or two)...")
    try:
        # Streaming: the plan JSON can be long. Server-side fallback: if the model declines,
        # the API retries on a fallback model inside the same call.
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=64000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            thinking={"type": "adaptive"},
            output_config={"effort": "high",
                           "format": {"type": "json_schema", "schema": PLAN_SCHEMA}},
            system=SYSTEM,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            msg = stream.get_final_message()
    except anthropic.AuthenticationError:
        raise RuntimeError("The Anthropic API key was refused. Delete ~/.miman/config.json and try again.")
    except anthropic.RateLimitError:
        raise RuntimeError("Anthropic rate limit reached: wait a minute and try again.")
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Anthropic API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        raise RuntimeError("Cannot reach the Anthropic API: check the internet connection.")

    if msg.stop_reason == "refusal":
        raise RuntimeError("Claude declined to read this file.")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("The plan is too large to read in one go: crop it to one level and retry.")
    text = next((b.text for b in msg.content if b.type == "text"), "")
    plan = json.loads(text)
    log(f"Read: {len(plan['walls'])} walls, {len(plan['doors'])} doors, {len(plan['windows'])} windows, "
        f"{len(plan['columns'])} columns, {len(plan['rooms'])} rooms, {len(plan['fixtures'])} fixtures.")
    return normalize(plan)


# --------------------------------------------------------------------------------------------
# 1b. FREE mode: prompt for Claude.ai, then parse the answer pasted back
# --------------------------------------------------------------------------------------------
def claude_ai_prompt(notes: str = "") -> str:
    return (SYSTEM.replace("Return only the JSON object.", "")
            + "\nThe floor plan is attached to this message."
            + (f"\nNotes from the architect: {notes}" if notes else "")
            + "\n\nAnswer with ONE JSON object only, inside a single ```json code block, nothing else. "
              "It must follow this JSON schema exactly (all keys present, use [] when there is nothing):\n"
            + json.dumps(PLAN_SCHEMA, separators=(",", ":")))


def parse_answer(text: str) -> dict:
    """Takes Claude's answer as pasted (with or without ```json fences, with text around it)."""
    t = text.strip()
    if "```" in t:
        parts = t.split("```")
        blocks = [b[4:] if b.lower().startswith("json") else b for b in parts[1::2]]
        t = max(blocks, key=len) if blocks else t
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("No plan found in the pasted text. Copy Claude's whole answer (the JSON block).")
    try:
        plan = json.loads(t[i:j + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"The pasted answer is cut or not valid JSON ({e.msg}, line {e.lineno}). "
                         "Ask Claude: 'continue the JSON' or 'resend the complete JSON'.")
    return sanitize(plan)


def sanitize(plan: dict) -> dict:
    """Fill missing keys with defaults so any reasonable answer can be drawn."""
    def pt(p):
        if isinstance(p, dict):
            return {"x": float(p.get("x", 0)), "y": float(p.get("y", 0))}
        return {"x": float(p[0]), "y": float(p[1])}
    out = {"title": plan.get("title", "plan"), "scale_reasoning": plan.get("scale_reasoning", ""),
           "walls": [], "doors": [], "windows": [], "columns": [], "rooms": [], "fixtures": [], "rails": [],
           "warnings": list(plan.get("warnings", []))}
    for i, w in enumerate(plan.get("walls", [])):
        out["walls"].append({"id": str(w.get("id", f"w{i + 1}")), "start": pt(w["start"]), "end": pt(w["end"]),
                             "thickness": float(w.get("thickness", 0.20)), "exterior": bool(w.get("exterior", False))})
    for d in plan.get("doors", []):
        out["doors"].append({"wall_id": str(d.get("wall_id", "")), "center": pt(d["center"]),
                             "width": float(d.get("width", 0.90)), "height": float(d.get("height", 2.10) or 2.10)})
    for o in plan.get("windows", []):
        sill = float(o.get("sill_height", 1.0))
        out["windows"].append({"wall_id": str(o.get("wall_id", "")), "center": pt(o["center"]),
                               "width": float(o.get("width", 1.0)), "sill_height": sill,
                               "height": float(o.get("height", 0) or max(2.2 - sill, 0.3))})
    for c in plan.get("columns", []):
        out["columns"].append({"center": pt(c["center"]), "width": float(c.get("width", 0.25)),
                               "depth": float(c.get("depth", c.get("width", 0.25)))})
    for r in plan.get("rooms", []):
        if len(r.get("polygon", [])) >= 3:
            out["rooms"].append({"name": r.get("name", "Pièce"), "polygon": [pt(p) for p in r["polygon"]]})
    for f in plan.get("fixtures", []):
        t = f.get("type", "other_light")
        out["fixtures"].append({"type": t if t in FIXTURE_TYPES else "other_light", "position": pt(f["position"]),
                                "length": float(f.get("length", 0)), "width": float(f.get("width", 0)),
                                "angle_deg": float(f.get("angle_deg", 0))})
    for r in plan.get("rails", []):
        if len(r.get("points", [])) >= 2:
            out["rails"].append({"points": [pt(p) for p in r["points"]]})
    return out


# --------------------------------------------------------------------------------------------
# 2. Clean the geometry (snap, straighten, opening offsets)
# --------------------------------------------------------------------------------------------
def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def normalize(plan: dict, snap=0.10, angle_tol_deg=3.0) -> dict:
    plan = sanitize(plan)
    walls = [w for w in plan.get("walls", []) if _d(w["start"], w["end"]) > 0.02]
    # 1) merge endpoints that almost touch into shared nodes (so junctions stay joined).
    #    Snap distance grows with the wall thickness (max 10 cm), so a thin partition ending
    #    near a corner is not pulled into the corner.
    nodes = []
    for w in walls:
        for k in ("start", "end"):
            p = w[k]
            lim = lambda n: min(snap, 0.6 * min(n["_t"], w["thickness"]))
            n = next((n for n in nodes if math.hypot(n["x"] - p["x"], n["y"] - p["y"]) < lim(n)), None)
            if n is None:
                n = {"x": p["x"], "y": p["y"], "_k": 0, "_t": w["thickness"]}; nodes.append(n)
            n["x"] = (n["x"] * n["_k"] + p["x"]) / (n["_k"] + 1)
            n["y"] = (n["y"] * n["_k"] + p["y"]) / (n["_k"] + 1)
            n["_k"] += 1
            n["_t"] = min(n["_t"], w["thickness"])
            w[k] = n
    # 2) square nearly horizontal / vertical walls by moving their shared nodes
    for _ in range(3):
        for w in walls:
            s, e = w["start"], w["end"]
            ang = math.degrees(math.atan2(e["y"] - s["y"], e["x"] - s["x"])) % 180
            if min(ang, 180 - ang) < angle_tol_deg:
                m = (s["y"] + e["y"]) / 2; s["y"] = e["y"] = m
            elif abs(ang - 90) < angle_tol_deg:
                m = (s["x"] + e["x"]) / 2; s["x"] = e["x"] = m
    # 3) T-junctions: an end that stops short of (or overshoots) another wall is extended or
    #    trimmed ALONG ITS OWN DIRECTION to that wall's centre line, if the move is small.
    for w in walls:
        for k in ("start", "end"):
            p = w[k]
            if p["_k"] > 1:
                continue
            q0 = w["end"] if k == "start" else w["start"]
            dx, dy = p["x"] - q0["x"], p["y"] - q0["y"]
            best = None
            for o in walls:
                if o is w:
                    continue
                a, b = o["start"], o["end"]
                ex, ey = b["x"] - a["x"], b["y"] - a["y"]
                den = dx * ey - dy * ex
                if abs(den) < 1e-9:
                    continue  # parallel
                t = ((a["x"] - q0["x"]) * ey - (a["y"] - q0["y"]) * ex) / den   # along w
                u = ((a["x"] - q0["x"]) * dy - (a["y"] - q0["y"]) * dx) / den   # along o
                lo = math.hypot(ex, ey)
                if not -0.15 <= u * lo <= lo + 0.15:  # may land just past the other wall's end (corners)
                    continue
                move = abs(t - 1.0) * math.hypot(dx, dy)
                if move < max(o["thickness"], 0.12) and (best is None or move < best[0]):
                    best = (move, q0["x"] + t * dx, q0["y"] + t * dy)
            if best:
                p["x"], p["y"] = best[1], best[2]
    for w in walls:  # back to independent, rounded points
        w["start"] = {"x": round(w["start"]["x"], 4), "y": round(w["start"]["y"], 4)}
        w["end"] = {"x": round(w["end"]["x"], 4), "y": round(w["end"]["y"], 4)}
    for w in walls:
        w["thickness"] = min(max(w["thickness"], 0.05), 1.0)
    plan["walls"] = walls
    by_id = {w["id"]: w for w in walls}

    def offset_on(wall, c, width):
        s, e = wall["start"], wall["end"]
        L = _d(s, e)
        ux, uy = (e["x"] - s["x"]) / L, (e["y"] - s["y"]) / L
        t = (c["x"] - s["x"]) * ux + (c["y"] - s["y"]) * uy
        return min(max(t, width / 2), L - width / 2)

    for kind in ("doors", "windows"):
        kept = []
        for o in plan.get(kind, []):
            w = by_id.get(o["wall_id"]) or _closest_wall(walls, o["center"])
            if not w or o["width"] <= 0 or o["width"] > _d(w["start"], w["end"]):
                plan.setdefault("warnings", []).append(f"Skipped a {kind[:-1]} that does not fit its wall.")
                continue
            o["wall_id"] = w["id"]
            o["offset"] = offset_on(w, o["center"], o["width"])
            kept.append(o)
        plan[kind] = kept
    return plan


def _closest_wall(walls, c):
    best, bd = None, 1e9
    for w in walls:
        s, e = w["start"], w["end"]
        L2 = (e["x"] - s["x"]) ** 2 + (e["y"] - s["y"]) ** 2
        t = max(0, min(1, ((c["x"] - s["x"]) * (e["x"] - s["x"]) + (c["y"] - s["y"]) * (e["y"] - s["y"])) / L2))
        d = math.hypot(c["x"] - (s["x"] + t * (e["x"] - s["x"])), c["y"] - (s["y"] + t * (e["y"] - s["y"])))
        if d < bd:
            best, bd = w, d
    return best if bd < 0.5 else None


def summary(plan: dict) -> str:
    return (f"{len(plan['walls'])} walls · {len(plan['doors'])} doors · {len(plan['windows'])} windows · "
            f"{len(plan['columns'])} columns · {len(plan['rooms'])} rooms · {len(plan['fixtures'])} lights · "
            f"{len(plan['rails'])} rails")


# --------------------------------------------------------------------------------------------
# 3. ArchiCAD (Tapir JSON API)
# --------------------------------------------------------------------------------------------
LAYERS = {"wall_ext": "MIMAN-MURS-EXTERIEURS", "wall_int": "MIMAN-CLOISONS", "column": "MIMAN-POTEAUX",
          "door": "MIMAN-PORTES", "window": "MIMAN-FENETRES", "slab": "MIMAN-DALLE", "zone": "MIMAN-ZONES",
          "light": "MIMAN-ECLAIRAGE", "rail": "MIMAN-RAILS"}
LIGHT_KEYWORDS = {
    "spot": ["downlight", "spot", "recessed", "encastr"], "waterproof_spot": ["ip", "waterproof", "etanche", "downlight", "spot"],
    "projector": ["projector", "projecteur", "flood", "spot"], "pendant": ["pendant", "suspension", "hanging", "chandelier"],
    "wall_light": ["wall", "applique", "sconce"], "panel": ["panel", "dalle", "square", "ceiling"],
    "linear_spot": ["linear", "track", "laser", "strip", "spot"], "ceiling_light": ["ceiling", "plafon"],
    "other_light": ["lamp", "light"],
}
LIGHT_HEIGHT = {"wall_light": 2.00, "pendant": 2.20}


class ArchiCAD:
    def __init__(self, port: int | None = None):
        self.url = None
        for p in ([port] if port else range(19723, 19744)):
            url = f"http://127.0.0.1:{p}"
            try:
                self._post({"command": "API.IsAlive"}, url)
                self.url = url
                break
            except Exception:
                continue
        if not self.url:
            raise RuntimeError("ArchiCAD is not running (or its JSON interface is off). Open ArchiCAD with a project.")
        try:
            self.tapir("GetAddOnVersion")
        except Exception:
            raise RuntimeError("The Tapir add-on is not installed in ArchiCAD: run the Tapir Installer and restart ArchiCAD.")

    def _post(self, body, url=None):
        req = urllib.request.Request(url or self.url, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            res = json.load(r)
        if not res.get("succeeded", False):
            raise RuntimeError(res.get("error", res))
        return res.get("result", {})

    def tapir(self, name, params=None):
        res = self._post({"command": "API.ExecuteAddOnCommand", "parameters": {
            "addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": name},
            "addOnCommandParameters": params or {}}})
        out = res.get("addOnCommandResponse", res)
        if isinstance(out, dict) and set(out) == {"error"}:
            raise RuntimeError(f"{name}: {out['error'].get('message', out['error'])}")
        return out

    def stories(self):
        return self.tapir("GetStories")


def choose_light_parts(ac: ArchiCAD, types: list[str], log=print) -> dict:
    """One ArchiCAD library lamp per fixture type: remembered choice, else ArchiCAD's own Lamp
    Settings dialog (Tapir PickLibraryPart), else the best keyword match in the loaded library."""
    try:
        choices = json.loads(LIB_CHOICES.read_text())
    except Exception:
        choices = {}
    lamps = None
    for t in types:
        if t in choices:
            continue
        name = None
        try:
            log(f"Pick the ArchiCAD lamp to use for '{t}' in the dialog that opens in ArchiCAD...")
            r = ac.tapir("PickLibraryPart", {"elementType": "Lamp"})
            if not r.get("cancelled") and r.get("libPart"):
                name = r["libPart"]["name"]
        except Exception:
            pass
        if not name:
            if lamps is None:
                try:
                    lamps = [p["documentName"] for p in
                             ac.tapir("GetAvailableLibraryParts", {"filterByTypeId": "Lamp"})["libraryParts"]]
                except Exception:
                    lamps = []
            kws = LIGHT_KEYWORDS.get(t, ["lamp"])
            ranked = [n for k in kws for n in lamps if k in n.lower()]
            name = ranked[0] if ranked else (lamps[0] if lamps else None)
        if name:
            choices[t] = name
            log(f"  {t} -> {name}")
    HOME.mkdir(parents=True, exist_ok=True)
    LIB_CHOICES.write_text(json.dumps(choices, ensure_ascii=False, indent=1))
    return choices


def build(ac: ArchiCAD, plan: dict, story_index: int, origin=(0.0, 0.0), wall_height=3.0,
          slab=True, log=print) -> dict:
    st = next(s for s in ac.stories()["stories"] if s["index"] == story_index)
    level = st["level"]
    ox, oy = origin

    def P(p):
        return {"x": p["x"] + ox, "y": p["y"] + oy}

    created, errors, counts = [], [], {}

    def run(cmd, key, items, label):
        if not items:
            return []
        try:
            res = ac.tapir(cmd, {key: items})
        except Exception as e:
            errors.append(f"{label}: {e}")
            return [None] * len(items)
        ids = []
        for e in res.get("elements", []):
            if "elementId" in e:
                created.append(e["elementId"]); ids.append(e["elementId"])
            else:
                ids.append(None); errors.append(f"{label}: {e.get('error', e)}")
        counts[label] = sum(1 for i in ids if i)
        return ids

    ac.tapir("CreateLayers", {"layerDataArray": [{"name": n, "isHidden": False, "isLocked": False}
                                                for n in LAYERS.values()], "overwriteExisting": True})
    lay = {a["name"]: int(a["index"]) for a in ac.tapir("GetAttributesByType", {"attributeType": "Layer"})["attributes"]}
    L = {k: lay[v] for k, v in LAYERS.items()}

    walls = plan["walls"]
    ids = run("CreateWalls", "wallsData", [{
        "begCoordinate": P(w["start"]), "endCoordinate": P(w["end"]), "floorIndex": story_index,
        "zCoordinate": 0.0, "height": wall_height, "thickness": w["thickness"], "structureType": "Basic",
        "referenceLineLocation": "Center", "layerIndex": L["wall_ext" if w["exterior"] else "wall_int"]}
        for w in walls], "walls")
    wid = {w["id"]: i for w, i in zip(walls, ids)}

    run("CreateDoors", "doorsData", [{
        "ownerWallId": wid[d["wall_id"]], "centerOffset": d["offset"], "width": d["width"],
        "height": d["height"] or 2.10, "sillHeight": 0.0, "layerIndex": L["door"]}
        for d in plan["doors"] if wid.get(d["wall_id"])], "doors")
    run("CreateWindows", "windowsData", [{
        "ownerWallId": wid[o["wall_id"]], "centerOffset": o["offset"], "width": o["width"],
        "height": o["height"] or max(2.2 - o["sill_height"], 0.3), "sillHeight": o["sill_height"],
        "layerIndex": L["window"]} for o in plan["windows"] if wid.get(o["wall_id"])], "windows")
    run("CreateColumns", "columnsData", [{
        "coordinates": {**P(c["center"]), "z": level}, "floorIndex": story_index, "height": wall_height,
        "width": c["width"], "depth": c["depth"], "circleBased": False, "coreAnchor": "Center",
        "layerIndex": L["column"]} for c in plan["columns"]], "columns")

    if slab and walls:
        outline = _outer_outline(plan)
        if outline:
            run("CreateSlabs", "slabsData", [{
                "level": level, "floorIndex": story_index, "thickness": 0.20, "referencePlaneLocation": "Top",
                "polygonCoordinates": [P(p) for p in outline], "layerIndex": L["slab"]}], "slab")

    zones = []
    for i, r in enumerate(plan["rooms"], 1):
        poly = r["polygon"]
        if len(poly) < 3:
            continue
        cx = sum(p["x"] for p in poly) / len(poly); cy = sum(p["y"] for p in poly) / len(poly)
        zones.append({"name": r["name"], "numberStr": str(i), "floorIndex": story_index, "layerIndex": L["zone"],
                      "stampPosition": P({"x": cx, "y": cy}), "allowOverlap": True,
                      "geometry": {"polygonCoordinates": [P(p) for p in poly]}})
    run("CreateZones", "zonesData", zones, "rooms")

    if plan["fixtures"]:
        parts = choose_light_parts(ac, sorted({f["type"] for f in plan["fixtures"]}), log)
        lamps = []
        for f in plan["fixtures"]:
            if f["type"] not in parts:
                continue
            d = {"libraryPartName": parts[f["type"]],
                 "coordinates": {**P(f["position"]), "z": level + LIGHT_HEIGHT.get(f["type"], 2.60)},
                 "floorIndex": story_index, "layerIndex": L["light"], "angle": math.radians(f["angle_deg"])}
            if f["length"] > 0.15 and f["type"] in ("panel", "linear_spot"):
                d["dimensions"] = {"x": f["length"], "y": max(f["width"], 0.05), "z": 0.08}
            lamps.append(d)
        for i in range(0, len(lamps), 50):
            run("CreateLamps", "lampsData", lamps[i:i + 50], "lights")
    run("CreatePolylines", "polylinesData", [{
        "floorInd": story_index, "layerIndex": L["rail"], "coordinates": [P(p) for p in r["points"]]}
        for r in plan["rails"] if len(r["points"]) >= 2], "rails")

    HOME.mkdir(parents=True, exist_ok=True)
    LAST_BUILD.write_text(json.dumps(created))
    return {"created": len(created), "counts": counts, "errors": errors}


def _outer_outline(plan):
    """Outer outline of the building: exterior wall centre lines chained end to end,
    each pushed outwards by half its thickness, consecutive lines intersected."""
    ext = [{"s": dict(w["start"]), "e": dict(w["end"]), "t": w["thickness"]} for w in plan["walls"] if w["exterior"]]
    if len(ext) < 3:
        return None
    chain = [ext.pop(0)]
    while ext:
        end = chain[-1]["e"]
        nxt = next((w for w in ext if _d(w["s"], end) < 0.02), None)
        if nxt is None:
            nxt = next((w for w in ext if _d(w["e"], end) < 0.02), None)
            if nxt is None:
                return None
            nxt["s"], nxt["e"] = nxt["e"], nxt["s"]
        ext.remove(nxt); chain.append(nxt)
    if _d(chain[-1]["e"], chain[0]["s"]) > 0.02:
        return None
    pts = [c["s"] for c in chain]
    area2 = sum(pts[i]["x"] * pts[(i + 1) % len(pts)]["y"] - pts[(i + 1) % len(pts)]["x"] * pts[i]["y"]
                for i in range(len(pts)))
    lines = []
    for w in chain:
        dx, dy = w["e"]["x"] - w["s"]["x"], w["e"]["y"] - w["s"]["y"]
        L = math.hypot(dx, dy)
        # counter-clockwise outline: outside is on the right of the travel direction
        nx, ny = (dy / L, -dx / L) if area2 > 0 else (-dy / L, dx / L)
        h = w["t"] / 2
        lines.append(((w["s"]["x"] + nx * h, w["s"]["y"] + ny * h), (dx, dy)))
    out = []
    for i in range(len(lines)):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-12:
            out.append({"x": round(p2[0], 4), "y": round(p2[1], 4)})
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append({"x": round(p1[0] + d1[0] * t, 4), "y": round(p1[1] + d1[1] * t, 4)})
    return out


def undo(ac: ArchiCAD) -> int:
    if not LAST_BUILD.exists():
        return 0
    ids = json.loads(LAST_BUILD.read_text())
    if ids:
        ac.tapir("DeleteElements", {"elements": [{"elementId": i} for i in ids]})
    LAST_BUILD.unlink()
    return len(ids)


# --------------------------------------------------------------------------------------------
# 4. Window (tkinter) with plan preview
# --------------------------------------------------------------------------------------------
def gui(initial: Path | None = None, port: int | None = None):
    import threading
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    root = tk.Tk()
    root.title("miman: plan → ArchiCAD")
    root.geometry("980x720")
    state = {"plan": None, "file": initial, "ac": None, "stories": []}

    top = ttk.Frame(root, padding=8); top.pack(fill="x")
    file_lbl = ttk.Label(root, text="No file selected", width=40)
    notes = ttk.Entry(top, width=40)
    status = tk.StringVar(value="1. Click 'Copy prompt for Claude.ai'.")
    canvas = tk.Canvas(root, bg="white"); canvas.pack(fill="both", expand=True, padx=8)
    bottom = ttk.Frame(root, padding=8); bottom.pack(fill="x")
    story_cb = ttk.Combobox(bottom, width=28, state="readonly")
    height_var = tk.DoubleVar(value=3.0)
    ttk.Label(root, textvariable=status, padding=6, foreground="#333").pack(fill="x")

    def log(msg):
        root.after(0, lambda: status.set(msg))

    def pick():
        f = filedialog.askopenfilename(title="Plan PDF or image", filetypes=[
            ("Plans", "*.pdf *.png *.jpg *.jpeg *.webp *.gif"), ("All", "*.*")])
        if f:
            state["file"] = Path(f); file_lbl.config(text=Path(f).name)
            status.set("2. Press 'Read plan'.")

    def read_plan():
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return messagebox.showinfo(APP, "The automatic mode needs a paid Anthropic API key and "
                                            "`pip install anthropic`.\nUse the free Claude.ai buttons instead.")
        if not state["file"]:
            return pick()
        key = api_key(lambda q: simpledialog.askstring(APP, q, show="*", parent=root))
        if not key:
            return messagebox.showwarning(APP, "An Anthropic API key is needed to read plans.")

        def work():
            try:
                plan = analyse(state["file"], key, notes.get(), log)
                state["plan"] = plan
                out = state["file"].with_suffix(".miman.json")
                out.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
                root.after(0, lambda: (draw_preview(plan), status.set(
                    f"3. Check the preview ({summary(plan)}). Saved {out.name}. Then 'Draw in ArchiCAD'.")))
                if plan.get("warnings"):
                    root.after(0, lambda: messagebox.showinfo(APP, "Points to check:\n\n• " + "\n• ".join(plan["warnings"][:12])))
            except Exception as e:
                root.after(0, lambda: messagebox.showerror(APP, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def copy_prompt():
        root.clipboard_clear(); root.clipboard_append(claude_ai_prompt(notes.get())); root.update()
        messagebox.showinfo(APP, "The prompt is copied.\n\n"
                            "1. Open claude.ai and start a new chat.\n"
                            "2. Paste (Ctrl+V) and attach your plan (PDF or image), then send.\n"
                            "3. When Claude has answered, copy its whole answer (the JSON block)\n"
                            "   and click 'Paste plan from Claude' here.")
        status.set("2. In claude.ai: paste + attach the plan + send. Then copy the answer and click 'Paste plan from Claude'.")

    def paste_answer():
        try:
            text = root.clipboard_get()
        except tk.TclError:
            text = ""
        try:
            plan = normalize(parse_answer(text))
        except Exception as e:
            return messagebox.showerror(APP, str(e))
        if not plan["walls"] and not plan["fixtures"]:
            return messagebox.showerror(APP, "The pasted plan has no walls and no lights.")
        state["plan"] = plan
        HOME.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in plan["title"])[:40] or "plan"
        out = HOME / "plans" / f"{safe}.miman.json"; out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
        draw_preview(plan)
        status.set(f"3. Check the preview ({summary(plan)}), choose the storey, then 'Draw in ArchiCAD'. Saved: {out}")
        if plan.get("warnings"):
            messagebox.showinfo(APP, "Points to check:\n\n• " + "\n• ".join(plan["warnings"][:12]))

    def open_json():
        f = filedialog.askopenfilename(title="miman plan", filetypes=[("miman plan", "*.json")])
        if f:
            state["plan"] = normalize(parse_answer(Path(f).read_text(encoding="utf-8")))
            draw_preview(state["plan"]); status.set(f"Loaded {Path(f).name}: {summary(state['plan'])}")

    def connect():
        try:
            state["ac"] = ArchiCAD(port)
            st = state["ac"].stories()
            state["stories"] = st["stories"]
            story_cb["values"] = [f"{s['index']}: {s.get('name', '')} ({s['level']:+.2f} m)" for s in st["stories"]]
            act = [i for i, s in enumerate(st["stories"]) if s["index"] == st.get("actStory", 0)]
            story_cb.current(act[0] if act else 0)
            return True
        except Exception as e:
            messagebox.showerror(APP, str(e)); return False

    def draw():
        if not state["plan"]:
            return messagebox.showinfo(APP, "Read a plan first.")
        if not state["ac"] and not connect():
            return
        idx = state["stories"][story_cb.current()]["index"]
        if not messagebox.askyesno(APP, f"Draw {summary(state['plan'])}\non storey {story_cb.get()}?"):
            return

        def work():
            try:
                r = build(state["ac"], state["plan"], idx, wall_height=height_var.get(), log=log)
                msg = f"Done: {r['created']} elements created " + ", ".join(f"{k} {v}" for k, v in r["counts"].items())
                root.after(0, lambda: status.set(msg))
                if r["errors"]:
                    root.after(0, lambda: messagebox.showwarning(APP, "Some elements failed:\n\n" + "\n".join(r["errors"][:15])))
            except Exception as e:
                root.after(0, lambda: messagebox.showerror(APP, str(e)))
        threading.Thread(target=work, daemon=True).start()

    def do_undo():
        if not state["ac"] and not connect():
            return
        n = undo(state["ac"]); status.set(f"Removed {n} elements from the last drawing.")

    def draw_preview(plan):
        canvas.delete("all")
        xs = [p["x"] for w in plan["walls"] for p in (w["start"], w["end"])] or [0, 1]
        ys = [p["y"] for w in plan["walls"] for p in (w["start"], w["end"])] or [0, 1]
        W, H = max(canvas.winfo_width(), 400), max(canvas.winfo_height(), 300)
        s = min((W - 60) / max(max(xs) - min(xs), 1), (H - 60) / max(max(ys) - min(ys), 1))
        T = lambda x, y: (30 + (x - min(xs)) * s, H - 30 - (y - min(ys)) * s)
        for r in plan["rooms"]:
            pts = [c for p in r["polygon"] for c in T(p["x"], p["y"])]
            if len(pts) >= 6:
                canvas.create_polygon(pts, fill="#eef4ff", outline="")
                cx = sum(p["x"] for p in r["polygon"]) / len(r["polygon"]); cy = sum(p["y"] for p in r["polygon"]) / len(r["polygon"])
                canvas.create_text(*T(cx, cy), text=r["name"], fill="#335")
        for w in plan["walls"]:
            canvas.create_line(*T(w["start"]["x"], w["start"]["y"]), *T(w["end"]["x"], w["end"]["y"]),
                               width=max(2, w["thickness"] * s), fill="#555" if w["exterior"] else "#999",
                               capstyle="projecting")
        byid = {w["id"]: w for w in plan["walls"]}
        for kind, col in (("doors", "#d2691e"), ("windows", "#1e90ff")):
            for o in plan[kind]:
                w = byid[o["wall_id"]]; L = _d(w["start"], w["end"])
                ux, uy = (w["end"]["x"] - w["start"]["x"]) / L, (w["end"]["y"] - w["start"]["y"]) / L
                cx, cy = w["start"]["x"] + ux * o["offset"], w["start"]["y"] + uy * o["offset"]
                a, b = (cx - ux * o["width"] / 2, cy - uy * o["width"] / 2), (cx + ux * o["width"] / 2, cy + uy * o["width"] / 2)
                canvas.create_line(*T(*a), *T(*b), width=max(3, w["thickness"] * s), fill=col)
        for c in plan["columns"]:
            x0, y0 = T(c["center"]["x"] - c["width"] / 2, c["center"]["y"] - c["depth"] / 2)
            x1, y1 = T(c["center"]["x"] + c["width"] / 2, c["center"]["y"] + c["depth"] / 2)
            canvas.create_rectangle(x0, y0, x1, y1, fill="black")
        for f in plan["fixtures"]:
            x, y = T(f["position"]["x"], f["position"]["y"])
            canvas.create_oval(x - 4, y - 4, x + 4, y + 4, outline="#c00", width=2)
        for r in plan["rails"]:
            canvas.create_line(*[c for p in r["points"] for c in T(p["x"], p["y"])], fill="#0a0", width=3)

    ttk.Label(top, text="FREE with Claude.ai:").pack(side="left")
    ttk.Button(top, text="1. Copy prompt for Claude.ai", command=copy_prompt).pack(side="left", padx=4)
    ttk.Button(top, text="2. Paste plan from Claude", command=paste_answer).pack(side="left", padx=4)
    ttk.Label(top, text="  Notes:").pack(side="left"); notes.pack(side="left", padx=4)
    ttk.Button(top, text="Open saved plan", command=open_json).pack(side="left", padx=4)
    adv = ttk.Frame(root, padding=(8, 0)); adv.pack(fill="x", before=canvas)
    ttk.Label(adv, text="Optional, paid API key:", foreground="#777").pack(side="left")
    ttk.Button(adv, text="Choose file…", command=pick).pack(side="left", padx=4)
    file_lbl.pack(in_=adv, side="left", padx=4)
    ttk.Button(adv, text="Read with API", command=read_plan).pack(side="left")
    ttk.Label(bottom, text="Storey:").pack(side="left"); story_cb.pack(side="left", padx=4)
    ttk.Button(bottom, text="↻", width=3, command=connect).pack(side="left")
    ttk.Label(bottom, text="  Wall height (m):").pack(side="left")
    ttk.Spinbox(bottom, from_=2.0, to=6.0, increment=0.1, textvariable=height_var, width=6).pack(side="left")
    ttk.Button(bottom, text="Undo last drawing", command=do_undo).pack(side="right")
    ttk.Button(bottom, text="Draw in ArchiCAD", command=draw).pack(side="right", padx=8)
    if initial:
        file_lbl.config(text=initial.name)
    def try_connect():  # silent: ArchiCAD may be started later, then use the ↻ button
        try:
            state["ac"] = ArchiCAD(port)
            st = state["ac"].stories(); state["stories"] = st["stories"]
            story_cb["values"] = [f"{s['index']}: {s.get('name', '')} ({s['level']:+.2f} m)" for s in st["stories"]]
            act = [i for i, s in enumerate(st["stories"]) if s["index"] == st.get("actStory", 0)]
            story_cb.current(act[0] if act else 0)
        except Exception:
            status.set("1. Click 'Copy prompt for Claude.ai'.  (ArchiCAD not connected yet: open it, then press ↻)")
    root.after(300, try_connect)
    root.mainloop()


# --------------------------------------------------------------------------------------------
# 5. Console mode
# --------------------------------------------------------------------------------------------
def console(args):
    if args.undo:
        print(f"Removed {undo(ArchiCAD(args.port))} elements."); return
    if args.prompt:
        out = Path("miman_prompt.txt"); out.write_text(claude_ai_prompt(args.notes or ""), encoding="utf-8")
        print(f"Prompt saved to {out.resolve()}: paste it in claude.ai with your plan, save Claude's answer\n"
              f"to a file (e.g. answer.txt) and run: python miman.py --from-json answer.txt"); return
    if args.from_json:
        plan = normalize(parse_answer(Path(args.from_json).read_text(encoding="utf-8")))
    else:
        if not args.file:
            sys.exit("Free mode: python miman.py --prompt   (then --from-json answer.txt)\n"
                     "API mode:  python miman.py plan.pdf --no-gui")
        key = api_key(lambda q: input(q + " ").strip())
        plan = analyse(Path(args.file), key, args.notes or "")
        out = Path(args.file).with_suffix(".miman.json")
        out.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
        print(f"Saved {out} (edit it and rerun with --from-json if something is off).")
    print(summary(plan))
    for w in plan.get("warnings", []):
        print("  ! " + w)
    if args.analyse_only:
        return
    ac = ArchiCAD(args.port)
    st = ac.stories()
    for s in st["stories"]:
        print(f"  {s['index']:>3}  {s.get('name', ''):<22} {s['level']:+.2f} m")
    v = input(f"Storey index [{st.get('actStory', 0)}]: ").strip() if args.story is None else str(args.story)
    idx = int(v) if v else st.get("actStory", 0)
    r = build(ac, plan, idx, wall_height=args.wall_height)
    print(f"Created {r['created']} elements: {r['counts']}")
    for e in r["errors"]:
        print("  ERROR " + str(e))


def main():
    ap = argparse.ArgumentParser(prog=APP, description="Draw a PDF/image floor plan in ArchiCAD.")
    ap.add_argument("file", nargs="?", help="PDF or image of the plan")
    ap.add_argument("--prompt", action="store_true", help="FREE mode: write the prompt to paste in claude.ai")
    ap.add_argument("--from-json", help="build from Claude's answer or a saved .miman.json (no API call)")
    ap.add_argument("--notes", help="hints for the reading, e.g. 'dimensions in cm, walls 20 cm'")
    ap.add_argument("--story", type=int, help="storey index (console mode)")
    ap.add_argument("--wall-height", type=float, default=3.0)
    ap.add_argument("--port", type=int)
    ap.add_argument("--analyse-only", action="store_true", help="read the plan and save the JSON, do not draw")
    ap.add_argument("--undo", action="store_true", help="remove the last drawing")
    ap.add_argument("--no-gui", action="store_true")
    a = ap.parse_args()
    try:
        import tkinter  # noqa: F401
        has_tk = True
    except ImportError:
        has_tk = False
    if a.no_gui or a.undo or a.analyse_only or a.from_json or a.prompt or not has_tk:
        console(a)
    else:
        gui(Path(a.file) if a.file else None, a.port)


if __name__ == "__main__":
    main()
