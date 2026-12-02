"""Worker details as a downloadable PDF: header with name and photo, then four sections of
label/value tables. Every label shows its Hindi translation in brackets. The bundled Noto Sans
Devanagari font (assets/fonts, OFL licence) draws Hindi and English; uharfbuzz joins the Hindi letters."""
from datetime import date
from pathlib import Path
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from .config import ROOT
from .employment import effective_remark

FONTS = ROOT / "assets" / "fonts"
MAROON = (138, 40, 50)

# field key -> Hindi label. To add a field to the PDF, add it here and to SECTIONS.
HI = {
    "name": "पूरा नाम", "father_husband_name": "पिता / पति का नाम", "dob": "जन्म तिथि", "gender": "लिंग",
    "marital_status": "वैवाहिक स्थिति", "education": "शिक्षा", "mobile": "मोबाइल नंबर",
    "temp_address": "अस्थायी पता", "permanent_address": "स्थायी पता", "nominee_name": "नामांकित व्यक्ति का नाम",
    "aadhaar_no": "आधार संख्या", "pan_no": "पैन नंबर",
    "company": "कंपनी", "designation": "पद", "department": "विभाग", "joining_date": "ज्वाइनिंग की तारीख",
    "start_date": "प्रारंभ तिथि", "end_date": "समाप्ति तिथि", "remark": "टिप्पणी", "experience": "अनुभव",
    "current_salary": "वर्तमान वेतन", "expected_salary": "अपेक्षित वेतन",
    "bank_name": "बैंक का नाम", "account_no": "खाता संख्या", "ifsc": "आईएफएससी कोड", "account_holder": "खाताधारक का नाम",
}
SECTIONS = [
    ("Personal Details", "व्यक्तिगत विवरण", ["name", "father_husband_name", "dob", "gender", "marital_status",
                                              "education", "mobile", "nominee_name", "temp_address", "permanent_address"]),
    ("ID Documents", "पहचान दस्तावेज़", ["aadhaar_no", "pan_no"]),
    ("Employment Details", "रोजगार विवरण", ["company", "designation", "department", "joining_date", "start_date",
                                           "end_date", "remark", "experience", "current_salary", "expected_salary"]),
    ("Bank Details", "बैंक विवरण", ["bank_name", "account_no", "ifsc", "account_holder"]),
]
REMARK_HI = {"Working": "कार्यरत", "On Leave": "अवकाश पर", "Left": "छोड़ दिया"}
LABEL_EN = {"father_husband_name": "Father / Husband Name", "dob": "Date of Birth", "name": "Full Name",
            "aadhaar_no": "Aadhaar Number", "pan_no": "PAN Number", "ifsc": "IFSC Code", "account_no": "Account Number"}


def _label(key, labels):
    en = LABEL_EN.get(key) or labels[key].title().replace("Of", "of")
    return f"{en} ({HI[key]})"


def build_pdf(values, labels, photo_path=None, worker_id=None, mask=None):
    """values: {field: text}. labels: {field: English label}. mask: optional function applied to Aadhaar.
    Returns the PDF as bytes."""
    values = dict(values)
    values["remark"] = effective_remark(values.get("remark"), values.get("end_date"))
    if values.get("remark") in REMARK_HI:
        values["remark"] = f"{values['remark']} ({REMARK_HI[values['remark']]})"
    if mask and values.get("aadhaar_no"):
        values["aadhaar_no"] = mask(values["aadhaar_no"])

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_font("Noto", "", str(FONTS / "NotoSansDeva-Regular.ttf"))
    pdf.add_font("Noto", "B", str(FONTS / "NotoSansDeva-Bold.ttf"))
    pdf.set_text_shaping(True, script="deva", language="hin")
    pdf.set_title(f"Worker details {values.get('name', '')}")
    pdf.add_page()
    W = pdf.w - pdf.l_margin - pdf.r_margin

    # header: name and ID on the left, photo on the right
    top = pdf.get_y()
    pdf.set_font("Noto", "B", 20)
    pdf.set_text_color(*MAROON)
    pdf.multi_cell(W - 40, 10, values.get("name") or "-", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Noto", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(W - 40, 6, f"Worker ID (कर्मचारी क्रमांक): {worker_id if worker_id is not None else '-'}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(W - 40, 6, f"Printed on (मुद्रण तिथि): {date.today().strftime('%d/%m/%Y')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if photo_path and Path(photo_path).exists():
        try:
            pdf.image(str(photo_path), x=pdf.w - pdf.r_margin - 32, y=top, w=32, h=40, keep_aspect_ratio=True)
        except Exception:
            pass
    has_photo = bool(photo_path and Path(photo_path).exists())
    pdf.set_y(max(pdf.get_y(), top + 42 if has_photo else 0) + 2)
    pdf.set_draw_color(*MAROON)
    pdf.set_line_width(0.6)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(5)

    lw = W * 0.40
    for en, hi, keys in SECTIONS:
        if pdf.get_y() + 8 + 9 * len(keys) > pdf.h - 18:
            pdf.add_page()
        pdf.set_font("Noto", "B", 12)
        pdf.set_fill_color(*MAROON)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(W, 8, f"  {en} ({hi})", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(30, 30, 30)
        pdf.set_draw_color(200, 200, 200)
        pdf.set_line_width(0.2)
        for i, k in enumerate(keys):
            v = values.get(k) or "-"
            pdf.set_fill_color(*((246, 240, 241) if i % 2 == 0 else (255, 255, 255)))
            pdf.set_font("Noto", "B", 9.5)
            # row height from the taller of the two cells
            pdf.set_font("Noto", "", 10)
            n_val = len(pdf.multi_cell(W - lw, 6, v, dry_run=True, output="LINES"))
            pdf.set_font("Noto", "B", 9.5)
            n_lab = len(pdf.multi_cell(lw, 6, _label(k, labels), dry_run=True, output="LINES"))
            h = 5.6 * max(n_val, n_lab) + 3
            if pdf.get_y() + h > pdf.h - 18:
                pdf.add_page()
            y = pdf.get_y()
            pdf.rect(pdf.l_margin, y, W, h, style="FD")
            pdf.set_xy(pdf.l_margin + 1.5, y + 1.5)
            pdf.multi_cell(lw - 3, 6, _label(k, labels), new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.set_font("Noto", "", 10)
            pdf.set_xy(pdf.l_margin + lw + 1.5, y + 1.5)
            pdf.multi_cell(W - lw - 3, 6, v, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_y(y + h)
        pdf.ln(5)

    pdf.set_auto_page_break(False)
    pdf.set_y(-14)
    pdf.set_font("Noto", "", 8)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 6, "Worker Onboarding Digitizer. Confidential (गोपनीय).", align="C")
    return bytes(pdf.output())
