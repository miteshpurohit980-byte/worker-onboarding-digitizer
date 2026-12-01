"""Field configuration. Edit this file to change required flags or source priority."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPLOADS = ROOT / "uploads"
SAMPLE_DIR = ROOT / "sample_data"      # your own local files (git-ignored)
DEMO_DIR = ROOT / "demo_data"          # synthetic documents shipped with the repo
DB_URL = f"sqlite:///{ROOT / 'workers.db'}"
DICT_FILE = ROOT / "config" / "dictionaries.json"

# key, label, type, required, validator name
FIELDS = [
    ("name", "Name", "text", True, "name"),
    ("father_husband_name", "Father / husband name", "text", True, "name"),
    ("dob", "Date of birth", "date", True, "date"),
    ("gender", "Gender", "text", False, None),
    ("designation", "Designation", "text", True, None),
    ("department", "Department", "text", True, None),
    ("joining_date", "Joining date", "date", True, "date"),
    ("marital_status", "Marital status", "text", True, None),
    ("nominee_name", "Nominee name", "text", True, "name"),
    ("education", "Education", "text", True, None),
    ("temp_address", "Temporary address", "text", True, None),
    ("permanent_address", "Permanent address", "text", True, None),
    ("mobile", "Mobile", "phone", True, "mobile"),
    ("aadhaar_no", "Aadhaar number", "number", True, "aadhaar"),
    ("pan_no", "PAN number", "text", False, "pan"),
    ("bank_name", "Bank name", "text", False, None),
    ("account_no", "Account number", "number", False, "account"),
    ("ifsc", "IFSC", "text", False, "ifsc"),
    ("account_holder", "Account holder", "text", False, "name"),
    ("experience", "Experience", "text", True, None),
    ("current_salary", "Current salary", "number", True, "number"),
    ("expected_salary", "Expected salary", "number", True, "number"),
]
FIELD_BY_KEY = {f[0]: {"key": f[0], "label": f[1], "type": f[2], "required": f[3], "validator": f[4]} for f in FIELDS}

# Source priority, highest first. "manual" is whatever the admin types.
PRIORITY = {
    "name": ["aadhaar", "pan", "form"],
    "father_husband_name": ["pan", "aadhaar_back", "form"],
    "dob": ["aadhaar", "pan", "form"],
    "gender": ["aadhaar"],
    "permanent_address": ["aadhaar_back", "form"],
    "aadhaar_no": ["aadhaar", "aadhaar_back", "form"],
    "pan_no": ["pan"],
    "bank_name": ["cheque"], "account_no": ["cheque"], "ifsc": ["cheque"], "account_holder": ["cheque"],
}
FORM_ONLY = ["designation", "department", "joining_date", "marital_status", "nominee_name",
             "education", "temp_address", "mobile", "experience", "current_salary", "expected_salary"]
for _k in FORM_ONLY:
    PRIORITY[_k] = ["form"]

# The 16 handwritten rows, top to bottom (fixed template).
FORM_ROWS = ["name", "father_husband_name", "dob", "designation", "department", "joining_date",
             "marital_status", "nominee_name", "education", "temp_address", "permanent_address",
             "mobile", "aadhaar_no", "experience", "current_salary", "expected_salary"]

SLOTS = ["form", "aadhaar", "pan", "bank", "photo"]
STATUSES = ["verified", "needs_confirmation", "manual", "missing"]


def load_dictionaries():
    return json.loads(DICT_FILE.read_text())


def add_to_dictionary(name, value):
    d = load_dictionaries()
    if value and value not in d[name]:
        d[name].append(value)
        DICT_FILE.write_text(json.dumps(d, indent=2))
