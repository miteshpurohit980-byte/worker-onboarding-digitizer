# Worker Onboarding Digitizer (proof of concept)

A small Streamlit app that turns a new worker's paperwork into one reviewed record.
An admin uploads a handwritten BIO-DATA form and any of: Aadhaar, PAN, cheque/passbook, photo.
The app reads them, merges the values into one record, marks each field with an honest status,
and the admin confirms or fixes the rest before saving.

This is a demo for a small manufacturing company, **not an enterprise build**. It is human-in-the-loop:
the aim is to cut typing time, not to remove the person. Free and local only: no paid APIs, no cloud OCR,
no data leaves the machine.

## What it does
- Upload slots: Form, Aadhaar (several images), PAN, Bank document, Photo. A keyword check warns when a file
  looks like it is in the wrong slot. "Try it with sample documents" reads a set from `demo_data/` or `./sample_data` so the demo runs without uploading.
- Printed documents: Aadhaar (QR first, OCR fallback, Verhoeff check, VID ignored and never stored), PAN
  (format + checksum rules), cheque (IFSC, account number, holder name with trailing "S/O" removed, bank from IFSC).
- Handwritten form: finds the ruled lines, maps the 16 rows to fields, crops each value, and runs a pluggable
  recognizer (RapidOCR by default, with TrOCR and Tesseract as alternatives). Free engines read real handwriting poorly, so each handwritten line is shown above its field to check or type. If the line count is wrong it says
  "layout not recognised" and does not guess.
- Post-processing: digit-confusion fixes, date and mobile formats, dictionary snapping (editable JSON lists in
  `config/dictionaries.json`), under-18 warning.
- Merge engine: source priority per field (see `core/config.py`), the best available source wins each field. Disagreements are not flagged; the admin checks values.
- Review page: field chips, source badge, source image or handwritten crop beside each field, photo panel
  (live camera or upload), consent checkbox, save.
- Worker list: search, filters, CSV export, detail view, Aadhaar masked by default. The detail view can edit the current salary,
  PF number and ESIC number.
- Company first: pick the company (ABC or XYZ in the demo, from `config/companies.json`) on the Upload tab before adding documents.
  Review starts with that company filled in, and it is required to save once the list is set up.
- PF and ESIC numbers: two plain text fields typed on the Review page. No document carries them, so there is no format check.
- Attendance tab: see the section below.
- Accuracy page: built from a correction log that stores no personal values.
- Temp images are deleted when a record is saved or discarded, when a new one is read, and on log out.

## Attendance
- **Today's table** lists every worker whose remark is Working (Left and On Leave are skipped), with a company filter. Columns: No.,
  worker name, today's date, day, state, In / Out, hours. Today's date is fixed (India time) and cannot be changed.
- **State** is Working or Holiday. Sundays start as Holiday; set the state to Working to keep a Sunday. On a Holiday the In button
  is off, so hours cannot be recorded until the state is Working.
- **In** (green) records the current time once. **Out** (red) records the leaving time and then the hours are shown.
  **Clear** removes a mistaken tap for today.
- **Tap a worker's name** (Streamlit cannot detect a double click) to open that worker's whole month, with a month picker.
- **Pay box** under the month: monthly salary (starts at the bio-data current salary; "Save" keeps it as the worker's current salary),
  days to divide by (starts at the month's working days), usual hours per day, and an overtime rate (starts at 1, meaning the
  normal hourly pay). Pay per hour = salary / (days x hours per day). Overtime hours are the hours above the usual hours on each
  Working day. Overtime pay = overtime hours x pay per hour x rate. Hours on a Holiday are shown but not counted.
- Times are stored as India time (+05:30), so the hosted app (which runs on UTC) still shows the right date.
- Limits: one In and one Out per calendar day, so a night shift that ends after midnight is not supported; the figures are a
  calculator and are not stored; the overtime rate in Indian law is often 2x, so check the company's rule.

## Field statuses (what they really mean)
| Status | Meaning |
|---|---|
| verified | A real check passed: valid checksum/format **and** a second document agrees. |
| needs_confirmation | Read by OCR/handwriting, or a check has not passed. Please confirm. |
| manual | Typed by the admin. |
| missing | Nothing found. |

Names, addresses and other free text are never marked "verified" because no real check exists for them.
The Aadhaar secure QR is decoded when found, but the UIDAI signature is **not** verified in this POC,
so QR data is still "needs confirmation" unless another document agrees.

## Using the app
- **Login.** Demo users are in `config/users.json`: `admin` / `admin123` (sees the Admin tab) and `hr` / `hr123` (staff).
  This is proof-of-concept login only: plain-text passwords in a file, no lockout, no encryption. A real deployment needs
  hashed passwords or single sign-on before any real worker data goes in.
- **Navigation.** Top bar: Upload, Review, Workers, Attendance, Accuracy, and Admin (admins only). On a phone the bar scrolls sideways. Full Aadhaar numbers and document images are shown to admins only. Layout is single column and stacks on a phone.
- **Admin tab.** Engine info (printed text and handwriting engines), the "Start over" reset, and the dictionaries.
- **Light and dark mode.** The app follows the device setting. Change it from the top right menu (three dots) > Settings > Theme,
  or force one in `.streamlit/config.toml` (see the comments in that file).
- **Required fields (marked *).** Exactly the fields printed on the BIO-DATA form: name, father/husband name, date of birth,
  designation, department, joining date, marital status, nominee name, education, temporary and permanent address, mobile,
  Aadhaar number, experience, current and expected salary. PAN, bank details and gender are optional.
- **Marital status.** A fixed dropdown: Married, Unmarried, Widowed (no free text). Handwriting is auto-mapped to one of
  the three (English and Hindi words, typos included); when nothing matches, the admin picks from the dropdown.
- **Temporary address.** Switch on "same as permanent address" and the temporary field is greyed out and copied.
- **Dictionaries.** Designation, department and education are matched against lists in
  `config/dictionaries.json`. When you type a value that is not in a list, a "Remember ..." box appears. Tick it and Save: the
  value joins the list, and the next worker with the same value matches without a "not in list" warning. On a hosted app the file
  resets when the app restarts, so keep the lists in the repo if you want them permanent.
- **Company list and PDF header.** The Company dropdown on the Review form reads `config/companies.json`; an empty list shows
  "Company list coming soon". The Workers tab prints each worker as a one-page PDF. The PDF's company header comes from
  `config/company_header.json`: leave `name` and `logo` empty for no header, or set a `default` and per-company entries keyed
  by the exact company name, so a real company name and logo drop in later without any code change.

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate (use Python 3.10 to 3.12)
pip install -r requirements.txt
streamlit run app.py
```
Optional pieces:
- **Tesseract** (fallback OCR and the "Tesseract" recognizer): Ubuntu `sudo apt install tesseract-ocr tesseract-ocr-hin`,
  macOS `brew install tesseract tesseract-lang`, Windows: installer from UB Mannheim, tick Hindi.
  The app runs without it: printed text then uses RapidOCR (pip-only).
- **TrOCR handwriting model**: `pip install torch --index-url https://download.pytorch.org/whl/cpu` then
  `pip install -r requirements-trocr.txt`. The model (about 1.3 GB) downloads once and is cached. It is slow on CPU
  (about 3 seconds per field).
- **Demo documents**: `demo_data/` holds synthetic documents (regenerate with `python tools/make_demo_data.py`). They show up in the Sample sets list. See `DEMO.md` for the demo script.
- **Your own sample images**: put them under `sample_data/<any name>/`, named `form*`, `aadhaar*`, `pan*`, `bank*`, `photo*`.
  `sample_data/`, `uploads/` and the database file are in `.gitignore` because real documents contain personal data.

Command line check of the extractors: `python cli.py` (add `--no-form` to skip handwriting, `--set NAME` for one set).
Tests: `pip install -r requirements-dev.txt && pytest`.

## Architecture
```
 upload / sample set
        |
   core/pipeline.py --> cleanup (page, cards, contrast)
        |                 |
        |        aadhaar.py  pan.py  cheque.py   form.py -> recognizers.py -> postprocess.py
        |                 \\     |      /              \\
        |                  candidates (value, source, confidence)
        v                              |
   photo.py (face crop)          merge.py (priority, status)
                                       |
                              Review page (edit, confirm, consent)
                                       |
                      SQLite: workers, documents, field_values, corrections
```

## Known limits
- Handwriting accuracy is limited. Digits are read much better than names and addresses; treat form values as suggestions.
- Printed OCR can misread letters on poor photocopies; every OCR value stays "needs confirmation" unless another source agrees.
- No login, roles, encryption, audit log or backups. A real deployment needs them (enterprise version, later).
