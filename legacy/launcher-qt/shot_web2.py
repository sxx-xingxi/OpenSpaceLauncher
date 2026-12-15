import sys, os
from PySide6.QtCore import QUrl, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

src, out, page = sys.argv[1], sys.argv[2], sys.argv[3]
app = QApplication(sys.argv)
v = QWebEngineView(); v.resize(980, 620)
v.load(QUrl.fromLocalFile(os.path.abspath(src)))

def step1():
    v.page().runJavaScript("document.querySelector('button[data-page=\"%s\"]').click()" % page)

def step2():
    v.grab().save(out); print("saved", out); app.quit()

QTimer.singleShot(2200, step1)
QTimer.singleShot(3000, step2)
v.show(); app.exec()
