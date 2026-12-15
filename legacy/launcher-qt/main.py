# -*- coding: utf-8 -*-
"""OSL 启动器 · Qt(QML) 版原型。

只做壳与启动页，后端全部是占位值；真正的接口在 Api 里逐步接。
用法：
    python main.py            正常启动
    python main.py --selftest 离屏加载一遍 QML，只验证语法与绑定错误
"""
import os
import sys

from PySide6.QtCore import QObject, Property, QUrl, Qt, QTimer, Slot, Signal
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QApplication

BASE = os.path.dirname(os.path.abspath(__file__))
QML_PATH = os.path.join(BASE, "qml", "Main.qml")


class Api(QObject):
    """界面能调到的后端动作。现在只有窗口控制，后面接服务端/账号/道具。"""

    clockChanged = Signal()

    def __init__(self, view):
        super().__init__()
        self._view = view

    @Slot(int, int)
    def moveBy(self, dx, dy):
        p = self._view.position()
        self._view.setPosition(p.x() + dx, p.y() + dy)

    @Slot()
    def minimize(self):
        self._view.showMinimized()

    @Slot()
    def closeWindow(self):
        self._view.close()

    @Property(str, constant=True)
    def version(self):
        return "0.1.0 \u00b7 2026-12-06"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("OSL")

    view = QQuickView()
    view.setFlags(Qt.FramelessWindowHint | Qt.Window)
    view.setColor(Qt.transparent)
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    bridge = Api(view)                     # 必须留引用，否则 Python 侧被 GC，QML 里 api 变 null
    view.rootContext().setContextProperty("api", bridge)
    view.setSource(QUrl.fromLocalFile(QML_PATH))

    errs = list(view.errors())
    for e in errs:
        print("QML \u9519\u8bef:", e.toString())

    if "--shot" in sys.argv:
        out = sys.argv[sys.argv.index("--shot") + 1]
        at = 900
        if "--at" in sys.argv:
            at = int(sys.argv[sys.argv.index("--at") + 1])

        if "--sub" in sys.argv:
            sub = int(sys.argv[sys.argv.index("--sub") + 1])
            QTimer.singleShot(320, lambda: view.rootObject().setProperty("subIndex", sub))
        if "--page" in sys.argv:
            idx = int(sys.argv[sys.argv.index("--page") + 1])
            QTimer.singleShot(200, lambda: view.rootObject().setProperty("pageIndex", idx))

        view.show()
        view.setPosition(view.position().x() - 4000, view.position().y() - 4000)

        if "--busy" in sys.argv:
            from PySide6.QtCore import QMetaObject
            QTimer.singleShot(250, lambda: QMetaObject.invokeMethod(
                view.rootObject(), "startBusy"))

        def grab():
            img = view.grabWindow()
            print("grab", img.size().width(), "x", img.size().height(), "->",
                  out, "saved" if img.save(out, "PNG") else "FAILED")
            app.quit()

        QTimer.singleShot(at, grab)
        app.exec()
        return 0

    if "--selftest" in sys.argv:
        QTimer.singleShot(900, app.quit)
        app.exec()
        print("QML_OK" if not view.errors() else "QML_FAIL")
        return 0 if not view.errors() else 1

    view.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
