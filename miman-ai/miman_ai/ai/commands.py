"""Fast, offline understanding of the most common measurement commands in Darija, Arabic, French and English.

Used before the LLM: when a sentence is clearly one of these commands, it becomes a tool call directly (instant
and reliable even with a small model). Anything else goes to the LLM.
"""
from __future__ import annotations

import re

# Arabic-Indic digits -> ASCII
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

WORDS = {
    "wall": r"\b(murs?|walls?|cloisons?|l?hyout|lhit|hit|hyoud)\b|جدار|جدران|حيط|حيوط|الحيوط|الحيط|الجدران",
    "slab": r"\b(dalles?|slabs?|plancher|planchers|dala)\b|بلاطة|البلاطة|الدالة|دالة|سقف",
    "window": r"\b(fen[eê]tres?|windows?|chbabek|chbak|charjem)\b|نافذة|نوافذ|شرجم|شبابيك|شباك",
    "door": r"\b(portes?|doors?|bab|biban)\b|باب|ابواب|أبواب|البيبان|بيبان",
    "column": r"\b(poteaux?|columns?|colonnes?|piliers?|poto)\b|عمود|أعمدة|اعمدة|بوطو",
    "story": r"\b(niveau|[ée]tage|rdc|rez[- ]de[- ]chauss[ée]e|story|storey|floor|level|tabaq|tabe9)\b|طابق|الطابق|الطبقة|مستوى",
    "height": r"\b(hauteurs?|height|haut|3lou|l3lou|tol)\b|ارتفاع|علو|طول",
    "thick": r"\b([ée]paisseurs?|thickness|thick|ghlad|ghlada)\b|سمك|غلاظ|غلظ",
    "sill": r"\b(all[èe]ges?|sill)\b|العتبة",
    "slope": r"\b(pente|slope|inclinaison|angle)\b|ميل|انحدار",
}


def _has(key, t):
    return re.search(WORDS[key], t, re.I) is not None


def parse_length(t: str) -> float | None:
    """'3.20 m', '3,20m', '320 cm', '20 cm', '3m20', '0.15' -> metres."""
    t = t.translate(_DIGITS).replace("٫", ".")
    m = re.search(r"(\d+)\s*m\s*(\d{1,2})\b", t)                      # 3m20
    if m:
        return int(m.group(1)) + int(m.group(2)) / (10 if len(m.group(2)) == 1 else 100)
    m = re.search(r"([+-]?\d+(?:[.,]\d+)?)\s*(mm|cm|m|mètres?|metres?|meters?|متر|سم|سنتيم)?", t, re.I)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    unit = (m.group(2) or "").lower()
    if unit in ("cm", "سم", "سنتيم"):
        return v / 100
    if unit == "mm":
        return v / 1000
    if not unit and v >= 10:       # "épaisseur 20" -> centimetres
        return v / 100
    return v


CREATE = (r"\b(cr[ée]e[rz]?|create|add|ajoute[rz]?|dessine[rz]?|draw|construi[st]|build|place[rz]?|new|nouveaux?|"
          r"nouvelles?|insert|ins[èe]re[rz]?|rectangle|carr[ée])\b|ارسم|أنشئ|انشئ|ابني|بني|زيد\s+\S*\s*(حيط|جدار)")


def _measure(t: str) -> float | None:
    """The value of the measurement: a number written with a unit wins; otherwise the last number."""
    t = t.translate(_DIGITS).replace("٫", ".")
    with_unit = re.findall(r"\d+\s*m\s*\d{1,2}\b|[+-]?\d+(?:[.,]\d+)?\s*(?:mm|cm|m\b|mètres?|metres?|meters?|متر|سم|سنتيم)", t, re.I)
    if with_unit:
        return parse_length(with_unit[-1])
    nums = re.findall(r"[+-]?\d+(?:[.,]\d+)?", t)
    return parse_length(nums[-1]) if nums else None


def parse(text: str) -> dict | None:
    """Returns {"tool": name, "args": {...}} for a clear measurement command, else None."""
    t = text.lower().translate(_DIGITS)
    if re.search(CREATE, t, re.I):
        return None   # creating something needs geometry: that is the LLM's job
    num = _measure(t)
    if num is None:
        return None
    story = None
    m = re.search(r"(?:niveau|[ée]tage|story|storey|floor|level|طابق)\s*(-?\d+)", t)
    if m:
        story = int(m.group(1))
    elif re.search(r"\brdc\b|rez|ground|الطابق الأرضي|السفلي", t):
        story = 0
    elif re.search(r"first[- ]floor|premier [ée]tage|1er [ée]tage|\b1er\b|الطابق الأول|الطابق الاول|tabaq lawl", t):
        story = 1
    elif re.search(r"second[- ]floor|deuxi[èe]me [ée]tage|2[èe]me [ée]tage|الطابق الثاني", t):
        story = 2
    if _has("slope", t) and re.search(r"toit|roof|سطح|سقف", t):
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:°|deg|degr)", t)
        return {"tool": "set_roof_slope", "args": {"angle_deg": float((m or re.search(r"(\d+)", t)).group(1).replace(",", "."))}}
    if _has("wall", t) and _has("height", t):
        return {"tool": "set_wall_height", "args": {"height": num, **({"story": story} if story is not None else {})}}
    if _has("slab", t) and _has("thick", t):
        return {"tool": "set_slab_thickness", "args": {"thickness": num, **({"story": story} if story is not None else {})}}
    if (_has("window", t) or _has("door", t)) and (_has("height", t) or _has("sill", t)):
        kind = "window" if _has("window", t) else "door"
        key = "sill" if _has("sill", t) else "height"
        return {"tool": "set_opening_size", "args": {"kind": kind, key: num}}
    if _has("story", t) and re.search(r"[ée]l[ée]vation|cote|niveau|level|elevation|منسوب|مستوى", t) and story is not None \
            and re.search(r"[+-]?\d+[.,]\d+", t):
        lv = re.findall(r"([+-]?\d+[.,]\d+)", t)[-1]
        return {"tool": "set_story_level", "args": {"index": story, "level": float(lv.replace(",", "."))}}
    return None


# ---------------------------------------------------------------------------------------------- questions
COUNT_Q = r"\b(combien|how many|count|nombre|ch7al|chhal|chal|ch7al men)\b|كم|شحال|عدد"
QTY_Q = r"\b(quantit[ée]s?|quantities|m[ée]tr[ée]|surface|surfaces|area|areas|volume|volumes|takeoff|b[ée]ton|concrete|superficie|lmisa7a|msa7a)\b|مساحة|المساحات|المساحة|كمية|الكميات|حجم|خرج ليا المساحات"
ETYPE = [("Wall", "wall"), ("Slab", "slab"), ("Window", "window"), ("Door", "door"), ("Column", "column"),
         ("Beam", r"\b(poutres?|beams?)\b|جسر|كمرة"), ("Roof", r"\b(toits?|toitures?|roofs?)\b|سطح"),
         ("Zone", r"\b(pi[èe]ces?|rooms?|zones?|chambres?|bit|byout)\b|غرف|بيت")]


def parse_question(text: str) -> dict | None:
    """Questions about the project that must be answered from the model, never guessed."""
    t = text.lower()
    story = None
    m = re.search(r"(?:niveau|[ée]tage|story|storey|floor|level|طابق)\s*(-?\d+)", t)
    if m:
        story = int(m.group(1))
    elif re.search(r"\brdc\b|ground floor|rez", t):
        story = 0
    elif re.search(r"first floor|premier [ée]tage|1er [ée]tage|الطابق الأول", t):
        story = 1
    extra = {"story": story} if story is not None else {}
    if re.search(QTY_Q, t, re.I):
        return {"tool": "get_quantities", "args": extra}
    if re.search(COUNT_Q, t, re.I):
        for etype, pat in ETYPE:
            if re.search(WORDS.get(pat, pat), t, re.I):
                return {"tool": "count_elements", "args": {"element_type": etype, **extra}}
    return None


PROJECT_WORDS = r"\b(murs?|walls?|dalles?|slabs?|poteaux?|columns?|poutres?|beams?|portes?|doors?|fen[eê]tres?|windows?|toits?|roofs?|[ée]tages?|stor(?:e)?ys?|projet|project|pi[èe]ces?|rooms?)\b|حيط|جدار|بلاطة|باب|شرجم|طابق|مشروع"
