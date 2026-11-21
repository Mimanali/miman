# miman: draw any plan PDF or image in ArchiCAD

**miman** reads a floor plan (CAD-exported PDF, scan, phone photo, hand-annotated print) with Claude and draws it in
ArchiCAD. Each element type goes on its own layer:

| Read from the plan | Created in ArchiCAD | Layer |
|---|---|---|
| Exterior walls / partitions (thickness from the dimensions) | Walls | `MIMAN-MURS-EXTERIEURS`, `MIMAN-CLOISONS` |
| Columns (black squares) | Columns | `MIMAN-POTEAUX` |
| Doors, windows + sill heights (allèges) | Doors and windows in their walls | `MIMAN-PORTES`, `MIMAN-FENETRES` |
| Building outline | Floor slab 20 cm | `MIMAN-DALLE` |
| Rooms | Zones with names and areas | `MIMAN-ZONES` |
| Lighting symbols (spot, spot étanche, projecteur, suspension, applique, panel, spot laser) | Lamps from **your ArchiCAD library** | `MIMAN-ECLAIRAGE` |
| Magnetic / LED rails | Polylines | `MIMAN-RAILS` |

## Install (once)

1. **Tapir add-on for ArchiCAD:** download and run the *Tapir Installer*
   (https://github.com/ENZYME-APD/tapir-archicad-automation), then restart ArchiCAD.
2. **Anthropic API key:** create one at https://console.anthropic.com → *API keys*. miman asks for it the first
   time and keeps it only on your computer (`~/.miman/config.json`).
3. **Add miman to ArchiCAD:** *Tapir › Tapir Palette › Add* → choose `miman.py`. The palette installs what miman needs
   (the `anthropic` package) by itself.
   *Without the palette:* install Python 3.10+ from python.org, run `pip install anthropic`, then run `python miman.py`.

## Use

1. In ArchiCAD, open your project. In the Tapir palette, run **miman**: the miman window opens.
2. **Choose PDF / image…**, add notes if useful (e.g. *"dimensions in cm"*, *"exterior walls 30 cm"*), then press
   **Read plan**. After 1–2 minutes you get a preview and a list of points to check. The result is also saved
   next to your file as `yourplan.miman.json`.
3. Choose the **storey** and the wall height, then press **Draw in ArchiCAD**.
   - The first time a plan has lighting, ArchiCAD's Lamp Settings dialog opens once per symbol type. Pick the lamp
     from your library; miman remembers your choice.
4. Something wrong? Press **Undo last drawing**, fix `yourplan.miman.json` in any text editor, then use
   **Open .miman.json** and draw again. Fixing the JSON doesn't call the AI again, so it costs nothing.

Console mode:
```bash
python miman.py plan.pdf --no-gui                    # read + draw
python miman.py plan.pdf --analyse-only              # read only, saves plan.miman.json
python miman.py --from-json plan.miman.json --story 0
python miman.py --undo
```

## Good to know

- **Check before you draw.** Accuracy depends on the input. Clean PDFs with full dimension chains come out close to
  exact. Photos taken at an angle and sketches without dimensions are approximate. Always look at the preview and
  the warnings.
- **Geometry clean-up:** miman squares walls that are almost horizontal or vertical, joins corners that nearly meet,
  extends partitions to the wall they stop at, and places every door or window on its wall.
- **Cost:** each *Read plan* is one Claude request (model `claude-opus-5-5`), billed to your Anthropic account,
  typically a few tens of cents for one plan. Rebuilding from the `.miman.json` costs nothing.
- **Not drawn:** dimensions, furniture, section marks, stairs. Add them in ArchiCAD.
- **Origin:** (0,0) is the bottom-left corner of the building's outer outline. Move the elements afterwards if your
  project uses another origin.
- `examples/exercice_II.miman.json` is a ready plan you can draw immediately to test the setup, with no API key
  needed (*Open .miman.json*).
