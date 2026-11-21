"""Document intelligence: reads PDF (text and scanned), images, DOCX, TXT, DXF and IFC into page-tagged
chunks, then answers searches with citations "[file p.N]". Everything runs locally (PyMuPDF, RapidOCR, ezdxf,
ifcopenshell when installed).
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("miman.docs")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}


@dataclass
class Chunk:
    doc: str
    page: int            # 1-based page (or 1 for single-page files)
    text: str
    source: str = "text"  # text | ocr | dxf | ifc


@dataclass
class Document:
    path: Path
    kind: str
    pages: int
    chunks: list[Chunk] = field(default_factory=list)
    scanned_pages: list[int] = field(default_factory=list)
    page_images: dict[int, Path] = field(default_factory=dict)   # rendered pages for the vision model
    summary: dict = field(default_factory=dict)


_ocr = None


def ocr_image(path_or_array) -> str:
    """Offline OCR (RapidOCR, Apache-2.0). Returns lines top-to-bottom."""
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    res, _ = _ocr(str(path_or_array) if isinstance(path_or_array, Path) else path_or_array)
    if not res:
        return ""
    res.sort(key=lambda r: (round(r[0][0][1] / 12), r[0][0][0]))
    return "\n".join(r[1] for r in res)


def read(path: str | Path, cache_dir: Path | None = None) -> Document:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        return _pdf(p, cache_dir)
    if ext in IMAGE_EXT:
        d = Document(p, "image", 1, page_images={1: p})
        txt = ocr_image(p)
        d.chunks = [Chunk(p.name, 1, txt, "ocr")] if txt else []
        d.scanned_pages = [1]
        return d
    if ext == ".docx":
        import docx
        dd = docx.Document(str(p))
        paras = [x.text for x in dd.paragraphs if x.text.strip()]
        for t in dd.tables:
            for row in t.rows:
                paras.append(" | ".join(c.text.strip() for c in row.cells))
        return Document(p, "docx", 1, [Chunk(p.name, 1 + i // 40, "\n".join(paras[i:i + 40])) for i in range(0, len(paras), 40)])
    if ext in (".txt", ".md", ".csv"):
        t = p.read_text(encoding="utf-8", errors="ignore")
        parts = [t[i:i + 3000] for i in range(0, len(t), 3000)] or [""]
        return Document(p, "text", len(parts), [Chunk(p.name, i + 1, s) for i, s in enumerate(parts)])
    if ext == ".dxf":
        return _dxf(p)
    if ext == ".ifc":
        return _ifc(p)
    raise ValueError(f"Unsupported file type: {p.suffix}")


def _pdf(p: Path, cache_dir: Path | None) -> Document:
    import pymupdf
    doc = pymupdf.open(str(p))
    d = Document(p, "pdf", doc.page_count)
    out = cache_dir or p.parent
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        has_vector = len(page.get_drawings()) > 20
        img_path = Path(out) / f"{p.stem}_p{i}.png"
        if not img_path.exists():
            page.get_pixmap(dpi=150).save(str(img_path))
        d.page_images[i] = img_path
        page_area = abs(page.rect.width * page.rect.height) or 1
        img_cover = 0.0
        for info in page.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            img_cover += abs((x1 - x0) * (y1 - y0)) / page_area
        if len(text) < 40 or img_cover > 0.3:   # scanned or picture page: OCR it, and say so
            if text:
                d.chunks.append(Chunk(p.name, i, text, "text"))
            d.scanned_pages.append(i)
            pix = page.get_pixmap(dpi=250)
            tmp = Path(out) / f"{p.stem}_p{i}_ocr.png"
            pix.save(str(tmp))
            text = ocr_image(tmp)
            d.chunks.append(Chunk(p.name, i, text, "ocr"))
        else:
            d.chunks.append(Chunk(p.name, i, text, "text"))
        d.summary.setdefault("vector_pages", []).append(i) if has_vector else None
    return d


def _dxf(p: Path) -> Document:
    import ezdxf
    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()
    counts = Counter(e.dxftype() for e in msp)
    layers = Counter(e.dxf.layer for e in msp)
    texts = [e.dxf.text for e in msp.query("TEXT")] + [e.plain_text() for e in msp.query("MTEXT")]
    dims = []
    for e in msp.query("DIMENSION"):
        try:
            dims.append(f"{e.get_measurement():.3f}")
        except Exception:
            pass
    txt = (f"Entities: {dict(counts)}\nLayers: {dict(layers.most_common(40))}\nTexts: " + " | ".join(texts[:400])
           + ("\nDimensions: " + ", ".join(dims[:400]) if dims else ""))
    d = Document(p, "dxf", 1, [Chunk(p.name, 1, txt, "dxf")])
    d.summary = {"entities": dict(counts), "layers": dict(layers), "units": doc.header.get("$INSUNITS")}
    return d


def _ifc(p: Path) -> Document:
    try:
        import ifcopenshell
    except ImportError:
        raise ValueError("Reading IFC needs the free ifcopenshell package: pip install ifcopenshell")
    f = ifcopenshell.open(str(p))
    types = ["IfcWall", "IfcWallStandardCase", "IfcSlab", "IfcColumn", "IfcBeam", "IfcDoor", "IfcWindow",
             "IfcStair", "IfcRoof", "IfcSpace", "IfcBuildingStorey"]
    counts = {t: len(f.by_type(t)) for t in types}
    storeys = [f"{s.Name} ({getattr(s, 'Elevation', '')})" for s in f.by_type("IfcBuildingStorey")]
    spaces = [f"{s.Name or ''} {s.LongName or ''}".strip() for s in f.by_type("IfcSpace")]
    txt = f"IFC schema {f.schema}\nCounts: {counts}\nStoreys: {storeys}\nSpaces: {spaces[:200]}"
    d = Document(p, "ifc", 1, [Chunk(p.name, 1, txt, "ifc")])
    d.summary = {"counts": counts, "storeys": storeys}
    return d


# ---------------------------------------------------------------------- search with citations (BM25)
_tok = re.compile(r"[\w؀-ۿ]+", re.U)


def _tokens(s: str) -> list[str]:
    return [t.lower() for t in _tok.findall(s)]


class Library:
    """All documents uploaded in the session; keyword search (BM25) with page citations."""

    def __init__(self):
        self.docs: list[Document] = []

    def add(self, d: Document):
        self.docs = [x for x in self.docs if x.path != d.path] + [d]

    @property
    def chunks(self):
        return [c for d in self.docs for c in d.chunks]

    def search(self, query: str, k: int = 5) -> list[tuple[float, Chunk, str]]:
        chunks = self.chunks
        if not chunks:
            return []
        docs_t = [_tokens(c.text) for c in chunks]
        N = len(docs_t); avg = sum(map(len, docs_t)) / N or 1
        df = Counter(t for d in docs_t for t in set(d))
        q = _tokens(query)
        scores = []
        for c, d in zip(chunks, docs_t):
            tf = Counter(d); s = 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
                    s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
            if s > 0:
                scores.append((s, c, _snippet(c.text, q)))
        return sorted(scores, key=lambda x: -x[0])[:k]

    def context_for(self, query: str, k: int = 4, limit: int = 6000) -> str:
        out, n = [], 0
        for s, c, snip in self.search(query, k):
            block = f"[{c.doc} p.{c.page}{' (OCR)' if c.source == 'ocr' else ''}]\n{c.text[:2000]}"
            if n + len(block) > limit:
                break
            out.append(block); n += len(block)
        return "\n\n".join(out)

    def describe(self) -> str:
        return "\n".join(f"- {d.path.name}: {d.kind}, {d.pages} page(s)"
                         + (f", scanned pages {d.scanned_pages}" if d.scanned_pages else "") for d in self.docs)


def _snippet(text, q, width=160):
    low = text.lower()
    pos = min((low.find(t) for t in q if t in low), default=0)
    return text[max(0, pos - width // 2): pos + width // 2].replace("\n", " ")


def find_dimensions(text: str) -> list[str]:
    """Dimension-like strings: 3.80, 3,20, 380, 2.05 m, 20 cm ..."""
    return re.findall(r"\b\d{1,2}[.,]\d{2}\b(?:\s?m)?|\b\d{2,4}\s?cm\b", text)
