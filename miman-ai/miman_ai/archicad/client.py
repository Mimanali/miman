"""Connection to the running Archicad: official JSON API (API.*) + Tapir add-on commands.

Only commands that exist in the official API or in the Tapir command reference are used. Commands that
the installed Tapir version does not provide are reported as unsupported instead of being guessed.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

log = logging.getLogger("miman.archicad")
PORTS = range(19723, 19744)


class ArchicadError(RuntimeError):
    pass


class NotConnected(ArchicadError):
    pass


class Unsupported(ArchicadError):
    pass


@dataclass
class ConnectionInfo:
    port: int
    archicad_version: str = "?"
    build: str = ""
    language: str = ""
    tapir_version: str | None = None
    project_name: str = ""
    project_path: str = ""
    is_untitled: bool = True
    is_teamwork: bool = False
    tapir_commands: set[str] = field(default_factory=set)


class ArchicadClient:
    def __init__(self, port: int | None = None, timeout: float = 120.0):
        self.port = port
        self.timeout = timeout
        self.info: ConnectionInfo | None = None

    # ---------------------------------------------------------------- transport
    def _post(self, body: dict, port: int | None = None, timeout: float | None = None) -> dict:
        p = port or self.port
        if p is None:
            raise NotConnected("Archicad is not connected.")
        req = urllib.request.Request(f"http://127.0.0.1:{p}", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                res = json.load(r)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            raise NotConnected(f"Archicad does not answer on port {p}: {e}") from e
        if not res.get("succeeded", False):
            err = res.get("error", {})
            raise ArchicadError(err.get("message", str(err)) if isinstance(err, dict) else str(err))
        return res.get("result", {}) or {}

    def official(self, command: str, params: dict | None = None) -> dict:
        body = {"command": command}
        if params is not None:
            body["parameters"] = params
        return self._post(body)

    def tapir(self, name: str, params: dict | None = None) -> dict:
        if self.info and self.info.tapir_commands and name not in self.info.tapir_commands:
            raise Unsupported(f"The installed Tapir add-on has no '{name}' command. Update Tapir (Tapir › Check for Updates).")
        if self.info and self.info.tapir_version is None:
            raise Unsupported("The Tapir add-on is not installed in this Archicad: install it to create or modify elements.")
        t0 = time.time()
        res = self._post({"command": "API.ExecuteAddOnCommand", "parameters": {
            "addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": name},
            "addOnCommandParameters": params or {}}})
        out = res.get("addOnCommandResponse", res)
        log.debug("tapir %s %.2fs", name, time.time() - t0)
        if isinstance(out, dict) and set(out) == {"error"}:
            e = out["error"]
            raise ArchicadError(f"{name}: {e.get('message', e) if isinstance(e, dict) else e}")
        return out

    # ---------------------------------------------------------------- connection
    @staticmethod
    def discover() -> list[int]:
        found = []
        for p in PORTS:
            try:
                ArchicadClient(p, timeout=0.4)._post({"command": "API.IsAlive"}, timeout=0.4)
                found.append(p)
            except Exception:
                pass
        return found

    def connect(self) -> ConnectionInfo:
        ports = [self.port] if self.port else self.discover()
        if not ports:
            raise NotConnected("Archicad is not running, or its JSON interface is not answering (ports 19723-19743).")
        self.port = ports[0]
        info = ConnectionInfo(port=self.port)
        try:
            pi = self.official("API.GetProductInfo")
            info.archicad_version = str(pi.get("version", "?"))
            info.build = str(pi.get("buildNumber", ""))
            info.language = str(pi.get("languageCode", ""))
        except ArchicadError as e:
            log.warning("GetProductInfo failed: %s", e)
        self.info = info
        try:
            v = self._tapir_raw("GetAddOnVersion")
            info.tapir_version = v.get("version", "?")
        except Exception:
            info.tapir_version = None
        if info.tapir_version:
            try:
                cmds = self._tapir_raw("GetCommands").get("commands", [])
                info.tapir_commands = {c["name"] for c in cmds}
            except Exception:
                info.tapir_commands = set()   # older Tapir: unknown list, commands are tried directly
            try:
                p = self._tapir_raw("GetProjectInfo")
                info.project_name = p.get("projectName", "") or ""
                info.project_path = p.get("projectPath", "") or p.get("projectLocation", "") or ""
                info.is_untitled = bool(p.get("isUntitled", False))
                info.is_teamwork = bool(p.get("isTeamwork", False))
            except Exception as e:
                log.warning("GetProjectInfo failed: %s", e)
        log.info("Connected to Archicad %s (port %s), Tapir %s", info.archicad_version, info.port, info.tapir_version)
        return info

    def _tapir_raw(self, name, params=None):
        res = self._post({"command": "API.ExecuteAddOnCommand", "parameters": {
            "addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": name},
            "addOnCommandParameters": params or {}}}, timeout=10)
        return res.get("addOnCommandResponse", res)

    def is_alive(self) -> bool:
        try:
            self._post({"command": "API.IsAlive"}, timeout=2)
            return True
        except Exception:
            return False

    def ensure(self) -> ConnectionInfo:
        """Reconnect if Archicad was restarted or the port changed."""
        if self.info and self.is_alive():
            return self.info
        self.port = None if not self.info else self.port
        try:
            return self.connect()
        except NotConnected:
            self.port = None
            return self.connect()

    # ---------------------------------------------------------------- reading
    def stories(self) -> dict:
        return self.tapir("GetStories")

    def story_by_index(self, index: int) -> dict:
        for s in self.stories()["stories"]:
            if s["index"] == index:
                return s
        raise ArchicadError(f"No storey with index {index}.")

    def current_story(self) -> dict:
        st = self.stories()
        return next((s for s in st["stories"] if s["index"] == st.get("actStory", 0)), st["stories"][0])

    def selected(self) -> list[dict]:
        return self.tapir("GetSelectedElements").get("elements", [])

    def elements_of_type(self, element_type: str) -> list[dict]:
        r = self.tapir("GetElementsByType", {"elementType": element_type})
        return [e for e in r.get("elements", []) if "elementId" in e]

    def details(self, elements: list[dict]) -> list[dict]:
        if not elements:
            return []
        r = self.tapir("GetDetailsOfElements", {"elements": [{"elementId": e["elementId"]} for e in elements]})
        return r.get("detailsOfElements", [])

    def layers(self) -> list[dict]:
        return self.tapir("GetAttributesByType", {"attributeType": "Layer"}).get("attributes", [])

    def ensure_layers(self, names: list[str]) -> dict[str, int]:
        existing = {a["name"]: int(a["index"]) for a in self.layers()}
        missing = [n for n in names if n not in existing]
        if missing:
            self.tapir("CreateLayers", {"layerDataArray": [{"name": n, "isHidden": False, "isLocked": False}
                                                          for n in missing], "overwriteExisting": False})
            existing = {a["name"]: int(a["index"]) for a in self.layers()}
        return {n: existing[n] for n in names if n in existing}

    def library_parts(self, type_id: str | None = None, contains: str = "") -> list[str]:
        params = {"filterByTypeId": type_id} if type_id else {}
        try:
            parts = [p["documentName"] for p in self.tapir("GetAvailableLibraryParts", params).get("libraryParts", [])]
        except Unsupported:
            parts = [p["name"] for p in self.tapir("FindLibraryParts", {"kind": "Object", "nameContains": contains})
                     .get("libraryParts", [])]
        c = contains.lower()
        return sorted({p for p in parts if c in p.lower()})

    def save_window_image(self, path: str) -> str:
        """Saves what the current Archicad window shows (2D or 3D) as an image file."""
        r = self.tapir("SaveCurrentWindowAsImage", {"imageFilePath": path, "overwrite": True, "format": "png"})
        return r.get("imageFilePath", path)

    def save_project(self) -> None:
        self.tapir("SaveProject", {})
