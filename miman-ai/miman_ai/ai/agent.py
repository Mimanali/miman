"""The MIMAN AI agent: turns a chat message (Darija, Arabic, French, English) into tool calls on the local
model, runs the read-only ones, and returns the prepared changes for the user to confirm."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..archicad.operations import Action
from ..docs import reader
from . import commands, tools
from .llm import LLMError, LocalLLM

log = logging.getLogger("miman.agent")

SYSTEM = """You are MIMAN AI, an architectural assistant connected to the user's open GRAPHISOFT Archicad project.
You understand and answer in the user's language: Moroccan Darija (Latin or Arabic script), Arabic, French or English,
including architectural vocabulary (mur/hit/حيط = wall, dalle/بلاطة = slab, poteau/عمود = column, poutre = beam,
porte/bab = door, fenêtre/charjem/شرجم = window, allège = sill height, étage/طابق = storey, cote/منسوب = level).

Rules:
- Use the tools to read the project and to make changes. Never claim a change is done: changes are only PREPARED
  and the user confirms them. After preparing, tell the user in one or two sentences what will happen.
- Units are metres (convert cm: 20 cm = 0.20). Coordinates in metres, X to the right, Y up, project origin.
- Never invent dimensions, library parts or quantities. If a needed value is missing (e.g. a wall length or a
  reference dimension for a drawing without scale), ask for it.
- For questions about uploaded documents, use search_documents and cite the [file p.N] you used.
- For quantities, use get_quantities (they come from the real model) and mention the assumptions.
- Keep answers short and practical.
"""


@dataclass
class Turn:
    text: str = ""
    actions: list[Action] = field(default_factory=list)
    tool_log: list[str] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)


class Agent:
    def __init__(self, settings, client, ops, library: reader.Library | None = None):
        self.settings = settings
        self.llm = LocalLLM(settings.llm_base_url)
        self.library = library or reader.Library()
        self.ctx = tools.ToolContext(client, ops, self.library, self.llm, settings)
        self.history: list[dict] = []

    def _context(self) -> str:
        info = self.ctx.ac.info
        lines = []
        if info:
            lines.append(f"Connected to Archicad {info.archicad_version}, project '{info.project_name or 'untitled'}'"
                         f", Tapir {info.tapir_version or 'not installed'}.")
            try:
                st = self.ctx.ac.stories()
                lines.append("Storeys: " + ", ".join(f"{s['index']}={s.get('name', '')} ({s['level']:+.2f} m)" for s in st["stories"])
                             + f"; current storey {st.get('actStory')}.")
            except Exception:
                pass
        else:
            lines.append("Archicad is NOT connected.")
        if self.library.docs:
            lines.append("Uploaded files:\n" + self.library.describe())
        return "\n".join(lines)

    def add_file(self, path: str | Path) -> str:
        from ..config import app_dir
        d = reader.read(path, app_dir() / "documents")
        self.library.add(d)
        kind = f"{d.kind}, {d.pages} page(s)" + (f", image pages {d.scanned_pages} read by OCR" if d.scanned_pages else "")
        return f"{d.path.name}: {kind}"

    def ask(self, text: str, max_rounds: int = 5) -> Turn:
        turn = Turn()
        # 1) clear measurement commands: understood offline, instantly
        fast = commands.parse(text)
        if fast:
            res, action = tools.run(self.ctx, fast["tool"], fast["args"])
            turn.tool_log.append(f"{fast['tool']}({fast['args']}) → {res[:200]}")
            if action:
                turn.actions.append(action)
                turn.text = "Voici ce que je vais faire, confirme pour l'exécuter :" if _fr(text) else "Here is what I will do: confirm to run it."
            else:
                turn.text = res
            self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": turn.text}]
            return turn
        # 1b) questions on the project's content: answered from the real model, never guessed
        about_file = self.library.docs and re.search(r"\b(plan|pdf|image|photo|document|fichier|file|dessin|drawing)\b|بلان|الصورة|الملف|التصميم", text, re.I)
        q = None if about_file else commands.parse_question(text)
        if q:
            res, _ = tools.run(self.ctx, q["tool"], q["args"])
            turn.tool_log.append(f"{q['tool']}({q['args']}) → {res[:200]}")
            turn.text = _format_result(q["tool"], res, _lang(text))
            self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": turn.text}]
            return turn
        # 2) everything else: local LLM with tools
        msgs = [{"role": "system", "content": SYSTEM + "\n\nProject context:\n" + self._context()}]
        msgs += self.history[-12:]
        doc_ctx = self.library.context_for(text, 3, 4000) if self.library.docs else ""
        user = text + (f"\n\n(Relevant passages from the uploaded files:\n{doc_ctx})" if doc_ctx else "")
        msgs.append({"role": "user", "content": user})
        grounded_retry = False
        try:
            for _ in range(max_rounds):
                reply = self.llm.chat(self.settings.chat_model, msgs, tools=tools.SCHEMAS, temperature=self.settings.temperature)
                if not reply.tool_calls:
                    # grounding guard: a project question answered without reading the project is not trusted
                    if not turn.tool_log and not grounded_retry and re.search(commands.PROJECT_WORDS, text, re.I):
                        grounded_retry = True
                        msgs.append({"role": "system", "content": "You have not read the project. Call the right tool "
                                     "now (or ask the user for the missing value). Do not answer from memory."})
                        continue
                    turn.text = reply.text.strip()
                    break
                msgs.append({"role": "assistant", "content": reply.text or "", "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                    for c in reply.tool_calls]})
                for c in reply.tool_calls:
                    res, action = tools.run(self.ctx, c.name, c.arguments)
                    turn.tool_log.append(f"{c.name}({json.dumps(c.arguments, ensure_ascii=False)[:160]}) → {res[:200]}")
                    if action:
                        turn.actions.append(action)
                    msgs.append({"role": "tool", "tool_call_id": c.id, "name": c.name, "content": res})
                if turn.actions:   # changes prepared: let the user confirm before anything else
                    turn.text = reply.text.strip() or ("Voici ce que je vais faire, confirme pour l'exécuter :"
                                                       if _fr(text) else "Here is what I will do: confirm to run it.")
                    break
            else:
                turn.text = "I could not finish this request in a few steps: please make it more specific."
        except LLMError as e:
            turn.text = (f"{e}\nWithout the local model I can still run direct commands like "
                         "'hauteur des murs 3.20 m' or 'épaisseur dalle 25 cm'.")
        turn.files = list(self.ctx.files_written); self.ctx.files_written.clear()
        self.history += [{"role": "user", "content": text}, {"role": "assistant", "content": turn.text}]
        return turn


NAMES = {"fr": {"Wall": "mur(s)", "Slab": "dalle(s)", "Window": "fenêtre(s)", "Door": "porte(s)", "Column": "poteau(x)",
               "Beam": "poutre(s)", "Roof": "toiture(s)", "Zone": "pièce(s)"},
         "ar": {"Wall": "جدار", "Slab": "بلاطة", "Window": "نافذة", "Door": "باب", "Column": "عمود", "Beam": "جسر",
                "Roof": "سقف", "Zone": "غرفة"}}


def _lang(t: str) -> str:
    if any("\u0600" <= c <= "\u06FF" for c in t):
        return "ar"
    return "fr" if _fr(" " + t + " ") or re.search(r"\b(combien|quelles?|quels?|ch7al|chhal|kayn|dyal)\b", t.lower()) else "en"


def _format_result(tool: str, res: str, lang: str = "en") -> str:
    try:
        o = json.loads(res)
    except (json.JSONDecodeError, TypeError):
        o = None
    if tool == "count_elements" and isinstance(o, dict):
        n, ty, st = o["count"], o["type"], o["storey"]
        if lang == "fr":
            return f"{n} {NAMES['fr'].get(ty, ty)} (niveau : {'tous' if st == 'all' else st}), lu dans le projet Archicad."
        if lang == "ar":
            return f"{n} × {NAMES['ar'].get(ty, ty)} (الطابق: {'الكل' if st == 'all' else st}) - من مشروع Archicad."
        return f"{n} × {ty} (storey: {st}) - read from the Archicad project."
    if tool == "get_quantities" and lang == "fr" and isinstance(res, str):
        rep = [("Quantities (all)", "Quantités (tous niveaux)"), ("Quantities", "Quantités"), ("wall length", "longueur des murs"),
               ("wall area", "surface des murs"), ("wall volume", "volume des murs"), ("slab area", "surface des dalles"),
               ("slab volume", "volume des dalles"), ("column volume", "volume des poteaux"), ("beam volume", "volume des poutres"),
               ("concrete volume", "volume de béton"), ("room area", "surface des pièces"),
               ("Assumptions: gross quantities, openings not deducted (see report).",
                "Hypothèses : quantités brutes, ouvertures non déduites (voir le rapport).")]
        for a, b in rep:
            res = res.replace(a, b)
    return res


def _fr(t: str) -> bool:
    t = t.lower()
    return any(w in t for w in (" le ", " la ", " les ", " des ", "mets", "crée", "dalle", "mur", "hauteur", "épaisseur", "dyal", "lia"))
