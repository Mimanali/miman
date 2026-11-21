"""Archicad simulator for tests: answers on a local port like Archicad's JSON API + the Tapir add-on.

Every Tapir request is validated against the official Tapir input schema (fixtures/tapir_schemas.json,
extracted from github.com/ENZYME-APD/tapir-archicad-automation, MIT licence), so a wrong field name or shape
fails the test exactly where the real Archicad would refuse it. The model is kept in memory.
This is NOT Archicad: it proves the requests are well-formed and the logic is right, not Archicad's geometry.
"""
from __future__ import annotations

import json
import math
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import jsonschema

SCHEMAS = json.loads((Path(__file__).parent / "fixtures" / "tapir_schemas.json").read_text())


def _validator(schema):
    root = dict(SCHEMAS["defs"])
    root["__s"] = schema
    return jsonschema.Draft7Validator({"$ref": "#/__s", **root})


class Model:
    def __init__(self):
        self.elements: dict[str, dict] = {}
        self.stories = [{"index": 0, "floorId": 1, "name": "RDC", "level": 0.0, "height": 3.0, "dispOnSections": True},
                        {"index": 1, "floorId": 2, "name": "Etage 1", "level": 3.0, "height": 3.0, "dispOnSections": True}]
        self.act = 0
        self.layers = [{"index": 1, "name": "Archicad Layer"}]
        self.selection: list[str] = []
        self.calls: list[tuple[str, dict]] = []
        self.saved = 0

    def add(self, etype, floor, layer, details):
        g = str(uuid.uuid4()).upper()
        self.elements[g] = {"type": etype, "floorIndex": floor, "layerIndex": layer or 1, "details": details}
        return {"elementId": {"guid": g}}


class Handler(BaseHTTPRequestHandler):
    model: Model = None
    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            result = self.dispatch(body)
            out = {"succeeded": True, "result": result}
        except jsonschema.ValidationError as e:
            out = {"succeeded": True, "result": {"addOnCommandResponse": {"error": {"code": 400, "message": f"schema: {e.message} at {list(e.absolute_path)}"}}}}
        except KeyError as e:
            out = {"succeeded": False, "error": {"code": 404, "message": f"unknown {e}"}}
        self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(out).encode())

    def dispatch(self, body):
        c = body["command"]
        if c == "API.IsAlive":
            return {"isAlive": True}
        if c == "API.GetProductInfo":
            return {"version": 27, "buildNumber": 5060, "languageCode": "FRA"}
        if c != "API.ExecuteAddOnCommand":
            raise KeyError(c)
        p = body["parameters"]
        name = p["addOnCommandId"]["commandName"]
        params = p.get("addOnCommandParameters", {})
        spec = SCHEMAS["commands"][name]
        if spec["in"]:
            _validator(spec["in"]).validate(params)
        self.model.calls.append((name, params))
        return {"addOnCommandResponse": getattr(self, "c_" + name)(params)}

    # ------------------------------------------------------------------ commands
    def c_GetAddOnVersion(self, p): return {"version": "1.9.0"}
    def c_GetCommands(self, p): return {"commands": [{"name": n, "group": "x", "version": v["version"], "description": ""} for n, v in SCHEMAS["commands"].items()]}
    def c_GetProjectInfo(self, p): return {"isUntitled": False, "isTeamwork": False, "projectName": "Test villa", "projectPath": "C:/Projets/test.pln", "projectLocation": "C:/Projets/test.pln"}
    def c_GetStories(self, p): return {"firstStory": 0, "lastStory": len(self.model.stories) - 1, "actStory": self.model.act, "skipNullFloor": False, "stories": self.model.stories}
    def c_SetStories(self, p):
        self.model.stories = [{"floorId": i + 1, "height": 3.0, **s} for i, s in enumerate(p["stories"])]
        return {"success": True}
    def c_GetSelectedElements(self, p): return {"elements": [{"elementId": {"guid": g}} for g in self.model.selection]}
    def c_GetElementsByType(self, p): return {"elements": [{"elementId": {"guid": g}} for g, e in self.model.elements.items() if e["type"] == p["elementType"]]}
    def c_GetDetailsOfElements(self, p):
        out = []
        for e in p["elements"]:
            el = self.model.elements.get(e["elementId"]["guid"])
            out.append({"error": {"code": 1, "message": "not found"}} if not el else
                       {"elementId": e["elementId"], "type": el["type"], "id": "", "floorIndex": el["floorIndex"],
                        "layerIndex": el["layerIndex"], "drawIndex": 1, "details": el["details"]})
        return {"detailsOfElements": out}
    def c_GetAttributesByType(self, p): return {"attributes": [{"attributeId": {"guid": str(uuid.uuid5(uuid.NAMESPACE_DNS, l["name"]))}, **l} for l in self.model.layers]}
    def c_CreateLayers(self, p):
        for l in p["layerDataArray"]:
            if not any(x["name"] == l["name"] for x in self.model.layers):
                self.model.layers.append({"index": len(self.model.layers) + 1, "name": l["name"]})
        return {"attributeIds": [{"attributeId": {"guid": str(uuid.uuid4())}} for _ in p["layerDataArray"]]}
    def c_GetAvailableLibraryParts(self, p):
        names = {"Door": ["Porte 27", "Door Double 27"], "Window": ["Fenêtre 27", "Window Double 27"], "Lamp": ["Spot Light 27", "Pendant Lamp 27"]}
        sel = names.get(p.get("filterByTypeId"), sum(names.values(), []))
        return {"libraryParts": [{"documentName": n, "index": i, "guid": str(uuid.uuid4())} for i, n in enumerate(sel)]}

    def _create(self, items, etype, fn):
        return {"elements": [self.model.add(etype, it.get("floorIndex", self.model.act), it.get("layerIndex"), fn(it)) for it in items]}
    def c_CreateWalls(self, p):
        return self._create(p["wallsData"], "Wall", lambda w: {"geometryType": "Straight", "begCoordinate": w["begCoordinate"],
            "endCoordinate": w["endCoordinate"], "height": w.get("height", 3.0), "begThickness": w.get("thickness", 0.3),
            "endThickness": w.get("thickness", 0.3), "zCoordinate": w.get("zCoordinate", 0.0), "bottomOffset": 0.0, "offset": 0.0,
            "structureType": "Basic"})
    def c_CreateSlabs(self, p):
        return self._create(p["slabsData"], "Slab", lambda s: {"thickness": s.get("thickness", 0.3), "level": s["level"],
            "polygonOutline": s["polygonCoordinates"], "zCoordinate": s["level"]})
    def c_CreateColumns(self, p):
        return self._create(p["columnsData"], "Column", lambda c: {"origin": {"x": c["coordinates"]["x"], "y": c["coordinates"]["y"]},
            "zCoordinate": c["coordinates"]["z"], "height": c.get("height", 3.0), "segments": [{"width": c.get("width", .3), "depth": c.get("depth", .3)}]})
    def c_CreateBeams(self, p):
        return self._create(p["beamsData"], "Beam", lambda b: {"begCoordinate": b["begCoordinate"], "endCoordinate": b["endCoordinate"],
            "zCoordinate": b["zCoordinate"], "width": b.get("width", .2), "height": b.get("height", .4)})
    def _opening(self, items, etype):
        out = []
        for o in items:
            wall = self.model.elements.get(o["ownerWallId"]["guid"])
            if not wall or wall["type"] != "Wall":
                out.append({"error": {"code": 2, "message": "owner wall not found"}}); continue
            out.append(self.model.add(etype, wall["floorIndex"], o.get("layerIndex"), {"ownerElementId": o["ownerWallId"],
                "ownerElementType": "Wall", "width": o.get("width", .9), "height": o.get("height", 2.1),
                "sillHeight": o.get("sillHeight", 0.0), "centerOffset": o["centerOffset"]}))
        return {"elements": out}
    def c_CreateDoors(self, p): return self._opening(p["doorsData"], "Door")
    def c_CreateWindows(self, p): return self._opening(p["windowsData"], "Window")
    def c_CreateRoofs(self, p):
        return self._create(p["roofsData"], "Roof", lambda r: {"level": r["level"], "thickness": r.get("thickness", .3),
            "polygonOutline": r["polygonCoordinates"], "angle": r.get("angle")})
    def c_CreateZones(self, p):
        return self._create(p["zonesData"], "Zone", lambda z: {"name": z["name"], "numberStr": z["numberStr"],
            "polygonOutline": z["geometry"].get("polygonCoordinates", [])})
    def c_CreateLamps(self, p): return self._create(p["lampsData"], "Lamp", lambda l: {"libPart": {"name": l["libraryPartName"]}})
    def c_CreatePolylines(self, p): return self._create(p["polylinesData"], "PolyLine", lambda l: {"coordinates": l["coordinates"]})

    def _modify(self, items, mapping=None):
        res = []
        for it in items:
            el = self.model.elements.get(it["elementId"]["guid"])
            if not el:
                res.append({"success": False, "error": {"code": 1, "message": "not found"}}); continue
            for k, v in it.items():
                if k == "elementId": continue
                if k == "thickness" and el["type"] == "Wall":
                    el["details"]["begThickness"] = el["details"]["endThickness"] = v
                elif k in ("width", "depth") and el["type"] == "Column":
                    el["details"]["segments"][0][k] = v
                else:
                    el["details"][k] = v
            res.append({"success": True})
        return {"executionResults": res}
    def c_ModifyWalls(self, p): return self._modify(p["wallsWithDetails"])
    def c_ModifySlabs(self, p): return self._modify(p["slabsWithDetails"])
    def c_ModifyColumns(self, p): return self._modify(p["columnsWithDetails"])
    def c_ModifyBeams(self, p): return self._modify(p["beamsWithDetails"])
    def c_ModifyWindows(self, p): return self._modify(p["windowsWithDetails"])
    def c_ModifyDoors(self, p): return self._modify(p["doorsWithDetails"])
    def c_ModifyRoofs(self, p): return self._modify(p["roofsWithDetails"])
    def c_DeleteElements(self, p):
        for e in p["elements"]:
            self.model.elements.pop(e["elementId"]["guid"], None)
        return {"executionResults": [{"success": True} for _ in p["elements"]]}
    def c_SaveProject(self, p):
        self.model.saved += 1
        return {"success": True}
    def c_SaveCurrentWindowAsImage(self, p):
        Path(p["imageFilePath"]).write_bytes(b"\x89PNG\r\n\x1a\n")
        return {"imageFilePath": p["imageFilePath"]}


def start(port=19723) -> tuple[ThreadingHTTPServer, Model]:
    model = Model()
    h = type("H", (Handler,), {"model": model})
    srv = ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, model


if __name__ == "__main__":
    import time
    srv, m = start()
    print("Archicad simulator on 19723 (Ctrl+C to stop)")
    while True:
        time.sleep(1)
