# SPDX-License-Identifier: MIT
"""Run the actual Qt window offscreen. No network or model needed."""
import os
from pathlib import Path
import sys
import time
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtTest import QTest
from main import QGuiApplication, QQuickStyle, Session, LocalAIError, load


def wait_for(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("Qt state did not settle")
        QTest.qWait(10)
    QTest.qWait(45)


class Offline:
    def __init__(self):
        self.available = False
        self.failed = True
        self.calls = []

    def probe(self):
        if not self.available:
            raise LocalAIError("Install a local model.")
        return "OfflineFixture"

    def chat(self, model, messages):
        self.calls.append(messages)
        if self.failed:
            raise LocalAIError("Service stopped.")
        return "A plain <b>text</b> reply."


class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        QQuickStyle.setStyle("Basic")

    def setUp(self):
        self.ai = Offline()
        self.session = Session(self.ai)
        self.engine = load(self.session)
        self.win = self.engine.rootObjects()[0]
        self.win.show()
        self.session.check()
        wait_for(lambda: not self.session.busy)

    def tearDown(self):
        self.win.close()
        self.engine.deleteLater()
        QTest.qWait(30)

    def item(self, name):
        item = self.win.findChild(QObject, name)
        if item is None:
            def walk(parent):
                if parent.objectName() == name:
                    return parent
                for child in parent.childItems():
                    found = walk(child)
                    if found is not None:
                        return found
            item = walk(self.win.contentItem())
        self.assertIsNotNone(item, name)
        return item

    def click(self, name):
        item = self.item(name)
        self.assertTrue(item.isVisible() and item.isEnabled(), name)
        p = item.mapToScene(QPointF(item.width()/2, item.height()/2))
        self.assertTrue(0 <= p.y() < self.win.height() and 0 <= p.x() < self.win.width())
        QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, p.toPoint())
        QTest.qWait(45)

    def test_viewports(self):
        for width, height in ((320, 520), (360, 740), (390, 820), (412, 870), (720, 330), (320, 280)):
            self.win.resize(width, height)
            QTest.qWait(60)
            for name in ("send", "retry", "draft", "status"):
                item = self.item(name)
                top = item.mapToScene(QPointF(0, 0))
                corner = item.mapToScene(QPointF(item.width(), item.height()))
                self.assertGreaterEqual(min(top.x(), top.y()), -1)
                self.assertLessEqual(corner.x(), width + 1)
                self.assertLessEqual(corner.y(), height + 1)
            self.assertFalse(self.win.grabWindow().isNull())

    def test_error_retry_success_clear(self):
        self.assertFalse(self.item("send").isEnabled())
        self.click("starter0")
        draft = self.item("draft")
        self.assertIn("checklist", draft.property("text"))
        self.assertEqual(self.ai.calls, [])
        draft.setProperty("text", "Do not lose this draft.")
        self.ai.available = True
        self.click("retry")
        wait_for(lambda: bool(self.session.modelName))
        self.click("send")
        wait_for(lambda: bool(self.session.errorText))
        self.assertEqual(draft.property("text"), "Do not lose this draft.")
        self.assertFalse(self.session.turns)
        self.ai.failed = False
        self.click("retry")
        wait_for(lambda: bool(self.session.modelName))
        self.click("send")
        wait_for(lambda: len(self.session.turns) == 2)
        self.assertEqual(draft.property("text"), "")
        self.assertEqual(self.session.turns[-1]["content"], "A plain <b>text</b> reply.")
        draft.setProperty("text", "Next draft")
        self.click("clear")
        self.assertEqual(len(self.session.turns), 2)
        self.click("acceptClear")
        self.assertFalse(self.session.turns)
        self.assertEqual(draft.property("text"), "Next draft")

    def test_context_and_reentrancy(self):
        self.ai.available, self.ai.failed = True, False
        self.session.check()
        wait_for(lambda: bool(self.session.modelName))
        for i in range(6):
            self.session.send(str(i))
            self.session.send("duplicate")
            wait_for(lambda: not self.session.busy)
        self.assertEqual(len(self.ai.calls), 6)
        self.assertEqual(len(self.ai.calls[-1]), 10)
        self.assertEqual(self.ai.calls[-1][1]["content"], "1")
        self.session.send("X"*3001)
        self.assertEqual(len(self.ai.calls), 6)


if __name__ == "__main__":
    unittest.main()
