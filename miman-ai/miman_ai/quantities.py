"""Quantity takeoff from the actual elements of the open Archicad project (read through GetDetailsOfElements).

Gross quantities: wall area = centre-line length × height, wall volume = area × thickness (openings and
junction overlaps not deducted); slab area from the outline minus holes; room areas from the zone polygons.
The assumptions are written into every report.
"""
from __future__ import annotations

import csv
import math
import time
from collections import defaultdict
from pathlib import Path

from .archicad.client import ArchicadClient

ASSUMPTIONS = [
    "Units: metres (m), square metres (m²), cubic metres (m³).",
    "Wall length = reference line length; wall area = length × height; volume = area × thickness (gross: openings and wall junction overlaps are not deducted).",
    "Slab area = outline polygon area minus holes; volume = area × thickness.",
    "Column volume = width × depth × height (rectangular sections); beam volume = length × width × height.",
    "Room areas = zone polygon areas as stored in Archicad (not Archicad's calculated net area).",
]


def _poly_area(pts):
    if not pts or len(pts) < 3:
        return 0.0
    return abs(sum(pts[i]["x"] * pts[(i + 1) % len(pts)]["y"] - pts[(i + 1) % len(pts)]["x"] * pts[i]["y"]
                   for i in range(len(pts)))) / 2


def takeoff(ac: ArchicadClient, story: int | None = None) -> dict:
    rows, totals = [], defaultdict(float)
    counts = defaultdict(int)
    stories = {s["index"]: s.get("name", str(s["index"])) for s in ac.stories()["stories"]}
    for etype in ("Wall", "Slab", "Column", "Beam", "Door", "Window", "Zone", "Roof"):
        els = ac.elements_of_type(etype)
        for d in ac.details(els):
            if "error" in d or (story is not None and d.get("floorIndex") != story):
                continue
            x = d.get("details", {}) or {}
            st = stories.get(d.get("floorIndex"), d.get("floorIndex"))
            counts[etype] += 1
            r = {"type": etype, "storey": st, "id": d.get("id", ""), "length": "", "width": "", "height": "",
                 "thickness": "", "area": "", "volume": ""}
            if etype == "Wall" and "begCoordinate" in x:
                L = math.dist((x["begCoordinate"]["x"], x["begCoordinate"]["y"]), (x["endCoordinate"]["x"], x["endCoordinate"]["y"]))
                t = x.get("begThickness") or x.get("thickness") or 0
                h = x.get("height", 0)
                r.update(length=L, height=h, thickness=t, area=L * h, volume=L * h * t)
                totals["wall_length"] += L; totals["wall_area"] += L * h; totals["wall_volume"] += L * h * t
            elif etype == "Slab":
                a = _poly_area(x.get("polygonOutline", [])) - sum(_poly_area(hh.get("polygonOutline", hh) if isinstance(hh, dict) else hh)
                                                                  for hh in (x.get("holes") or []))
                t = x.get("thickness", 0)
                r.update(thickness=t, area=a, volume=a * t)
                totals["slab_area"] += a; totals["slab_volume"] += a * t
            elif etype == "Column":
                seg = (x.get("segments") or [{}])[0]
                w, dd, h = seg.get("width", 0), seg.get("depth", 0), x.get("height", 0)
                r.update(width=w, thickness=dd, height=h, volume=w * dd * h)
                totals["column_volume"] += w * dd * h
            elif etype == "Beam" and "begCoordinate" in x:
                L = math.dist((x["begCoordinate"]["x"], x["begCoordinate"]["y"]), (x["endCoordinate"]["x"], x["endCoordinate"]["y"]))
                w, h = x.get("width", 0), x.get("height", 0)
                r.update(length=L, width=w, height=h, volume=L * w * h)
                totals["beam_length"] += L; totals["beam_volume"] += L * w * h
            elif etype in ("Door", "Window"):
                r.update(width=x.get("width", ""), height=x.get("height", ""))
                if etype == "Window":
                    r["thickness"] = x.get("sillHeight", "")
            elif etype == "Zone":
                a = _poly_area(x.get("polygonOutline", []))
                r.update(id=x.get("name", ""), area=a)
                totals["room_area"] += a
            rows.append(r)
    totals["concrete_volume"] = totals["slab_volume"] + totals["column_volume"] + totals["beam_volume"]
    return {"rows": rows, "counts": dict(counts), "totals": dict(totals), "assumptions": ASSUMPTIONS,
            "storey": "all" if story is None else stories.get(story, story), "date": time.strftime("%Y-%m-%d %H:%M")}


def summary_text(q: dict) -> str:
    t, c = q["totals"], q["counts"]
    lines = [f"Quantities ({q['storey']}):"]
    for k, v in c.items():
        lines.append(f"- {k}: {v}")
    for k, unit in (("wall_length", "m"), ("wall_area", "m²"), ("wall_volume", "m³"), ("slab_area", "m²"),
                    ("slab_volume", "m³"), ("column_volume", "m³"), ("beam_volume", "m³"), ("concrete_volume", "m³"),
                    ("room_area", "m²")):
        if t.get(k):
            lines.append(f"- {k.replace('_', ' ')}: {t[k]:.2f} {unit}")
    lines.append("Assumptions: gross quantities, openings not deducted (see report).")
    return "\n".join(lines)


def export(q: dict, path: Path) -> Path:
    path = Path(path)
    fields = ["type", "storey", "id", "length", "width", "height", "thickness", "area", "volume"]
    fmt = lambda v: round(v, 3) if isinstance(v, float) else v
    if path.suffix.lower() == ".csv":
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(fields)
            for r in q["rows"]:
                w.writerow([fmt(r[k]) for k in fields])
            w.writerow([]); [w.writerow([k, fmt(v)]) for k, v in q["totals"].items()]
            [w.writerow([a]) for a in q["assumptions"]]
    elif path.suffix.lower() == ".xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook(); ws = wb.active; ws.title = "Elements"
        ws.append(fields)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0B1629")
        for r in q["rows"]:
            ws.append([fmt(r[k]) for k in fields])
        s = wb.create_sheet("Totals")
        s.append(["Quantity", "Value"])
        for k, v in q["totals"].items():
            s.append([k, fmt(v)])
        s.append([]); [s.append([k, v]) for k, v in q["counts"].items()]
        a = wb.create_sheet("Assumptions"); [a.append([x]) for x in q["assumptions"]]
        wb.save(path)
    elif path.suffix.lower() == ".pdf":
        from fpdf import FPDF
        pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, "MIMAN AI - Quantity takeoff", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9); pdf.cell(0, 6, f"Storey: {q['storey']}   Date: {q['date']}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2); pdf.set_font("Helvetica", "B", 11); pdf.cell(0, 7, "Totals", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9)
        for k, v in q["counts"].items():
            pdf.cell(0, 5, f"{k}: {v}", new_x="LMARGIN", new_y="NEXT")
        for k, v in q["totals"].items():
            pdf.cell(0, 5, f"{k.replace('_', ' ')}: {v:.2f}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2); pdf.set_font("Helvetica", "B", 11); pdf.cell(0, 7, "Elements", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=7)
        widths = [18, 22, 30, 18, 18, 18, 18, 22, 22]
        for k, wdt in zip(fields, widths):
            pdf.cell(wdt, 5, k, border=1)
        pdf.ln()
        for r in q["rows"]:
            for k, wdt in zip(fields, widths):
                v = fmt(r[k]); pdf.cell(wdt, 5, str(v)[:18].encode("latin-1", "replace").decode("latin-1"), border=1)
            pdf.ln()
        pdf.ln(2); pdf.set_font("Helvetica", "I", 7)
        for a in q["assumptions"]:
            pdf.multi_cell(0, 4, a.replace("²", "2").replace("³", "3").replace("×", "x"), new_x="LMARGIN", new_y="NEXT")
        pdf.output(str(path))
    else:
        raise ValueError("Export as .csv, .xlsx or .pdf")
    return path
