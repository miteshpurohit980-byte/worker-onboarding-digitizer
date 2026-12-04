"""Writes validator_vectors.json by running the legacy Python validators. All values are invented.
Run from the repository root: python php/tests/fixtures/generate_vectors.py   (needs python-stdnum)"""
import json
import random
import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "legacy-python"))
from stdnum import verhoeff  # noqa: E402
from core import validators as V  # noqa: E402
from core.employment import effective_remark  # noqa: E402

r = random.Random(7)


def digits(n):
    return "".join(r.choice("0123456789") for _ in range(n))


def noisy(alphabet, lo, hi):
    return "".join(r.choice(alphabet) for _ in range(r.randint(lo, hi)))


good = ["23456789012" + verhoeff.calc_check_digit("23456789012")]
for _ in range(150):
    base = digits(11)
    good.append(base + verhoeff.calc_check_digit(base))
palindrome = next(h + h[::-1] for h in (str(n) for n in range(234500, 999999)) if verhoeff.is_valid(h + h[::-1]))
aadhaar = good + [g[:-1] + str((int(g[-1]) + 1) % 10) for g in good[:40]] + [digits(12) for _ in range(80)] + [
    "", " ", palindrome, good[0][:4] + " " + good[0][4:8] + " " + good[0][8:], good[0] + "1", good[0][:11],
    "1234567890123456", "1234 5678 9012 3456", "O" + good[0][1:], "l23456789012", "SBZ|Io" + digits(6),
    "abc", good[0][:4] + "-" + good[0][4:], "२३४५६७८९०१२३",
]
for first in "01":
    for _ in range(30):
        base = first + digits(10)
        aadhaar.append(base + verhoeff.calc_check_digit(base))

pan = ["ABCPE1234F", "abcpe1234f", " ABCPE 1234 F ", "ABCP12345F", "ABCPE0000F", "ABCPE1234", "ABCPE1234FF",
       "1BCPE1234F", "ABCPE12E4F", "", "ABCPE\n1234F", "AB-PE1234F", "ÀBCPE1234F"]
pan += ["ABC%sE1234F" % c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
pan += [noisy("ABCPHFTGLJ", 5, 5) + noisy("0123456789", 4, 4) + noisy("ABCXZ", 1, 1) for _ in range(60)]

ifsc = ["HDFC0001234", "hdfc0001234", "HDFC 000 1234", "HDFC1001234", "HDFC000123", "HDFC00012345", "HD1C0001234",
        "SBIN0ABC123", "", "HDFCO001234", "HDFC0-01234"]

account = ["1234567890123", "123456789", "12345678", "123456789012345678", "1234567890123456789", "12-34 56789",
           "abc", "", "१२३४५६७८९"]

mobile = ["9876543210", "98765 4321O", "5876543210", "+919876543210", "919876543210", "91 98765-43210",
          "09876543210", "6000000000", "987654321", "98765432101", "", "abc", "9198765432", "+91 5876543210",
          "98765abc43210", "9८७६५४३२१०"]
mobile += [noisy("0123456789 +-OIlSBZ", 8, 15) for _ in range(150)]

number = ["15000", "15,000", "Rs. 15000/-", "15,000.50", "", "none", "O", "१५"]

dates = ["1-2-1990", "12.08.2004", "31/02/2000", "29/02/2000", "29/02/1900", "29/02/2001", "01/01/29", "01/01/30",
         "01/01/00", "1/1/99", "01022000", " 01022000 ", "0102200", "010220000", "32/01/2000", "00/01/2000",
         "01/13/2000", "01/00/2000", "01/01/0000", "01/01/0001", "DOB: 05/06/1985 male", "5 6 1985",
         "O1/O2/199O", "l5/S/I98B", "01/01/20000", "01/01/200", "001/02/2000", "2000-01-02", "", "  ", " abc ",
         "०१/०२/१९९०", "01/01/1990abc", "01/01/90 and 02/02/91",
         "12/08/2004\n", "  31/02/2000  ", "1//1//2000", "01 02 2000"]
dates += [noisy("0123456789/-. ", 4, 12) for _ in range(300)]
dates += ["%d/%d/%d" % (r.randint(0, 33), r.randint(0, 14), r.choice([r.randint(0, 99), r.randint(1900, 2100)]))
          for _ in range(200)]

aadhaar += ["".join(chr(0xff10 + int(c)) for c in good[0])]
dates += ["０１/０２/１９９０", "01/01/0050", "01/01/0150"]

name = ["Ramesh Kumar", "  Ramesh   Kumar ", "A", "Al", "R2 Kumar", "", "  ", "रमेश",
        "Ramesh\tKumar\n", "Kumar ५"]

TODAY = date(2026, 1, 1)
CASES = {"aadhaar": aadhaar, "pan": pan, "ifsc": ifsc, "account": account, "mobile": mobile,
         "number": number, "date": dates, "name": name}
out = {k: [[v, *V.VALIDATORS[k](v)] for v in vals] for k, vals in CASES.items()}
ages = ["01/01/2008", "02/01/2008", "31/12/2007", "01/01/2010", "29/02/2008", "bad", ""]
out["age"] = {"today": TODAY.isoformat(), "cases": [[v, V.age_years(v, today=TODAY)] for v in ages]}
out["remark"] = {"today": TODAY.isoformat(), "cases": [
    [rm, end, effective_remark(rm, end, TODAY)]
    for rm in ("Working", "On Leave", "Left", "junk", "") for end in ("", "31/12/2025", "01/01/2026", "02/01/2026")]}

dest = Path(__file__).with_name("validator_vectors.json")
dest.write_text(json.dumps(out, indent=1, ensure_ascii=True), encoding="utf-8")
print(dest, {k: len(v) for k, v in out.items() if isinstance(v, list)})
