"""PC Aktivite Kaydı — giriş noktası.

Kullanım:
    pythonw app.py              (normal, tepside arka planda çalışır)
    pythonw app.py --minimized  (açılışta doğrudan tepsiye küçülür)
"""

from __future__ import annotations

import argparse
import ctypes
import sys
from pathlib import Path

# Proje kökü her zaman içe aktarma yolunda olsun (çift tıkla çalıştırma dahil).
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pckayit import APP_ID, APP_NAME, OWNER, VERSION  # noqa: E402
from pckayit.main_window import MainWindow  # noqa: E402
from pckayit.paths import IS_WINDOWS, load_settings  # noqa: E402
from pckayit.storage import EventStore  # noqa: E402
from pckayit.theme import build_stylesheet, make_app_icon  # noqa: E402


def _pick_font() -> QFont:
    families = set(QFontDatabase.families())
    for name in ("Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"):
        if name in families:
            font = QFont(name, 10)
            font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            return font
    return QFont("Sans Serif", 10)


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--minimized", action="store_true", help="Tepsiye küçültülmüş başla")
    args, _unknown = parser.parse_known_args()

    if IS_WINDOWS:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(OWNER)
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(_pick_font())
    app.setStyleSheet(build_stylesheet())
    app.setWindowIcon(make_app_icon())

    store = EventStore()
    window = MainWindow(store, start_minimized=args.minimized)
    if not (args.minimized and window.tray_available):
        window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
