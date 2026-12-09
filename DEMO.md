# Demo script (about 5 minutes)

All documents in `demo_data/` are synthetic (invented names, numbers and images, each stamped "SYNTHETIC DEMO").
Real worker documents never go in the repo. Put them in `sample_data/` on your own laptop only.

## Setup (once, before the demo)
```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Use Python 3.10 to 3.12 (the OCR packages ship ready-made wheels for these). First start takes a minute.
Tesseract is optional. Without it printed OCR still works through RapidOCR. Handwriting reading is
better with the optional TrOCR model, (see README), though it did not help on our real samples; the demo works without it, and the demo works without it.
Run the tests as a sanity check: `pip install -r requirements-dev.txt` then `pytest` (all tests should pass).

## Click path
0. Sign in as `admin` / `admin123` (staff user: `hr` / `hr123`, which has no Admin tab).
1. **Upload** tab (top bar). Say: "Today HR re-types every worker's documents by hand. This reads them and a person only confirms."
2. Open **Try it with sample documents** and pick `demo_A_consistent`. Point at the five slots: form, Aadhaar, PAN, bank document, photo.
   Say: "In real use you upload photos or scans in these slots. A keyword check warns if a file is in the wrong slot."
3. Click **Read sample**; the Review page opens by itself. While it runs: "It reads printed documents with OCR, tries the Aadhaar QR, and reads the handwritten form line by line."
4. **Review** page. Walk down the table:
   - Every field shows its source (Aadhaar, PAN, cheque, form) and a status.
   - `aadhaar_no` is **verified**: the checksum is valid AND the form agrees with the Aadhaar card. That is the only way a field gets "verified".
   - Most other fields are **needs confirmation**: one source only, or OCR is unsure. Say: "We never claim more than we checked."
   - Fix a wrong value by typing over it. Add a missing field by hand. Tick consent, then **Save**. Save stays disabled until consent is ticked and every required field has a value.
5. **Workers** page: the saved worker is listed. Download the CSV.
   Then the **Attendance** page: tap In and Out for a worker, tap the name for the month, and show the pay box.
6. **Back to the Upload tab**, read `demo_B_dob_conflict`.
   Talking point: **the best source wins**. Aadhaar says 02/09/1998, PAN says 20/09/1998; the Aadhaar date is filled in.
   Say: "Each field takes its value from the most reliable document available, and a person checks it before saving."
7. **Accuracy** page: after you correct fields, it counts how often the machine value was right per field. Say: "This is how we measure whether it is good enough, field by field, and where to improve."

## Honest limits to mention
- Handwriting is the hardest part. Digits are read fairly well, names, dates and free text often need correction. Every handwritten value is a suggestion to confirm.
- Aadhaar QR decoding is attempted but the UIDAI signature is not verified, so QR data is never marked verified.
- This is a proof of concept: no login, no encryption of the database, single user.

## If something goes wrong live
- App will not start: `pip install -r requirements.txt` again inside the activated venv.
- Page looks stale: press R in the browser or stop and rerun `streamlit run app.py`.
- Slow first process: the OCR model loads once. Second run is quick.
