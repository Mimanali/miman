# Repérage électrique → ArchiCAD

Lighting layout (repérage électrique) digitised from the three hand-annotated plans,
ready to merge into ArchiCAD, one DXF per storey.

| File | Storey | Content |
|---|---|---|
| `dxf/reperage_electrique_SOUS-SOL.dxf` | Sous-sol (−2,80) | 34 spots, 9 spots étanches, 7 panels, 6 appliques, 9 rails, 1 spot laser, 1 suspension |
| `dxf/reperage_electrique_RDC.dxf` | Rez-de-chaussée | 44 spots, 6 projecteurs, 5 suspensions, 4 appliques, 2 rails, 2 spots laser, 2 panels |
| `dxf/reperage_electrique_ETAGE.dxf` | Étage (+4,70) | 48 spots, 14 spots étanches, 7 appliques, 4 rails, 3 suspensions, 2 projecteurs |

Units: **centimetres**. Each DXF also contains the legend (with counts) drawn to the right of the plan.

## Layers

| Layer | Symbol (as on the hand legend) |
|---|---|
| `E-PROJECTEUR` | ⊠ Projecteur |
| `E-SPOT` | ○ Spot |
| `E-SPOT-ETANCHE` | ▣ Spot étanche |
| `E-SPOT-LASER` | ▭ with spots: Spot laser |
| `E-RAIL-MAGNETIQUE` | ── Rail magnétique encastré (thick polyline) |
| `E-SUSPENSION` | ⊗ Suspension |
| `E-PANEL` | □ Panel |
| `E-APPLIQUE` | ⊗ on a wall line: Applique |
| `E-ANNOTATION` | "2m" notes and the void lines (vide double hauteur) |
| `E-LEGENDE` | Legend |
| `REF-CALAGE` | Alignment references (elevator shaft, building or lot outline) |

## Import into ArchiCAD (each storey)

1. Open the floor plan of the storey (e.g. RDC).
2. **File › Interoperability › Merge…** (older versions: *File › Merge…*) and choose the matching DXF.
3. In the DWG/DXF translator, set **Model units = centimetres** and **Layers → keep DXF layers**.
   Blocks can stay as drawings, or be converted to library objects if you prefer.
4. The merged elements arrive selected. Use **Move** (Ctrl+D), with the corner of the
   **ASCENSEUR – repère de calage** rectangle as the start point, and click the same corner of the elevator
   shaft in your model. If your model is rotated, use **Rotate** around that point and line it up with the
   shaft's other edge.
5. Hide or delete the `REF-CALAGE` layer once everything is aligned.
6. Repeat for the other two storeys.

> Positions come from perspective-corrected photos (see `preview/apercu_*.png`, where the coloured symbols
> are overlaid on the straightened plan). Expect about ±10–15 cm accuracy. Snap a fixture to its exact spot if
> one needs to sit on an axis.

## Regenerating

All positions are listed (by room) in `tools/generate_reperage.py`. To add or move a fixture, edit that list
and run:

```bash
pip install ezdxf numpy opencv-python-headless
python3 tools/generate_reperage.py
```

## Automatic placement with ArchiCAD library lamps (recommended)

`archicad/place_in_archicad.py` places **real ArchiCAD library lamps** on their own layers, directly in your project.

1. Install the free **Tapir** add-on: download and run the *Tapir Installer* from
   https://github.com/ENZYME-APD/tapir-archicad-automation, then restart ArchiCAD.
2. Open your project in ArchiCAD.
3. Copy the `archicad` folder to your laptop, open a terminal in it and run:
   `python place_in_archicad.py`
   (or in ArchiCAD: **Tapir › Tapir Palette › Add**, choose `place_in_archicad.py`, then run it).
4. For each level the script:
   - creates the layers `E-PROJECTEUR`, `E-SPOT`, `E-SPOT-ETANCHE`, `E-SPOT-LASER`, `E-SUSPENSION`,
     `E-PANEL`, `E-APPLIQUE`, `E-RAIL-MAGNETIQUE`, `E-ANNOTATION`
   - asks which library lamp to use for each symbol (a list from your loaded library, or ArchiCAD's own
     Lamp Settings dialog). Your choices are remembered in `library_choices.json`.
   - asks you to click the **bottom-left** and then the **bottom-right** corner of the elevator shaft in that floor plan
   - places every lamp on the right storey and layer, and draws the magnetic rails as polylines.
5. `python place_in_archicad.py --level RDC --undo` deletes everything the script placed on that level.
   `--dry-run` shows what would be placed. `--fit-scale` also scales the layout to your elevator's width.
