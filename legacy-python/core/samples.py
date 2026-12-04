"""Load a sample set from ./sample_data. Each subfolder is one worker; file name prefix = slot
(form*, aadhaar*, pan*, bank*/cheque*, photo*). Loose files in sample_data/ are treated as one set."""
from .config import SAMPLE_DIR, DEMO_DIR, SLOTS

EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def list_sets():
    sets = []
    if SAMPLE_DIR.exists():
        sets = [d for d in sorted(SAMPLE_DIR.iterdir()) if d.is_dir()]
        if any(f.suffix.lower() in EXT for f in SAMPLE_DIR.iterdir() if f.is_file()):
            sets.insert(0, SAMPLE_DIR)
    if DEMO_DIR.exists():
        sets += [d for d in sorted(DEMO_DIR.iterdir()) if d.is_dir()]
    return [d for d in sets if any(load_set(d).values())]   # skip folders with nothing named form*, aadhaar*, ...


def load_set(folder):
    """Returns {slot: [Path, ...]}"""
    out = {s: [] for s in SLOTS}
    for f in sorted(folder.iterdir()):
        if not f.is_file() or f.suffix.lower() not in EXT:
            continue
        n = f.stem.lower()
        slot = "bank" if n.startswith(("bank", "cheque", "passbook")) else next((s for s in SLOTS if n.startswith(s)), None)
        if slot:
            out[slot].append(f)
    return out
