from streamlit.testing.v1 import AppTest
import sys
for f in ["app.py","pages/1_Review.py","pages/2_Workers.py","pages/3_Accuracy.py"]:
    at=AppTest.from_file(str(__import__("pathlib").Path(__file__).resolve().parent.parent / f),default_timeout=60).run()
    print(f, "exceptions:",[e.value for e in at.exception])
