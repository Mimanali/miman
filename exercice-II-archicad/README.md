# Exercice II: floor plan in ArchiCAD

The floor plan from the PDF (EFM Local – DR Casablanca-Settat), built automatically in ArchiCAD.

| File | Use |
|---|---|
| `draw_exercice_II.py` | Builds the plan in ArchiCAD: walls, columns, doors, windows, slab and zones, each on its own layer |
| `exercice_II_plan.dxf` | 2D fallback in metres (*File › Interoperability › Merge*) if you can't install Tapir |
| `apercu_exercice_II.png` | Preview of the geometry, for checking against the PDF |

## Run it
1. Install the free **Tapir** add-on (Tapir Installer from https://github.com/ENZYME-APD/tapir-archicad-automation), then restart ArchiCAD.
2. Open a project, or start a new one.
3. In ArchiCAD go to **Tapir › Tapir Palette › Add**, choose `draw_exercice_II.py`, then run it.
   Or open a terminal in this folder and run `python draw_exercice_II.py`.
4. Type the storey number (Enter = the current storey).
5. `python draw_exercice_II.py --undo` deletes everything the script created.

## What gets drawn (from the dimensions on the PDF)
- Exterior walls 25 cm, partitions 10 cm (20 cm between the bathroom/kitchen and the living room), height 3.00 m
- 9 columns 25×25 (the black squares on the plan)
- Doors: 3 bedroom/kitchen doors and the bathroom door at 0.90, front door at 1.05, height 2.10
- Windows: bedrooms 1.00 (sill 1.10), living room 1.20 (sill 1.10), kitchen 0.90 (sill 1.10), bathroom 0.90 (sill 1.60)
- Zones: Chambre 2 11.99 m², Chambre 1 9.30 m², Cuisine 5.58 m², SDB 3.96 m², Dégagement 3.10 m², Séjour 24.30 m²

After it runs: if a door opens to the wrong side, select it and use **Mirror** or change its opening side in *Door Settings*.
Dimensions, furniture and section lines (1)–(5) are not drawn. Add them with the Dimension tool and the library.
