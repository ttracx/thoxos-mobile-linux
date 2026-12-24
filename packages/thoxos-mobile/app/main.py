#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""ThoxMind. The phone keeps one conversation in memory for this session."""
from pathlib import Path
import sys
from threading import Thread

from PySide6.QtCore import QObject, Property, Signal, Slot, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow  # Register window types before loading QML.
from PySide6.QtQuickControls2 import QQuickStyle

from local_ai import LocalAI, LocalAIError


ROOT = Path(__file__).resolve().parent
SYSTEM = ("You are a concise on-device assistant. Use only the facts the user provides "
          "when drafting or editing. Return just the requested text. "
          "Preserve names and times unless asked to change them. "
          "You cannot access files, apps or devices, or send messages.")


class Session(QObject):
    changed = Signal()
    delivered = Signal()
    _finished = Signal(str, str)

    def __init__(self, client):
        super().__init__()
        self.client = client
        self._model = ""
        self._error = ""
        self._busy = False
        self._pending = ""
        self._turns = []
        self._finished.connect(self.finish, Qt.ConnectionType.QueuedConnection)

    @Property(str, notify=changed)
    def modelName(self):
        return self._model

    @Property(str, notify=changed)
    def errorText(self):
        return self._error

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(str, notify=changed)
    def pending(self):
        return self._pending

    @Property("QVariantList", notify=changed)
    def turns(self):
        return self._turns

    def _start(self, operation):
        self._busy = True
        self._error = ""
        self.changed.emit()

        def work():
            try:
                result, error = operation(), ""
            except LocalAIError as exc:
                result, error = "", str(exc)
            except Exception:
                result, error = "", "Local AI could not complete the request. Check the service."
            try:
                self._finished.emit(result, error)
            except RuntimeError:
                pass  # The window was closed while the local call was in flight.

        Thread(target=work, daemon=True).start()

    @Slot(str, str)
    def finish(self, result, error):
        sent = bool(self._pending)
        self._busy = False
        self._error = error
        if error:
            self._model = ""
        elif sent:
            self._turns += [{"role": "user", "content": self._pending},
                            {"role": "assistant", "content": result}]
        else:
            self._model = result
        self._pending = ""
        self.changed.emit()
        if sent and not error:
            self.delivered.emit()

    @Slot()
    def check(self):
        if not self.busy:
            self._model = ""
            self._start(self.client.probe)

    @Slot(str)
    def send(self, draft):
        text = draft.strip()
        if self.busy or not self._model or not text:
            return
        if len(draft) > 3000:
            self._error = "Please shorten the message to 3,000 characters."
            self.changed.emit()
            return
        self._pending = text
        model = self._model
        messages = [{"role": "system", "content": SYSTEM}, *self._turns[-8:],
                    {"role": "user", "content": text}]
        self._start(lambda: self.client.chat(model, messages))

    @Slot()
    def clear(self):
        if not self.busy:
            self._turns = []
            if self._model:
                self._error = ""
            self.changed.emit()


def load(session):
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"session": session})
    engine.load(QUrl.fromLocalFile(str(ROOT / "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("Unable to load ThoxMind")
    return engine


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("ThoxMind")
    app.setDesktopFileName("ai.thox.ThoxMind")
    app.setOrganizationDomain("thox.ai")
    app.setWindowIcon(QIcon(str(ROOT / "thoxos.svg")))
    QQuickStyle.setStyle("Basic")
    session = Session(LocalAI())
    engine = load(session)
    session.check()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
