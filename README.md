# Worker Onboarding Digitizer

| Folder | What it is | Where it runs |
|---|---|---|
| [`php/`](php/) | Laravel 11 module: manual entry, validation, worker list, CSV, PDF. No OCR. | cPanel shared hosting (PHP 8.2, MySQL) |
| [`legacy-python/`](legacy-python/) | The original Streamlit proof of concept with OCR and handwriting reading. Unchanged. | Any machine or plan that can run Python |

What was ported, dropped or deferred: [`docs/PORTING.md`](docs/PORTING.md).

## Switching back to Python
The Python app is complete inside `legacy-python/`:

```bash
cd legacy-python
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate (Python 3.10 to 3.12)
pip install -r requirements.txt
streamlit run app.py
```

- It now looks for `workers.db`, `uploads/` and `sample_data/` inside `legacy-python/`. If you have local copies at the
  repository root from before the move, move them into `legacy-python/` by hand. All three stay git-ignored in both places.
- A hosted deployment (for example Streamlit Community Cloud) needs its entry file changed to `legacy-python/app.py`.
- The two versions use separate databases. Records entered in the PHP version are not visible to the Python app;
  moving them would need an export and import step that does not exist yet.
