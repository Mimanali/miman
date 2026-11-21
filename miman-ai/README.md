# MIMAN AI: Your Intelligent Architectural Design Assistant

MIMAN AI is a free desktop assistant that runs on your own computer and works with the project open in
**GRAPHISOFT Archicad**. You talk to it in **Darija, Arabic, French or English**. It reads your drawings, PDFs and
photos, answers questions, and creates or modifies elements in Archicad. Every change is shown as a preview first,
runs only after you confirm, and is checked in Archicad afterwards.

**Cost: 0.** No API key, no subscription and no cloud AI. The AI models run locally in Ollama on your GPU, and the
app works offline once installed.

## What it does (v0.1)

| Area | Features |
|---|---|
| Archicad connection | Detects Archicad (JSON API, ports 19723+), its version, the project, Tapir; reads storeys, the selection, element details, layers, library parts; reconnects automatically |
| Create (preview → confirm → verify) | Walls (segments or rectangles), slabs, columns, beams, doors and windows in a selected wall, roofs (single-plane or hip), storeys |
| Modify | Wall height, slab thickness, door/window width/height/sill, column section, roof slope, storey levels and names; delete the selection (with an extra confirmation) |
| Safety | Preview before any change, project saved before modifications, check after execution, **Undo** per action (deletes what was created or restores the previous values), action log |
| Image / PDF → BIM | OCR of the drawing (offline) + local vision model → walls, doors, windows, columns, slab, rooms → preview image → build after confirmation. Scaling to a reference dimension when the drawing has no readable scale |
| Documents | PDF (text and scanned, page by page), JPG/PNG/TIFF (OCR), DOCX, TXT, DXF, IFC (with `ifcopenshell`); search with citations `[file p.N]` |
| Quantities | Wall length/area/volume, slabs, concrete, columns, beams, doors, windows, room areas, all from the real project, with stated assumptions; export **Excel, CSV, PDF** |
| Chat | 4 languages; common measurement commands understood instantly even without the AI model ("Zid lia hauteur dyal les murs l 3.20 m", "دير ليا علو الحيوط 3.20 متر", "épaisseur dalle 25 cm"); questions on the project are always answered from the model, never guessed |
| Models | List / download / load / unload / delete Ollama models, VRAM and RAM display, recommended profile for your GPU |
| Window | Navy and gold, three panels, compact mode, always on top, drag-and-drop of files, saved conversations |

## Install (Windows 11)

1. **Archicad 27 + Tapir:** run the free *Tapir Installer* (https://github.com/ENZYME-APD/tapir-archicad-automation),
   then restart Archicad. Tapir is required to create and modify elements.
2. **Python 3.12:** https://www.python.org/downloads/windows/ (tick *Add python.exe to PATH*).
3. **Ollama (local AI):** https://ollama.com/download/windows
4. Double-click **`install.bat`**. It installs the packages, downloads the two recommended models (about 10 GB,
   once) and checks your PC.
5. Start **`run_miman.bat`**, with Archicad open on a project.

Check your setup at any time with `python run_miman.py doctor`. The report is saved in `%APPDATA%\MimanAI\doctor_report.json`.

### Models for an RTX 4060 Laptop (8 GB VRAM)
- Chat and commands: `qwen2.5:7b-instruct-q4_K_M` (≈4.7 GB VRAM, Apache 2.0)
- Plans and photos: `qwen2.5vl:7b` (≈6 GB VRAM, Apache 2.0)

Ollama keeps only one of them in VRAM at a time. The **Modèles** tab shows usage and can unload a model.
For a smaller GPU or CPU only: `qwen2.5:3b-instruct-q4_K_M` + `gemma3:4b`.

### Windows executable
`build_exe.bat` builds `dist\MIMAN_AI\MIMAN_AI.exe`, a portable folder you can copy to another PC. Model weights are
not bundled; Ollama downloads them on each PC. Ollama must be installed on the target PC.

## Examples
- *Crée 4 murs en rectangle de 10 m par 8 m, épaisseur 25 cm, hauteur 3 m*
- *Zid lia hauteur dyal les murs l 3.20 mètres*
- *Set the first-floor level to +3.20 m*
- *Change window height to 1.40 m*
- *Combien de fenêtres au 1er étage ?* / *ch7al men bab kayn?*
- *Quelles sont les quantités ?* → then *exporte les quantités en Excel*
- Upload a plan, then: *Dessine ce plan dans Archicad, murs extérieurs 25 cm, intérieurs 15 cm, hauteur 3.00 m, dalle 20 cm*
- Upload a PDF: *Trouve toutes les cotes de l'escalier* (answers cite the page)

## Architecture
```
miman_ai/
  archicad/client.py      JSON API + Tapir, discovery, reconnection, capability check
  archicad/operations.py  Actions: preview → execute → verify → undo
  ai/llm.py               local OpenAI-compatible client (Ollama / LM Studio / llama.cpp) + Ollama model manager
  ai/commands.py          offline multilingual measurement commands and project questions
  ai/tools.py, agent.py   tools for the model, grounding guard, 4 languages
  docs/reader.py          PDF/OCR/DOCX/TXT/DXF/IFC + BM25 search with page citations
  vision/plan_reader.py   image/PDF plan → geometry → one confirmable build action
  quantities.py           takeoff + CSV/XLSX/PDF
  ui/                     PySide6 window
  doctor.py               environment report
tests/                    Archicad simulator validating every request against the official Tapir schemas
```

## Limits (honest)
- **Plan reading accuracy** depends on the drawing and on the local vision model. A 7B model on 8 GB VRAM is weaker
  than large cloud models: clean drawings with readable dimensions work best. Check the preview image before you
  build. With no readable dimension, MIMAN asks for a reference dimension instead of guessing.
- **Archicad saving:** the project is saved through Archicad itself (Tapir `SaveProject`). MIMAN never writes `.pln`
  files. IFC, DXF and PDF exports are not wired in v0.1; use Archicad's own export.
- **Not in v0.1:** voice input/output, web research, stairs, comparing two drawings, native Archicad schedules (the
  quantities are exported as Excel/CSV/PDF instead).
