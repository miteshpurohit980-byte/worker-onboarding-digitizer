"""Merge engine: pick one value per field by source priority, cross-check other sources."""
from rapidfuzz import fuzz
from . import validators as V
from .config import FIELDS, FIELD_BY_KEY, PRIORITY, load_dictionaries


def _same(field, a, b):
    if field in ("dob", "aadhaar_no", "pan_no", "mobile", "account_no", "ifsc"):
        return V.validate(FIELD_BY_KEY[field]["validator"], a)[1] == V.validate(FIELD_BY_KEY[field]["validator"], b)[1]
    if field in ("name", "father_husband_name", "account_holder"):
        x, y = a.lower().replace(".", " "), b.lower().replace(".", " ")
        if fuzz.token_sort_ratio(x, y) >= 85:
            return True
        # initials: "R K Sharma" vs "Rakesh Kumar Sharma"
        tx, ty = x.split(), y.split()
        return bool(tx and ty and tx[-1] == ty[-1] and all(p[0] == q[0] for p, q in zip(tx, ty)))
    return a.strip().lower() == b.strip().lower()


def merge(candidates, manual=None):
    """candidates: list of dicts (field, value, source, source_document, confidence, via, flags?).
    Returns {field: dict(value, source, source_document, confidence, status, notes, alternatives)}."""
    manual = manual or {}
    out = {}
    for key, *_ in FIELDS:
        cfg = FIELD_BY_KEY[key]
        cs = [c for c in candidates if c["field"] == key and c["value"]]
        order = PRIORITY.get(key, [])
        cs.sort(key=lambda c: (order.index(c["source"]) if c["source"] in order else 99, -c["confidence"]))
        # an invalid value should not beat a valid one from a lower source
        cs.sort(key=lambda c: not V.validate(cfg["validator"], c["value"])[0])
        rec = {"value": "", "source": None, "source_document": None, "confidence": 0.0,
               "status": "missing", "notes": [], "alternatives": []}
        if key in manual and manual[key]:
            rec.update(value=manual[key], source="manual", status="manual")
        elif cs:
            top = cs[0]
            ok, norm = V.validate(cfg["validator"], top["value"])
            rec.update(value=norm if cfg["validator"] in ("aadhaar", "pan", "ifsc", "mobile", "account", "date") else top["value"],
                       source=top["source"], source_document=top["source_document"], confidence=top["confidence"])
            rec["notes"] += top.get("flags", [])
            others = [c for c in cs[1:] if c["source"] != top["source"]]
            agree = [c for c in others if _same(key, top["value"], c["value"])]
            conflict = [c for c in others if not _same(key, top["value"], c["value"])]
            rec["alternatives"] = [{"value": c["value"], "source": c["source"], "source_document": c["source_document"]} for c in conflict]
            if conflict:
                rec["notes"].append("Conflict: " + ", ".join(f"{c['source']}={c['value']}" for c in conflict))
            # verified = a real check passed: valid checksum/format AND a second independent source agrees
            checked = cfg["validator"] in ("aadhaar", "pan", "ifsc", "mobile", "date", "account")
            rec["status"] = "verified" if (ok and checked and agree and not conflict) else "needs_confirmation"
            if cfg["validator"] == "aadhaar" and not ok:
                rec["notes"].append("invalid Aadhaar number, check digits")
            elif cfg["validator"] and not ok and cfg["validator"] != "name":
                rec["notes"].append("value failed format check")
        out[key] = rec
    return out


def missing_required(fields):
    return [k for k, v in fields.items() if FIELD_BY_KEY[k]["required"] and not (v["value"] or "").strip()]
