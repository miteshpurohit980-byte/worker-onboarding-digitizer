"""Printed-text OCR with two engines behind one function.
1. RapidOCR (pip-only, ONNX, runs on CPU). Used first when installed.
2. Tesseract (needs the system binary). Used if RapidOCR is missing or fails.
Both return plain text, one line per row of text. Nothing raises: on failure you get ''."""
import functools
import cv2
import numpy as np


@functools.lru_cache(maxsize=1)
def _rapid():
    try:
        from rapidocr_onnxruntime import RapidOCR
        return RapidOCR()
    except Exception:
        return None


@functools.lru_cache(maxsize=1)
def lang():
    try:
        import pytesseract
        have = pytesseract.get_languages()
    except Exception:
        return None
    if "eng" in have and "hin" in have:
        return "eng+hin"
    return "eng" if "eng" in have else None


def engine():
    return "rapidocr" if _rapid() else ("tesseract" if lang() else None)


def available():
    return engine() is not None


def _rapid_text(img):
    x = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC) if max(img.shape[:2]) < 2000 else img   # phone and WhatsApp photos are ~1600px
    res, _ = _rapid()(x)
    if not res:
        return ""
    items = []  # (y_center, x_left, height, text)
    for box, txt, _c in res:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append(((min(ys) + max(ys)) / 2, min(xs), max(ys) - min(ys), txt))
    items.sort()
    lines, cur = [], []
    for it in items:   # group boxes that sit on the same row
        if cur and abs(it[0] - cur[-1][0]) > 0.5 * max(it[2], cur[-1][2]):
            lines.append(cur)
            cur = []
        cur.append(it)
    if cur:
        lines.append(cur)
    return "\n".join(" ".join(t for *_, t in sorted(l, key=lambda i: i[1])) for l in lines)


def _tess_text(img, psm=6):
    import pytesseract
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    if max(g.shape) < 1400:
        g = cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return pytesseract.image_to_string(g, lang=lang(), config=f"--psm {psm}")


def text(img, psm=6):
    """Full-image text, best available engine."""
    if _rapid():
        try:
            t = _rapid_text(img)
            if t.strip():
                return t
        except Exception:
            pass
    if lang():
        try:
            return _tess_text(img, psm)
        except Exception:
            return ""
    return ""
