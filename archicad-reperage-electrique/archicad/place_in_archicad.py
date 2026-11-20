#!/usr/bin/env python3
"""
Place the electrical lighting layout (repérage électrique) in ArchiCAD
using real ArchiCAD library lamps, on dedicated layers.

Needs:  ArchiCAD 25-29 open with your project + the free Tapir add-on
        (https://github.com/ENZYME-APD/tapir-archicad-automation, "Download Installer").
        Python 3 (standard library only). reperage_data.json next to this file.

Run:    python place_in_archicad.py                 (asks which level)
        python place_in_archicad.py --level RDC
        python place_in_archicad.py --level RDC --undo   (deletes what the script placed)

What it does, per level:
  1. creates the layers E-PROJECTEUR, E-SPOT, ... (one per legend symbol)
  2. lets you choose, once, which ArchiCAD library lamp to use for each symbol
     (searches the loaded library, or opens ArchiCAD's own Lamp settings dialog)
  3. asks you to click two corners of the elevator shaft in the floor plan
     (to position and orient the layout on your model)
  4. places every lamp (and the magnetic rails / notes as polylines) on the right
     storey and layer.
"""
import argparse
import json
import math
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "reperage_data.json")
CHOICES = os.path.join(HERE, "library_choices.json")

# type -> (layer, French label, search keywords for the library, mounting height above storey, m)
TYPES = {
    "projecteur": ("E-PROJECTEUR", "Projecteur", ["projecteur", "projector", "flood", "spot"], 2.60),
    "spot":       ("E-SPOT", "Spot", ["downlight", "spot", "encastr", "recessed", "ceiling"], 2.60),
    "etanche":    ("E-SPOT-ETANCHE", "Spot étanche", ["etanche", "étanche", "waterproof", "ip", "downlight", "spot"], 2.60),
    "laser":      ("E-SPOT-LASER", "Spot laser (linéaire)", ["laser", "linear", "linéaire", "multi", "track", "spot"], 2.60),
    "susp":       ("E-SUSPENSION", "Suspension", ["suspension", "pendant", "hanging", "chandelier", "lustre"], 2.20),
    "panel":      ("E-PANEL", "Panel", ["panel", "panneau", "dalle", "fluo", "square", "ceiling"], 2.60),
    "applique":   ("E-APPLIQUE", "Applique", ["applique", "wall", "murale", "sconce"], 2.00),
}
EXTRA_LAYERS = ["E-RAIL-MAGNETIQUE", "E-ANNOTATION"]
LEVEL_ORDER = ["SOUS-SOL", "RDC", "ETAGE"]


# ----------------------------------------------------------------------------- API
class ArchiCAD:
    def __init__(self, port=None):
        ports = [port] if port else range(19723, 19744)
        for p in ports:
            try:
                self.url = f"http://127.0.0.1:{p}"
                self._post({"command": "API.IsAlive"})
                self.port = p
                return
            except Exception:
                continue
        sys.exit("ArchiCAD not found. Open ArchiCAD with your project first (ports 19723-19743).")

    def _post(self, body):
        req = urllib.request.Request(self.url, data=json.dumps(body).encode("utf-8"),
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
        if isinstance(out, dict) and "error" in out and len(out) == 1:
            raise RuntimeError(f"{name}: {out['error']}")
        return out


# ----------------------------------------------------------------------------- helpers
def ask(prompt, default=None):
    s = input(f"{prompt}{f' [{default}]' if default is not None else ''}: ").strip()
    return s if s else (str(default) if default is not None else "")


def pick_story(ac, level_name):
    st = ac.tapir("GetStories")
    stories = st["stories"]
    print("\nStoreys in your project:")
    for s in stories:
        print(f"  {s['index']:>3}  {s.get('name', ''):<25} level {s['level']:+.2f} m")
    guess = None
    keys = {"SOUS-SOL": ["sous", "sol", "basement", "-1"], "RDC": ["rdc", "rez", "ground", "0"],
            "ETAGE": ["etage", "étage", "1er", "first", "1"]}[level_name]
    for s in stories:
        if any(k in s.get("name", "").lower() for k in keys[:-1]):
            guess = s["index"]; break
    if guess is None:
        guess = {"SOUS-SOL": -1, "RDC": 0, "ETAGE": 1}[level_name]
    idx = int(ask(f"Storey index for {level_name}", guess))
    story = next(s for s in stories if s["index"] == idx)
    return story


def ensure_layers(ac):
    names = [TYPES[k][0] for k in TYPES] + EXTRA_LAYERS
    try:
        ac.tapir("CreateLayers", {"layerDataArray": [{"name": n, "isHidden": False, "isLocked": False}
                                                    for n in names], "overwriteExisting": True})
    except Exception as e:
        print("  (CreateLayers:", e, ")")
    attrs = ac.tapir("GetAttributesByType", {"attributeType": "Layer"})["attributes"]
    idx = {a["name"]: int(a["index"]) for a in attrs}
    missing = [n for n in names if n not in idx]
    if missing:
        sys.exit(f"Could not create layers {missing}. Create them by hand (Options > Element Attributes > Layers) and rerun.")
    print("  Layers ready:", ", ".join(names))
    return idx


def list_lamps(ac):
    try:
        parts = ac.tapir("GetAvailableLibraryParts", {"filterByTypeId": "Lamp"})["libraryParts"]
        return sorted({p["documentName"] for p in parts if p.get("documentName")})
    except Exception:
        try:
            parts = ac.tapir("FindLibraryParts", {"kind": "Object"})["libraryParts"]
            return sorted({p["name"] for p in parts})
        except Exception:
            return []


def choose_parts(ac, needed):
    choices = {}
    if os.path.exists(CHOICES):
        with open(CHOICES, encoding="utf-8") as f:
            choices = json.load(f)
    lamps = None
    for t in needed:
        if t in choices:
            continue
        if lamps is None:
            lamps = list_lamps(ac)
            print(f"\n{len(lamps)} lamp library parts found in the loaded ArchiCAD library.")
        layer, label, kws, _ = TYPES[t]
        ranked = sorted(lamps, key=lambda n: min([i for i, k in enumerate(kws) if k in n.lower()] or [99]))
        ranked = [n for n in ranked if any(k in n.lower() for k in kws)][:12] or lamps[:12]
        print(f"\nLibrary lamp for  >> {label} <<")
        for i, n in enumerate(ranked, 1):
            print(f"  {i:>2}. {n}")
        print("   d. open ArchiCAD's Lamp Settings dialog and pick it there")
        print("   t. type the exact library part name")
        a = ask("Choice", 1).lower()
        if a == "d":
            r = ac.tapir("PickLibraryPart", {"elementType": "Lamp"})
            if r.get("cancelled"):
                sys.exit("Cancelled.")
            name = r["libPart"]["name"]
        elif a == "t":
            name = ask("Library part name")
        else:
            name = ranked[int(a) - 1]
        choices[t] = name
        print(f"  -> {label}: {name}")
        with open(CHOICES, "w", encoding="utf-8") as f:
            json.dump(choices, f, ensure_ascii=False, indent=1)
    return choices


def calibrate(ac, lvl, story, fit_scale):
    print(f"\nIn ArchiCAD, open the FLOOR PLAN of storey '{story.get('name', story['index'])}'.")
    print("You will click 2 corners of the ELEVATOR SHAFT (outer face of the walls), as seen in plan:")
    input("  Press Enter, then click in ArchiCAD the BOTTOM-LEFT corner of the elevator shaft...")
    p1 = ac.tapir("GetPointFromUser", {"prompt": "Elevator shaft: BOTTOM-LEFT corner"})["position"]
    input("  Press Enter, then click the BOTTOM-RIGHT corner of the elevator shaft...")
    p2 = ac.tapir("GetPointFromUser", {"prompt": "Elevator shaft: BOTTOM-RIGHT corner"})["position"]
    (ax, ay), (bx, by) = lvl["elevator"][0], lvl["elevator"][1]
    d_data = math.atan2(by - ay, bx - ax)
    d_model = math.atan2(p2["y"] - p1["y"], p2["x"] - p1["x"])
    rot = d_model - d_data
    len_data = math.hypot(bx - ax, by - ay)
    len_model = math.hypot(p2["x"] - p1["x"], p2["y"] - p1["y"])
    ratio = len_model / len_data if len_data else 1
    print(f"  Elevator width: model {len_model:.2f} m / sketch {len_data:.2f} m (ratio {ratio:.3f}); "
          f"rotation {math.degrees(rot):.1f}°")
    scale = ratio if fit_scale else 1.0
    c, s = math.cos(rot) * scale, math.sin(rot) * scale

    def tf(pt):
        x, y = pt[0] - ax, pt[1] - ay
        return p1["x"] + c * x - s * y, p1["y"] + s * x + c * y
    return tf, rot, scale


def run(ac, name, lvl, fit_scale, dry):
    print(f"\n=========== {lvl['title']} ===========")
    story = pick_story(ac, name)
    layers = ensure_layers(ac)
    needed = sorted({i["type"] for i in lvl["items"] if i["type"] in TYPES})
    parts = choose_parts(ac, needed)
    tf, rot, scale = calibrate(ac, lvl, story, fit_scale)
    floor, level_z = story["index"], story["level"]

    lamps, polys = [], []
    for it in lvl["items"]:
        t = it["type"]
        if t in TYPES:
            layer, label, _, h = TYPES[t]
            x, y = tf(it["pos"])
            d = {"libraryPartName": parts[t], "coordinates": {"x": x, "y": y, "z": level_z + h},
                 "floorIndex": floor, "layerIndex": layers[layer], "angle": it.get("angle", 0.0) + rot}
            if t in ("panel", "laser"):
                d["dimensions"] = {"x": max(it["length"] * scale, 0.1),
                                   "y": max(it["width"] * scale, 0.1), "z": 0.08}
            lamps.append(d)
        elif t in ("rail", "note"):
            layer = "E-RAIL-MAGNETIQUE" if t == "rail" else "E-ANNOTATION"
            pts = [tf(p) for p in it["points"]]
            polys.append({"floorInd": floor, "layerIndex": layers[layer],
                          "coordinates": [{"x": px, "y": py} for px, py in pts]})

    print(f"\n  {len(lamps)} lamps and {len(polys)} rails/notes to place on storey {floor}.")
    if dry:
        print("  --dry-run: nothing placed."); return
    if ask("  Place them now? (y/n)", "y").lower() != "y":
        return

    created, errors = [], []
    for i in range(0, len(lamps), 50):
        r = ac.tapir("CreateLamps", {"lampsData": lamps[i:i + 50]})
        for j, e in enumerate(r.get("elements", [])):
            (created.append(e["elementId"]) if "elementId" in e else errors.append((lamps[i + j]["libraryPartName"], e)))
    if polys:
        r = ac.tapir("CreatePolylines", {"polylinesData": polys})
        for e in r.get("elements", []):
            (created.append(e["elementId"]) if "elementId" in e else errors.append(("polyline", e)))

    log = os.path.join(HERE, f"placed_{name}.json")
    old = []
    if os.path.exists(log):
        with open(log) as f:
            old = json.load(f)
    with open(log, "w") as f:
        json.dump(old + created, f, indent=1)
    print(f"  Placed {len(created)} elements (log: {log}).")
    for n, e in errors[:10]:
        print("  ERROR", n, e)
    if errors:
        print(f"  {len(errors)} errors. If a library part name is wrong, delete library_choices.json and rerun.")


def undo(ac, name):
    log = os.path.join(HERE, f"placed_{name}.json")
    if not os.path.exists(log):
        sys.exit(f"Nothing to undo for {name}.")
    with open(log) as f:
        ids = json.load(f)
    ac.tapir("DeleteElements", {"elements": [{"elementId": i} for i in ids]})
    os.remove(log)
    print(f"Deleted {len(ids)} elements placed for {name}.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", choices=LEVEL_ORDER)
    ap.add_argument("--port", type=int)
    ap.add_argument("--fit-scale", action="store_true",
                    help="also scale the layout so the elevator width matches your model")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--undo", action="store_true")
    a = ap.parse_args()
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    ac = ArchiCAD(a.port)
    try:
        v = ac.tapir("GetAddOnVersion")
        print("Connected to ArchiCAD, Tapir add-on", v.get("version"))
    except Exception:
        sys.exit("Tapir add-on not answering. Install it (Tapir Installer) and restart ArchiCAD.")
    levels = [a.level] if a.level else None
    if not levels:
        s = ask("Level to place: SOUS-SOL, RDC, ETAGE or ALL", "ALL").upper()
        levels = LEVEL_ORDER if s == "ALL" else [s]
    for name in levels:
        if a.undo:
            undo(ac, name)
        else:
            run(ac, name, data[name], a.fit_scale, a.dry_run)
    print("\nDone.")


if __name__ == "__main__":
    main()
