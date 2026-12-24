# SPDX-License-Identifier: MIT
"""Guest-only application smoke test for thoxos-qemu.py --session."""
import os
from pathlib import Path
import subprocess
import sys
import time


def verify(ok):
    if not ok:
        raise RuntimeError("guest validation failed")


def main():
    print("THOX_CHECK_ACCOUNT", flush=True)
    verify(os.getuid() >= 1000 and os.uname().machine == "aarch64")
    verify(subprocess.check_output(["id", "-un"]).strip() == b"thoxqa")
    for unit in ("omamobile-firstboot", "omamobile-ai"):
        subprocess.run(["systemctl", "is-active", "--quiet", unit], check=True)
    verify("firstboot.conf" not in os.listdir("/etc/omamobile"))
    home = Path.home()
    verify((home / ".config/omamobile/credential").read_text().strip() == "password")
    for name in ("lock-on-start", "credential-password"):
        verify((home / ".local/state/omarchy/toggles" / name).is_file())
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                      QML_IMPORT_PATH="/usr/lib/qt6/qml", QT_PLUGIN_PATH="/usr/lib/qt6/plugins")
    print("THOX_CHECK_UI", flush=True)
    package = Path("/usr/share/omamobile/thoxos/app")
    sys.path.insert(0, str(package))
    import main as installed
    verify(Path(installed.__file__).resolve() == package / "main.py")
    from main import QGuiApplication, QQuickStyle, Session, LocalAI, load
    from PySide6.QtCore import QObject, QMetaObject, Qt

    app = QGuiApplication(["thoxmind"])
    QQuickStyle.setStyle("Basic")
    session = Session(LocalAI())
    engine = load(session)
    window = engine.rootObjects()[0]
    print("THOX_CHECK_MODEL", flush=True)
    def wait_for_probe():
        end = time.monotonic() + 65
        while session.busy and time.monotonic() < end:
            app.processEvents()
            time.sleep(.05)
        verify(not session.busy)
        app.processEvents()

    session.check()
    wait_for_probe()
    if session.errorText:
        print("THOX_CHECK_RETRY", flush=True)
        retry = window.findChild(QObject, "retry")
        verify(retry is not None and retry.property("visible") and retry.property("enabled"))
        verify(QMetaObject.invokeMethod(retry, "click", Qt.DirectConnection))
        wait_for_probe()
    verify(not session.busy and session.modelName == "ThoxAssist-0.8B" and not session.errorText)
    for _ in range(5):
        app.processEvents()
        time.sleep(.08)
    verify(window.title() == "ThoxMind" and window.isVisible() and window.property("ready"))
    print("THOX_CHECK_FRAME", flush=True)
    frame = window.grabWindow()
    verify(not frame.isNull() and (frame.width(), frame.height()) == (390, 780))
    verify(len({frame.pixel(x, y) for x in range(0, 390, 6) for y in range(0, 780, 6)}) >= 8)


if __name__ == "__main__":
    main()
