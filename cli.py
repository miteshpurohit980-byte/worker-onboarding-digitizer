"""CLI: run the extractors on ./sample_data and print results.  python cli.py [--recognizer tesseract|trocr]"""
import argparse
from core import samples, pipeline, recognizers
from core.config import FIELDS

ap = argparse.ArgumentParser()
ap.add_argument("--recognizer", default=None)
ap.add_argument("--no-form", action="store_true")
ap.add_argument("--set", default=None)
a = ap.parse_args()
rec = recognizers.get(a.recognizer) if a.recognizer else None
for folder in [f for f in samples.list_sets() if not a.set or f.name == a.set]:
    paths = samples.load_set(folder)
    if a.no_form:
        paths["form"] = []
    print(f"\n=== {folder.name} ===", {k: len(v) for k, v in paths.items() if v})
    r = pipeline.process(paths, recognizer=rec)
    for w in r["warnings"]:
        print("  WARNING:", w)
    for key, *_ in FIELDS:
        f = r["fields"][key]
        if f["value"]:
            print(f"  {key:20s} {f['status']:19s} {f['source']:13s} {f['value']}  {'; '.join(f['notes'])}")
    print("  photo:", r["photo"]["label"] if r["photo"] else None)
