#!/usr/bin/env python3
"""
Exercice II (EFM Local - DR Casablanca-Settat): draws the floor plan in ArchiCAD.

Needs: ArchiCAD 25-29 open (empty or existing project) + the free Tapir add-on
       (https://github.com/ENZYME-APD/tapir-archicad-automation -> "Download Installer").
       Python 3, standard library only.

Run:   python draw_exercice_II.py            (asks for the storey, then builds everything)
       python draw_exercice_II.py --undo     (deletes everything the script created)

It creates, on dedicated layers:
  - exterior walls 25 cm, partitions 10 cm and 20 cm (height 3.00 m)
  - 9 columns 25x25 (black squares of the plan)
  - 5 doors, 6 windows with the sill heights (allèges) of the plan
  - the floor slab and the 6 rooms as zones (with their areas)
Origin (0,0) = outer bottom-left corner of the 7.00 m facade (bottom of the 3.70 m wing).
All dimensions are in metres, taken from the dimension lines of the PDF.
"""
import argparse
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "created_elements.json")

WALL_H = 3.00      # hauteur des murs
DOOR_H = 2.10      # hauteur des portes
WIN_TOP = 2.20     # hauteur sous linteau des fenêtres
EXT, P10, P20 = 0.25, 0.10, 0.20

LAYERS = ["A-MURS-EXTERIEURS", "A-CLOISONS", "A-POTEAUX", "A-PORTES", "A-FENETRES", "A-DALLE", "A-ZONES"]

# --- Walls: centre lines (begin, end), thickness, layer ---------------------------------
WALLS = {
    # exterior envelope (outer faces: 0..7.00 wide; left wing 1.50..11.10, right wing 0..10.10)
    "ext_left":         ((0.125, 1.625), (0.125, 10.975), EXT, "A-MURS-EXTERIEURS"),
    "ext_top_left":     ((0.125, 10.975), (3.675, 10.975), EXT, "A-MURS-EXTERIEURS"),
    "ext_step_top":     ((3.675, 10.975), (3.675, 9.975), EXT, "A-MURS-EXTERIEURS"),
    "ext_top_right":    ((3.675, 9.975), (6.875, 9.975), EXT, "A-MURS-EXTERIEURS"),
    "ext_right":        ((6.875, 9.975), (6.875, 0.125), EXT, "A-MURS-EXTERIEURS"),
    "ext_bottom_right": ((6.875, 0.125), (3.425, 0.125), EXT, "A-MURS-EXTERIEURS"),
    "ext_step_bottom":  ((3.425, 0.125), (3.425, 1.625), EXT, "A-MURS-EXTERIEURS"),
    "ext_bottom_left":  ((3.425, 1.625), (0.125, 1.625), EXT, "A-MURS-EXTERIEURS"),
    # partitions
    "bed_bath":         ((0.125, 6.80), (2.50, 6.80), P10, "A-CLOISONS"),      # chambre / SDB
    "bath_corridor":    ((2.50, 4.85), (2.50, 7.90), P10, "A-CLOISONS"),       # SDB / dégagement
    "corridor_top":     ((2.50, 7.90), (3.60, 7.90), P10, "A-CLOISONS"),       # fond du dégagement
    "corridor_right":   ((3.60, 9.975), (3.60, 4.85), P10, "A-CLOISONS"),      # dégagement / chambre 1 + cuisine
    "ch1_kitchen":      ((3.60, 6.80), (6.875, 6.80), P10, "A-CLOISONS"),      # chambre 1 / cuisine
    "bath_living":      ((0.125, 4.85), (2.50, 4.85), P20, "A-CLOISONS"),      # SDB / séjour (20 cm)
    "kitchen_living":   ((3.60, 4.85), (6.875, 4.85), P20, "A-CLOISONS"),      # cuisine / séjour (20 cm)
}

# --- Doors: wall, distance from the wall's begin point to the door centre, width ----------
DOORS = [
    ("corridor_top",    0.55, 0.90, "Porte chambre 2"),
    ("corridor_right",  2.575, 0.90, "Porte chambre 1"),
    ("corridor_right",  3.775, 0.90, "Porte cuisine"),
    ("bath_corridor",   1.35, 0.90, "Porte SDB"),
    ("ext_bottom_left", 1.25, 1.05, "Porte d'entrée"),
]

# --- Windows: wall, centre offset, width, sill (allège) -----------------------------------
WINDOWS = [
    ("ext_left",  7.075, 1.00, 1.10, "Fenêtre chambre 2"),
    ("ext_left",  4.225, 0.90, 1.60, "Fenêtre SDB"),
    ("ext_left",  1.125, 1.20, 1.10, "Fenêtre séjour"),
    ("ext_right", 1.625, 1.00, 1.10, "Fenêtre chambre 1"),
    ("ext_right", 4.125, 0.90, 1.10, "Fenêtre cuisine"),
    ("ext_right", 7.225, 1.20, 1.10, "Fenêtre séjour"),
]

# --- Columns (centre, width, depth) -------------------------------------------------------
COLUMNS = [
    ((0.125, 10.975), 0.25, 0.25), ((3.675, 10.975), 0.25, 0.25), ((6.875, 9.975), 0.25, 0.25),
    ((0.125, 4.85), 0.25, 0.25), ((3.60, 4.85), 0.25, 0.25), ((6.875, 4.85), 0.25, 0.25),
    ((0.125, 1.625), 0.25, 0.25), ((3.425, 0.125), 0.25, 0.25), ((6.875, 0.125), 0.25, 0.25),
]

# --- Slab outline (outer faces) and rooms -------------------------------------------------
SLAB = [(0, 1.50), (0, 11.10), (3.80, 11.10), (3.80, 10.10), (7.00, 10.10), (7.00, 0), (3.30, 0), (3.30, 1.50)]
ZONES = [
    ("Chambre 2", "1", [(0.25, 6.85), (2.45, 6.85), (2.45, 7.95), (3.55, 7.95), (3.55, 10.85), (0.25, 10.85)]),
    ("Chambre 1", "2", [(3.65, 6.85), (6.75, 6.85), (6.75, 9.85), (3.65, 9.85)]),
    ("Cuisine", "3", [(3.65, 4.95), (6.75, 4.95), (6.75, 6.75), (3.65, 6.75)]),
    ("Salle de bain", "4", [(0.25, 4.95), (2.45, 4.95), (2.45, 6.75), (0.25, 6.75)]),
    ("Dégagement", "5", [(2.55, 4.75), (3.55, 4.75), (3.55, 7.85), (2.55, 7.85)]),
    ("Séjour", "6", [(0.25, 1.75), (3.55, 1.75), (3.55, 0.25), (6.75, 0.25), (6.75, 4.75), (0.25, 4.75)]),
]


# ----------------------------------------------------------------------------- API
class ArchiCAD:
    def __init__(self, port=None):
        for p in ([port] if port else range(19723, 19744)):
            self.url = f"http://127.0.0.1:{p}"
            try:
                self._post({"command": "API.IsAlive"})
                return
            except Exception:
                continue
        sys.exit("ArchiCAD not found: open ArchiCAD with a project first.")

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
        if isinstance(out, dict) and set(out) == {"error"}:
            raise RuntimeError(f"{name}: {out['error']}")
        return out


def xy(p):
    return {"x": p[0], "y": p[1]}


def collect(result, label, created, errors):
    for e in result.get("elements", []):
        if "elementId" in e:
            created.append(e["elementId"])
        else:
            errors.append((label, e.get("error", e)))
    return [e.get("elementId") for e in result.get("elements", [])]


def build(ac, story_index, level):
    created, errors = [], []

    # layers
    ac.tapir("CreateLayers", {"layerDataArray": [{"name": n, "isHidden": False, "isLocked": False} for n in LAYERS],
                              "overwriteExisting": True})
    lay = {a["name"]: int(a["index"]) for a in ac.tapir("GetAttributesByType", {"attributeType": "Layer"})["attributes"]}

    # walls
    names = list(WALLS)
    data = []
    for n in names:
        b, e, t, layer = WALLS[n]
        data.append({"begCoordinate": xy(b), "endCoordinate": xy(e), "floorIndex": story_index, "zCoordinate": 0.0,
                     "height": WALL_H, "thickness": t, "structureType": "Basic",
                     "referenceLineLocation": "Center", "layerIndex": lay[layer]})
    ids = collect(ac.tapir("CreateWalls", {"wallsData": data}), "wall", created, errors)
    wall_id = dict(zip(names, ids))
    print(f"  walls: {sum(1 for i in ids if i)} / {len(names)}")

    # doors & windows (hosted in their walls)
    dd = [{"ownerWallId": wall_id[w], "centerOffset": off, "width": wd, "height": DOOR_H, "sillHeight": 0.0,
           "layerIndex": lay["A-PORTES"]} for w, off, wd, _ in DOORS if wall_id.get(w)]
    ids = collect(ac.tapir("CreateDoors", {"doorsData": dd}), "door", created, errors)
    print(f"  doors: {sum(1 for i in ids if i)} / {len(DOORS)}")
    wd_ = [{"ownerWallId": wall_id[w], "centerOffset": off, "width": wd, "height": round(WIN_TOP - sill, 3),
            "sillHeight": sill, "layerIndex": lay["A-FENETRES"]} for w, off, wd, sill, _ in WINDOWS if wall_id.get(w)]
    ids = collect(ac.tapir("CreateWindows", {"windowsData": wd_}), "window", created, errors)
    print(f"  windows: {sum(1 for i in ids if i)} / {len(WINDOWS)}")

    # columns
    cd = [{"coordinates": {"x": c[0], "y": c[1], "z": level}, "floorIndex": story_index, "height": WALL_H,
           "width": w, "depth": d, "circleBased": False, "coreAnchor": "Center", "layerIndex": lay["A-POTEAUX"]}
          for c, w, d in COLUMNS]
    ids = collect(ac.tapir("CreateColumns", {"columnsData": cd}), "column", created, errors)
    print(f"  columns: {sum(1 for i in ids if i)} / {len(COLUMNS)}")

    # floor slab
    ids = collect(ac.tapir("CreateSlabs", {"slabsData": [{
        "level": level, "floorIndex": story_index, "thickness": 0.20, "referencePlaneLocation": "Top",
        "polygonCoordinates": [xy(p) for p in SLAB], "layerIndex": lay["A-DALLE"]}]}), "slab", created, errors)
    print(f"  slab: {sum(1 for i in ids if i)} / 1")

    # zones (rooms)
    zd = []
    for name, num, poly in ZONES:
        cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
        zd.append({"name": name, "numberStr": num, "floorIndex": story_index, "layerIndex": lay["A-ZONES"],
                   "stampPosition": {"x": cx, "y": cy}, "allowOverlap": True,
                   "geometry": {"polygonCoordinates": [xy(p) for p in poly]}})
    try:
        ids = collect(ac.tapir("CreateZones", {"zonesData": zd}), "zone", created, errors)
        print(f"  zones: {sum(1 for i in ids if i)} / {len(ZONES)}")
    except Exception as ex:
        errors.append(("zones", str(ex)))

    with open(LOG, "w") as f:
        json.dump(created, f, indent=1)
    print(f"\nCreated {len(created)} elements (log: {LOG}).")
    for what, err in errors:
        print("  ERROR", what, err)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int)
    ap.add_argument("--undo", action="store_true")
    a = ap.parse_args()
    ac = ArchiCAD(a.port)
    try:
        print("Tapir", ac.tapir("GetAddOnVersion").get("version"))
    except Exception:
        sys.exit("Tapir add-on not answering: install it (Tapir Installer) and restart ArchiCAD.")

    if a.undo:
        if not os.path.exists(LOG):
            sys.exit("Nothing to undo.")
        ids = json.load(open(LOG))
        ac.tapir("DeleteElements", {"elements": [{"elementId": i} for i in ids]})
        os.remove(LOG)
        print(f"Deleted {len(ids)} elements.")
        return

    st = ac.tapir("GetStories")
    print("Storeys:")
    for s in st["stories"]:
        print(f"  {s['index']:>3}  {s.get('name', ''):<20} {s['level']:+.2f} m")
    v = input(f"Storey index to draw on [{st.get('actStory', 0)}]: ").strip()
    idx = int(v) if v else st.get("actStory", 0)
    story = next(s for s in st["stories"] if s["index"] == idx)
    build(ac, idx, story["level"])
    print("Done. In ArchiCAD: Ctrl+Shift+F (Fit in window) on the floor plan.")


if __name__ == "__main__":
    main()
