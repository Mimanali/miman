"""Local AI models. Talks to any local OpenAI-compatible server: Ollama (default, http://127.0.0.1:11434/v1),
LM Studio or llama.cpp's server. Nothing leaves the computer. Model management uses Ollama's own API.
"""
from __future__ import annotations

import base64
import json
import logging
import mimetypes
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("miman.llm")

# Profiles chosen for an 8 GB VRAM laptop GPU (one model loaded at a time; Q4 quantization).
RECOMMENDED = {
    "8gb": {"chat": "qwen2.5:7b-instruct-q4_K_M", "vision": "qwen2.5vl:7b",
            "note": "chat ≈4.7 GB VRAM, vision ≈6 GB VRAM: Ollama unloads one before loading the other"},
    "small": {"chat": "qwen2.5:3b-instruct-q4_K_M", "vision": "gemma3:4b",
              "note": "for 4-6 GB VRAM or CPU only"},
}
MODEL_INFO = {
    "qwen2.5:7b-instruct-q4_K_M": "Qwen2.5 7B (Apache 2.0) - chat + tool calling, FR/EN/AR",
    "qwen2.5:3b-instruct-q4_K_M": "Qwen2.5 3B - lighter chat + tool calling",
    "qwen2.5vl:7b": "Qwen2.5-VL 7B (Apache 2.0) - reads plans, photos, scans",
    "gemma3:4b": "Gemma 3 4B - light vision model",
}


class LLMError(RuntimeError):
    pass


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict
    raw_arguments: str = ""


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall]
    raw_message: dict


def image_part(path: str | Path, max_side: int = 1600) -> dict:
    """Image as an OpenAI-style content part (base64 data URI), downscaled for VRAM/latency."""
    p = Path(path)
    data = p.read_bytes()
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    try:
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(data))
        if max(im.size) > max_side or mime not in ("image/png", "image/jpeg"):
            im = im.convert("RGB"); im.thumbnail((max_side, max_side))
            buf = BytesIO(); im.save(buf, "JPEG", quality=90); data, mime = buf.getvalue(), "image/jpeg"
    except ImportError:
        pass
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}}


class LocalLLM:
    def __init__(self, base_url: str = "http://127.0.0.1:11434/v1", timeout: float = 600):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ inference
    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer local"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise LLMError(f"Local model server error {e.code}: {e.read().decode(errors='ignore')[:300]}") from e
        except urllib.error.URLError as e:
            raise LLMError("The local AI server is not running. Start Ollama (or LM Studio) and try again.") from e

    def chat(self, model: str, messages: list[dict], tools: list[dict] | None = None, temperature: float = 0.2,
             json_schema: dict | None = None, max_tokens: int = 4096) -> Reply:
        body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        if json_schema:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "result", "schema": json_schema, "strict": True}}
        r = self._post("/chat/completions", body)
        msg = r["choices"][0]["message"]
        calls = []
        for i, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function", {})
            raw = fn.get("arguments") or "{}"
            try:
                args = _loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                args = {"__invalid_json__": raw}
            calls.append(ToolCall(tc.get("id") or f"call_{i}", fn.get("name", ""), args or {}, raw if isinstance(raw, str) else json.dumps(raw)))
        text = msg.get("content") or ""
        if not calls and tools and text:
            calls, text = _calls_from_text(text, {t["function"]["name"] for t in tools})
        return Reply(text, calls, msg)

    def available(self) -> bool:
        try:
            req = urllib.request.Request(self.base + "/models")
            with urllib.request.urlopen(req, timeout=3) as r:
                json.load(r)
            return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        try:
            with urllib.request.urlopen(self.base + "/models", timeout=5) as r:
                return [m["id"] for m in json.load(r).get("data", [])]
        except Exception:
            return []


_TC = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


_ARITH = re.compile(r"(?<![\w.\"])(-?\d+(?:\.\d+)?)\s*([*/])\s*(\d+(?:\.\d+)?)(?![\w.])")


def _loads(s: str):
    """json.loads that also accepts simple arithmetic small models sometimes write (25 / 100, 2 * 3.5)."""
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        fixed = _ARITH.sub(lambda m: repr(float(m.group(1)) / float(m.group(3)) if m.group(2) == "/"
                                          else float(m.group(1)) * float(m.group(3))), s)
        return json.loads(fixed)


def _calls_from_text(text: str, names: set[str]) -> tuple[list[ToolCall], str]:
    """Some local servers return the model's tool calls as text. Recognised forms:
    <tool_call>{"name":..,"arguments":{..}}</tool_call> (Qwen / Hermes), a bare {"name":..,"arguments":..} JSON
    object, and 'functions.NAME:{json}'."""
    calls = []
    for i, m in enumerate(_TC.finditer(text)):
        try:
            o = _loads(m.group(1))
            if o.get("name") in names:
                calls.append(ToolCall(f"call_t{i}", o["name"], o.get("arguments") or {}, json.dumps(o.get("arguments") or {})))
        except json.JSONDecodeError:
            pass
    if calls:
        return calls, _TC.sub("", text).strip()
    m = re.match(r"\s*functions\.(\w+)\s*:?\s*(\{.*\})?\s*$", text, re.S)
    if m and m.group(1) in names:
        args = {}
        if m.group(2):
            try:
                args = _loads(m.group(2))
            except json.JSONDecodeError:
                args = {"__invalid_json__": m.group(2)}
        return [ToolCall("call_f0", m.group(1), args, m.group(2) or "{}")], ""
    t = text.strip().strip("`")
    if t.startswith("json"):
        t = t[4:]
    if t.startswith("{") and '"name"' in t:
        try:
            o = _loads(t)
            if o.get("name") in names:
                return [ToolCall("call_j0", o["name"], o.get("arguments") or o.get("parameters") or {}, "")], ""
        except json.JSONDecodeError:
            pass
    return [], text


class OllamaManager:
    """Download / list / delete / load-unload models through Ollama's native API (localhost only)."""

    def __init__(self, host: str = "http://127.0.0.1:11434"):
        self.host = host.rstrip("/")

    def _req(self, path, body=None, method=None, timeout=10):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.host + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout)

    def installed(self) -> bool:
        return bool(shutil.which("ollama"))

    def running(self) -> bool:
        try:
            self._req("/api/version").close(); return True
        except Exception:
            return False

    def start_server(self) -> bool:
        exe = shutil.which("ollama")
        if not exe:
            return False
        flags = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        return True

    def models(self) -> list[dict]:
        with self._req("/api/tags") as r:
            return [{"name": m["name"], "size_gb": round(m.get("size", 0) / 2**30, 2),
                     "family": m.get("details", {}).get("family", ""), "quant": m.get("details", {}).get("quantization_level", "")}
                    for m in json.load(r).get("models", [])]

    def loaded(self) -> list[dict]:
        with self._req("/api/ps") as r:
            return [{"name": m["name"], "vram_gb": round(m.get("size_vram", 0) / 2**30, 2)} for m in json.load(r).get("models", [])]

    def pull(self, name: str, progress=lambda status, done, total: None):
        with self._req("/api/pull", {"model": name, "stream": True}, timeout=None) as r:
            for line in r:
                if not line.strip():
                    continue
                ev = json.loads(line)
                if "error" in ev:
                    raise LLMError(ev["error"])
                progress(ev.get("status", ""), ev.get("completed", 0), ev.get("total", 0))

    def delete(self, name: str):
        self._req("/api/delete", {"model": name}, method="DELETE").close()

    def unload(self, name: str):
        """Free VRAM: keep_alive 0 unloads the model immediately."""
        self._req("/api/generate", {"model": name, "keep_alive": 0}, timeout=30).close()

    def load(self, name: str):
        self._req("/api/generate", {"model": name, "keep_alive": "30m"}, timeout=300).close()


def gpu_status() -> dict:
    smi = shutil.which("nvidia-smi")
    res = {"gpu": None}
    if smi:
        try:
            out = subprocess.run([smi, "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0]
            name, tot, used = [x.strip() for x in out.split(",")]
            res = {"gpu": name, "vram_total_mb": int(tot), "vram_used_mb": int(used)}
        except Exception as e:
            res["error"] = str(e)
    try:
        import psutil
        vm = psutil.virtual_memory()
        res.update(ram_total_gb=round(vm.total / 2**30, 1), ram_used_gb=round((vm.total - vm.available) / 2**30, 1))
    except ImportError:
        pass
    return res


def suggest_profile() -> str:
    g = gpu_status()
    return "8gb" if g.get("vram_total_mb", 0) >= 7500 else "small"
