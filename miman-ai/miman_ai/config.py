"""Settings, paths and logging. Everything is stored locally in the user's profile."""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def app_dir() -> Path:
    base = os.environ.get("APPDATA") if sys.platform == "win32" else None
    d = Path(base) / "MimanAI" if base else Path.home() / ".miman_ai"
    for sub in ("", "logs", "backups", "reports", "documents", "plans"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Settings:
    # Local AI server (OpenAI-compatible): Ollama (default), LM Studio or llama.cpp server.
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_backend: str = "ollama"                      # "ollama" | "openai-compatible"
    chat_model: str = "qwen2.5:7b-instruct-q4_K_M"   # text + tool calling, ~4.7 GB VRAM
    vision_model: str = "qwen2.5vl:7b"               # plans/photos, ~6 GB VRAM (loaded only when needed)
    temperature: float = 0.2
    archicad_port: int | None = None                 # None = auto-detect 19723..19743
    default_wall_height: float = 3.00
    default_slab_thickness: float = 0.20
    language: str = "auto"                           # auto | fr | en | ar | darija
    always_on_top: bool = False
    compact_mode: bool = False
    backup_before_changes: bool = True
    web_research_enabled: bool = False               # optional, off by default
    extra: dict = field(default_factory=dict)

    @classmethod
    def load(cls) -> "Settings":
        p = app_dir() / "settings.json"
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            return cls(**known)
        except Exception:
            s = cls()
            s.save()
            return s

    def save(self) -> None:
        (app_dir() / "settings.json").write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def setup_logging() -> logging.Logger:
    log = logging.getLogger("miman")
    if log.handlers:
        return log
    log.setLevel(logging.DEBUG)
    fh = logging.handlers.RotatingFileHandler(app_dir() / "logs" / "miman_ai.log", maxBytes=2_000_000,
                                              backupCount=5, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    log.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setLevel(logging.INFO)
    sh.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    log.addHandler(sh)
    return log
