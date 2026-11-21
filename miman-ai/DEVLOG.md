# MIMAN AI: development log

## v0.1 (2026-11-21)

### Environment
- Built in a Linux cloud container. The target laptop (Windows 11, RTX 4060 8 GB, Archicad 27) was **not
  reachable** from this session. `doctor.py` performs the Phase 1 inspection on the laptop itself.
- Real local AI for tests: Qwen2.5-1.5B-Instruct Q4_K_M (GGUF from Hugging Face) served by llama.cpp
  (llama-cpp-python) through the same OpenAI-compatible API that Ollama exposes. CPU only, about 6 s per request.
- Archicad: a simulator (`tests/archicad_sim.py`) answering like the JSON API and Tapir. **Every request is validated
  against the official Tapir JSON schemas** (36 commands, 234 type definitions, MIT licence).

### Checked against the official Tapir command reference before use
GetAddOnVersion, GetCommands, GetProjectInfo, GetStories, SetStories, GetSelectedElements, GetElementsByType,
GetDetailsOfElements, GetAttributesByType, CreateLayers, GetAvailableLibraryParts, FindLibraryParts, CreateWalls,
CreateSlabs, CreateColumns, CreateBeams, CreateDoors, CreateWindows, CreateRoofs (roof `angle` is only valid with
`pivotLine`; multi-plane roofs use `levels`, which was corrected after the schema check), CreateZones,
ModifyWalls/Slabs/Columns/Windows/Doors/Roofs, DeleteElements, SaveProject, SaveCurrentWindowAsImage.
Official API: API.IsAlive, API.GetProductInfo, API.ExecuteAddOnCommand.

### Bugs found by testing and fixed
1. The offline command reader read "Crée **4** murs … hauteur 3 m" as height = 4 m. Creation sentences now go to the
   LLM, and the value with a unit wins.
2. The small model sometimes wrote tool calls as text (`<tool_call>…`, `functions.x:`) or with arithmetic
   (`25 / 100`). Both are now parsed.
3. **The model answered "There are 10 walls" without reading the project.** Count and quantity questions are now
   routed to the real tools in all four languages, and a grounding guard makes the model call a tool before it can
   answer a project question.
4. Reference-dimension scaling used the wrong formula (it included the wall thickness in the scale).
5. Layers of deferred build steps (doors and windows that wait for wall ids) were not created.
6. UI: finished background jobs were deleted before their result reached the window (PySide6 auto-delete), so
   answers never appeared. Jobs are now kept until delivered.

### Test status
- `pytest tests`: 21 passed. Covers the connection; walls, rectangles, slabs, columns, beams, doors, windows, hip and
  single-plane roofs; height, thickness, opening, storey changes, each verified and undone; selection targeting;
  destructive flag; 8 multilingual commands; tool calls written as text; no-LLM behaviour; quantities (35 m walls,
  105 m², 80 m² slab, 16 m³ concrete) and CSV/XLSX/PDF export; document search with citations; image→BIM build of a
  full plan (15 walls, 5 doors, 6 windows, 9 columns, slab, 6 rooms); reference scaling.
- End to end with the **real local model** and the real window (offscreen): French creation request → preview →
  execute → verified; Darija height change → verified; counts and quantities from the model.
- OCR on the Exercice II PDF (image-based): all dimensions and "ALLEGE = …" labels read offline in about 3 s.

### Not tested yet (needs the laptop)
- Real Archicad 27 + the Tapir version installed there (older Tapir releases may lack some commands: MIMAN then says
  the command is unsupported instead of guessing).
- Ollama on Windows with the 7B models; the vision model on real plans (the vision step was tested with a stand-in
  model returning a known plan).
- `install.bat`, `build_exe.bat` (PyInstaller must run on Windows; it cannot build a Windows .exe from Linux).

### Not built yet (planned)
Voice (faster-whisper + Windows speech), web research module, stairs, IFC/DXF/PDF export through Archicad publisher
sets, comparing two drawings, native Archicad schedules.
