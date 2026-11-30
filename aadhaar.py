"""Aadhaar extraction: QR first (zxing-cpp, several preprocessing attempts), OCR fallback."""
import re
import cv2
import numpy as np
import zxingcpp
from . import ocr, cleanup
from .validators import aadhaar as aadhaar_ok, parse_date


def read_qr_text(img):
    """Try the raw, upscaled, thresholded and rotated image until a QR decodes."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    tries = [g, cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC),
             cv2.threshold(g, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1],
             cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10)]
    tries += [cv2.rotate(g, r) for r in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE)]
    for t in tries:
        try:
            for r in zxingcpp.read_barcodes(t):
                if r.text:
                    return r.text
        except Exception:
            continue
    return None


def parse_secure_qr(qr_text):
    """Decode the Aadhaar secure QR (a big integer). Returns dict or None.
    NOTE: this decodes the data. It does NOT check the UIDAI digital signature, so the
    result is still 'needs_confirmation' unless the number also matches another document."""
    if not qr_text or not qr_text.strip().isdigit():
        return None
    try:
        from pyaadhaar.decode import AadhaarSecureQr
        d = AadhaarSecureQr(int(qr_text.strip())).decodeddata()
    except Exception:
        return None
    return {
        "name": d.get("name"), "dob": d.get("dob"), "gender": {"M": "Male", "F": "Female"}.get(d.get("gender"), d.get("gender")),
        "address": ", ".join(str(d.get(k)) for k in ("house", "street", "landmark", "loc", "po", "dist", "state", "pc") if d.get(k)),
        "aadhaar_last4": d.get("aadhaar_last_4_digit"),
    }


def parse_ocr(text):
    """Pull fields out of OCR text. Ignores 16-digit VIDs (never stored)."""
    out = {}
    t = re.sub(r"VID\s*:?\s*(\d{4}\s?){4}", " ", text, flags=re.I)
    t = re.sub(r"\b\d{4}\s\d{4}\s\d{4}\s\d{4}\b", " ", t)
    for m in re.finditer(r"\b(\d{4})\s?(\d{4})\s?(\d{4})\b", t):
        num = "".join(m.groups())
        ok, _ = aadhaar_ok(num)
        if ok or "aadhaar_no" not in out:
            out["aadhaar_no"] = num
        if ok:
            break
    lines = [l.strip() for l in t.splitlines() if l.strip()]
    dob_i = next((i for i, l in enumerate(lines) if re.search(r"do[b8]|birth", l, re.I)), None)
    if dob_i is not None:
        m = re.search(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", lines[dob_i]) or re.search(r"(\d{2})(\d{2})[/\-.](\d{4})", lines[dob_i])
        if m:
            ok, v = parse_date("/".join(m.groups()))
            if ok:
                out["dob"] = v
        for l in reversed(lines[max(0, dob_i - 3):dob_i]):  # name sits just above DOB
            if re.fullmatch(r"[A-Za-z .]{3,}", l) and not re.search(r"government|india|authority", l, re.I):
                out["name"] = re.sub(r"\s+", " ", l).strip()
                break
    g = re.search(r"\b(male|female|transgender)\b", t, re.I)
    if g:
        out["gender"] = g.group(1).capitalize()
    so = re.search(r"(?:S/?O|D/?O|W/?O|C/?O)\s*:\s*([A-Za-z .]+)", t)
    if so:
        nm = so.group(1).split("\n")[0].split(",")[0].strip(" ,.")
        if " " in nm or len(nm) <= 14:   # squashed text with no spaces is unreliable, skip it
            out["father_husband_name"] = nm
    addr = re.search(r"Address\s*:?\s*(.+?)(\b\d{6}\b)", t, re.I | re.S)
    if addr:
        block = re.sub(r"\s+", " ", addr.group(1)).strip(" ,")
        block = re.sub(r"^(?:S/?O|D/?O|W/?O|C/?O)\s*:\s*[A-Za-z ]+?(?=\s|,)\s*[A-Za-z ]*?(?:,|\s(?=[a-z]))", "", block, count=1) if "," in block else block
        out["permanent_address"] = f"{block} {addr.group(2)}".strip()
    return out


def extract(images):
    """images: list of BGR arrays (one image may hold front and back). Returns a list of
    candidates: dict(field, value, source, source_document, confidence, via)."""
    cands = []
    for di, img in enumerate(images):
        qr = read_qr_text(img)
        if not qr:
            for card in cleanup.split_cards(img):
                qr = read_qr_text(card)
                if qr:
                    break
        qdata = parse_secure_qr(qr)
        fields = parse_ocr(ocr.text(img))
        conf = 0.6
        if qdata:   # QR data beats OCR for the fields it carries
            conf = 0.9
            for k in ("name", "dob", "gender", "permanent_address"):
                key = "address" if k == "permanent_address" else k
                if qdata.get(key):
                    fields[k] = qdata[key]
        for k, v in fields.items():
            src = "aadhaar_back" if k in ("permanent_address", "father_husband_name") else "aadhaar"
            cands.append({"field": k, "value": v, "source": src, "source_document": f"aadhaar#{di + 1}",
                          "confidence": conf, "via": "qr" if qdata else "ocr"})
    return cands
