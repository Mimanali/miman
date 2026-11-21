# miman: draw any plan PDF or image in ArchiCAD

**miman** draws any floor plan (CAD-exported PDF, scan, phone photo, hand-annotated print) in ArchiCAD.
**It's free:** the plan is read by Claude in your own **claude.ai** account (the free plan works). No API key, no
extra cost. miman only does the drawing. Each element type goes on its own layer:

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
2. **Add miman:** *Tapir › Tapir Palette › Add* → choose `miman.py`. Nothing else to install.

## Use (free)

1. In ArchiCAD, open your project and run **miman** from the Tapir palette.
2. Click **1. Copy prompt for Claude.ai**. Add notes first if useful (e.g. *"dimensions in cm"*).
3. On **claude.ai**, start a new chat, paste (Ctrl+V), attach your plan (PDF or image) and send.
4. When Claude has answered, copy its whole answer (or click the copy button on its JSON block).
5. In miman, click **2. Paste plan from Claude**. You get a preview and the points to check.
6. Choose the **storey** and the wall height, then click **Draw in ArchiCAD**.
   - The first time a plan has lighting, ArchiCAD's Lamp Settings dialog opens once per symbol type. Pick the lamp
     from your library; miman remembers your choice.
7. Something wrong? Click **Undo last drawing**, then either ask Claude in the same chat to correct it
   (*"the kitchen wall is 20 cm, move the door to 1.20 m"*) and paste again, or edit the saved file
   (`~/.miman/plans/…miman.json`) and use **Open saved plan**.

If Claude's answer is cut off (very big plans), reply *"continue the JSON"* and copy the complete answer. For a
very large building, send one level per chat.

*Optional:* with a paid Anthropic API key and `pip install anthropic`, **Choose file… → Read with API** does
the reading automatically. You don't need it.

Console mode:
```bash
python miman.py --prompt                             # writes miman_prompt.txt to paste in claude.ai
python miman.py --from-json answer.txt --story 0     # draws Claude's answer (saved in a text file)
python miman.py --undo
```

## Good to know

- **Check before you draw.** Accuracy depends on the input. Clean PDFs with full dimension chains come out close to
  exact. Photos taken at an angle and sketches without dimensions are approximate. Always look at the preview and
  the warnings.
- **Geometry clean-up:** miman squares walls that are almost horizontal or vertical, joins corners that nearly meet,
  extends partitions to the wall they stop at, and places every door or window on its wall.
- **Cost:** none with the Claude.ai buttons. Only the optional *Read with API* mode is billed per use.
- **Not drawn:** dimensions, furniture, section marks, stairs. Add them in ArchiCAD.
- **Origin:** (0,0) is the bottom-left corner of the building's outer outline. Move the elements afterwards if your
  project uses another origin.
- `examples/exercice_II.miman.json` is a ready plan you can draw immediately to test the setup (*Open saved plan*).
