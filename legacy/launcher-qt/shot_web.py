import sys, os
from PySide6.QtCore import QUrl, QTimer, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

src = sys.argv[1]; out = sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 980
h = int(sys.argv[4]) if len(sys.argv) > 4 else 620

app = QApplication(sys.argv)
v = QWebEngineView()
v.resize(w, h)
v.load(QUrl.fromLocalFile(os.path.abspath(src)))

def grab():
    v.grab().save(out)
    print("saved", out, v.grab().size().toTuple())
    app.quit()

QTimer.singleShot(2500, grab)
v.show()
app.exec()
