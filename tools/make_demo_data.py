"""Create SYNTHETIC demo documents in demo_data/. Every value is invented. Safe to share and to host.
Run: python tools/make_demo_data.py"""
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from stdnum import verhoeff

OUT = Path(__file__).resolve().parent.parent / "demo_data"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
ITALIC = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def fake_aadhaar(seed):
    r = random.Random(seed)
    base = str(r.randint(2, 9)) + "".join(str(r.randint(0, 9)) for _ in range(10))
    return base + verhoeff.calc_check_digit(base)


def stamp(img):
    d = ImageDraw.Draw(img)
    d.text((10, img.height - 22), "SYNTHETIC DEMO DOCUMENT - NOT REAL", fill=(160, 160, 160), font=font(FONT, 13))


def aadhaar(path, p):
    im = Image.new("RGB", (1000, 640), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1000, 70], fill=(240, 240, 240))
    d.text((30, 18), "Government of India", fill="black", font=font(BOLD, 30))
    d.text((30, 150), p["name"], fill="black", font=font(BOLD, 34))
    d.text((30, 210), f"DOB: {p['aadhaar_dob']}", fill="black", font=font(FONT, 30))
    d.text((30, 260), p["gender"], fill="black", font=font(FONT, 30))
    a = p["aadhaar"]
    d.text((30, 420), f"{a[:4]} {a[4:8]} {a[8:]}", fill="black", font=font(BOLD, 56))
    d.text((30, 520), "Aadhaar - demo specimen", fill=(90, 90, 90), font=font(FONT, 24))
    stamp(im); im.save(path)


def pan(path, p):
    im = Image.new("RGB", (1000, 620), (225, 235, 250))
    d = ImageDraw.Draw(im)
    d.text((30, 20), "INCOME TAX DEPARTMENT", fill="black", font=font(BOLD, 32))
    d.text((30, 70), "GOVT. OF INDIA", fill="black", font=font(FONT, 26))
    d.text((30, 150), "Permanent Account Number", fill="black", font=font(FONT, 24))
    d.text((30, 190), p["pan"], fill="black", font=font(MONO, 52))
    d.text((30, 280), "Name", fill="black", font=font(FONT, 22))
    d.text((30, 310), p["name"], fill="black", font=font(BOLD, 34))
    d.text((30, 380), "Father's Name", fill="black", font=font(FONT, 22))
    d.text((30, 410), p["father"], fill="black", font=font(BOLD, 34))
    d.text((30, 480), "Date of Birth", fill="black", font=font(FONT, 22))
    d.text((30, 510), p["pan_dob"], fill="black", font=font(BOLD, 34))
    stamp(im); im.save(path)


def cheque(path, p):
    im = Image.new("RGB", (1100, 520), (250, 245, 225))
    d = ImageDraw.Draw(im)
    d.text((30, 20), "STATE BANK OF INDIA (demo)", fill="black", font=font(BOLD, 34))
    d.text((30, 80), f"IFSC: {p['ifsc']}", fill="black", font=font(BOLD, 30))
    d.text((30, 140), "Pay ______________________________  or bearer", fill="black", font=font(FONT, 26))
    d.text((30, 280), f"A/c No. {p['account']}", fill="black", font=font(BOLD, 36))
    d.text((600, 400), f"{p['name']} S/O", fill="black", font=font(BOLD, 30))
    stamp(im); im.save(path)


def form(path, p, labels):
    W, H = 1240, 1754
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.text((W // 2 - 220, 40), "BIO-DATA FORM (demo)", fill="black", font=font(BOLD, 44))
    top, gap = 150, 96
    for i, (label, key) in enumerate(labels):
        y = top + i * gap + 70
        d.text((40, y - 40), label + " :", fill="black", font=font(FONT, 28))
        d.line([(int(W * 0.30), y), (W - 40, y)], fill="black", width=2)
        d.text((int(W * 0.31), y - 48), p["form"].get(key, ""), fill=(20, 40, 160), font=font(ITALIC, 36))
    stamp(im); im.save(path)


LABELS = [("Name", "name"), ("Father / Husband name", "father_husband_name"), ("Date of birth", "dob"),
          ("Designation", "designation"), ("Department", "department"), ("Joining date", "joining_date"),
          ("Marital status", "marital_status"), ("Nominee name", "nominee_name"), ("Education", "education"),
          ("Temporary address", "temp_address"), ("Permanent address", "permanent_address"), ("Mobile", "mobile"),
          ("Aadhaar number", "aadhaar_no"), ("Experience", "experience"), ("Current salary", "current_salary"),
          ("Expected salary", "expected_salary")]

PEOPLE = {
    "demo_A_consistent": dict(
        name="ARJUN DEMOSHARMA", father="VIJAY DEMOSHARMA", gender="MALE", aadhaar=fake_aadhaar(101),
        aadhaar_dob="14/03/1995", pan="ABCPD1234E", pan_dob="14/03/1995",
        ifsc="SBIN0001234", account="30112233445",
        form=dict(name="Arjun Demosharma", father_husband_name="Vijay Demosharma", dob="14/03/1995",
                  designation="Helper", department="Packing", joining_date="01/12/2026", marital_status="Single",
                  nominee_name="Sita Demosharma", education="10th pass", temp_address="12 Test Road, Demo City",
                  permanent_address="12 Test Road, Demo City", mobile="9000000001", experience="2 years",
                  current_salary="12000", expected_salary="15000")),
    "demo_B_dob_conflict": dict(
        name="MEERA TESTKUMARI", father="RAJESH TESTKUMAR", gender="FEMALE", aadhaar=fake_aadhaar(202),
        aadhaar_dob="02/09/1998", pan="PQRPT5678K", pan_dob="20/09/1998",   # deliberately differs from Aadhaar
        ifsc="SBIN0004321", account="40998877665",
        form=dict(name="Meera Testkumari", father_husband_name="Rajesh Testkumar", dob="02/09/1998",
                  designation="Operator", department="Stitching", joining_date="05/12/2026", marital_status="Married",
                  nominee_name="Rajesh Testkumar", education="12th pass", temp_address="7 Sample Lane, Demo City",
                  permanent_address="7 Sample Lane, Demo City", mobile="9000000002", experience="4 years",
                  current_salary="14000", expected_salary="18000")),
}
for p in PEOPLE.values():
    p["form"]["aadhaar_no"] = p["aadhaar"]


def main():
    for name, p in PEOPLE.items():
        d = OUT / name
        d.mkdir(parents=True, exist_ok=True)
        form(d / "form.png", p, LABELS)
        aadhaar(d / "aadhaar_1.png", p)
        pan(d / "pan_1.png", p)
        cheque(d / "bank_1.png", p)
    print("written to", OUT)


if __name__ == "__main__":
    main()
