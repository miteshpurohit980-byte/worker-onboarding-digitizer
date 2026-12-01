# Plan: Worker Onboarding Digitizer (proof of concept)

Goal: cut the typing time of onboarding a worker. An admin uploads a handwritten BIO-DATA form and any
official documents. The app extracts, merges, flags what is checked or uncertain, and the admin fixes the rest.
This is a demo build, not an enterprise one. Human-in-the-loop by design.

## Stack
Python, Streamlit (multi-page), SQLite via SQLAlchemy, local `uploads/` folder. Free and local only.

## Layout
```
app.py                  New worker page (upload slots, Load sample, Process)
views/1_Review.py       Review/edit: chips, source image beside each field, photo, consent, Save
views/2_Workers.py      Worker list, filters, CSV export, detail view (Aadhaar masked)
views/3_Accuracy.py     Accuracy from the correction log
core/config.py          Field config: required flags, source priority
core/validators.py      Aadhaar (Verhoeff), PAN, IFSC, mobile, dates, age
core/cleanup.py         Page/card detection, perspective, deskew, contrast
core/ocr.py             Printed text: RapidOCR first, Tesseract fallback
core/aadhaar.py pan.py cheque.py   Printed document extractors
core/form.py            Handwritten form: lines -> 16 fields -> crops -> recognizer
core/recognizers.py     Pluggable recognizers: TrOCR, RapidOCR, Tesseract (add more in REGISTRY)
core/postprocess.py     Digit fixes, date format, dictionary snapping, under-18 warning
core/merge.py           Candidates -> one value per field by source priority, status
core/photo.py           Face crop + blur check
core/pipeline.py        Runs everything on one batch
core/samples.py         Load sample sets from ./sample_data
core/db.py              workers, documents, field_values, corrections
cli.py                  Print extracted fields for ./sample_data
tests/                  Unit tests (made-up data only)
```

## Milestones
1. Skeleton: app, DB models, field config, upload slots, document storage, Load sample.
2. Printed documents: Aadhaar, PAN, cheque extractors + validators, CLI on ./sample_data.
3. Photo crop and live capture, merge engine, review page, save, worker list, CSV export.
4. Handwritten form: page detection, line mapping, crops, recognizers, post-processing, snapping.
5. Accuracy page, unit tests, final README.

See README.md for what works and what does not at each milestone.
