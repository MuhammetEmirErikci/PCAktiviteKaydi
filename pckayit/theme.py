"""Cosmic Glass görsel tema: renkler, QSS ve çizilmiş arka plan / simge."""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient,
)
from PySide6.QtWidgets import QWidget

INK = "#f1eeff"
MUTED = "#a59fc6"
ACCENT = "#7b5cff"
ACCENT_2 = "#22d3ee"
DANGER = "#ff6b9d"
GOLD = "#ffd479"

CATEGORY_COLORS = {
    "apps": "#8be9ff",
    "sessions": "#b89bff",
    "windows": "#74f2ce",
    "usb": "#ffd479",
}

STYLESHEET = """
* { font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; }
QWidget { color: #f1eeff; font-size: 13px; }
QToolTip {
    background-color: #1a1338; color: #f1eeff; border: 1px solid rgba(255,255,255,0.18);
    padding: 6px 8px; border-radius: 8px;
}

/* ---- cam kartlar ---- */
QFrame#glassCard {
    background-color: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 20px;
}
QFrame#eventCard {
    background-color: rgba(255, 255, 255, 0.052);
    border: 1px solid rgba(255, 255, 255, 0.085);
    border-radius: 16px;
}
QFrame#eventCard:hover {
    background-color: rgba(255, 255, 255, 0.085);
    border: 1px solid rgba(160, 140, 255, 0.38);
}
QFrame#statusPill {
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.13);
    border-radius: 16px;
}
QLabel#appTitle { font-size: 25px; font-weight: 700; color: #ffffff; letter-spacing: 0.2px; }
QLabel#appOwner { font-size: 12px; color: #b3acd6; }
QLabel#sectionLabel { font-size: 12px; color: #a59fc6; font-weight: 600; }
QLabel#countLabel { font-size: 12px; color: #b3acd6; font-weight: 600; }
QLabel#emptyTitle { font-size: 16px; font-weight: 600; color: #e9e5ff; }
QLabel#emptyText { font-size: 12.5px; color: #9d96bf; }

/* ---- düğmeler ---- */
QPushButton {
    border: none; outline: none;
}
QPushButton#primaryButton {
    color: #ffffff; font-size: 13.5px; font-weight: 700; padding: 11px 22px; border-radius: 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7b5cff, stop:1 #3fb7ff);
}
QPushButton#primaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8f74ff, stop:1 #58c6ff);
}
QPushButton#primaryButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6947f0, stop:1 #2ea3ec);
}
QPushButton#stopButton {
    color: #ffffff; font-size: 13.5px; font-weight: 700; padding: 11px 22px; border-radius: 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff5c8a, stop:1 #b84dff);
}
QPushButton#stopButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff739b, stop:1 #c766ff);
}
QPushButton#stopButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e84a79, stop:1 #a53bec);
}
QPushButton#glassButton {
    color: #ece8ff; font-size: 13px; font-weight: 600; padding: 10px 16px; border-radius: 12px;
    background-color: rgba(255, 255, 255, 0.075);
    border: 1px solid rgba(255, 255, 255, 0.14);
}
QPushButton#glassButton:hover {
    background-color: rgba(255, 255, 255, 0.13);
    border: 1px solid rgba(160, 140, 255, 0.45);
}
QPushButton#glassButton:pressed { background-color: rgba(255, 255, 255, 0.18); }
QPushButton#glassButton:disabled { color: #7f7a9e; background-color: rgba(255,255,255,0.03); }

QPushButton#filterPill {
    color: #c4bfe2; font-size: 12.5px; font-weight: 600; padding: 8px 18px; border-radius: 17px;
    background-color: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.11);
}
QPushButton#filterPill:hover {
    background-color: rgba(255, 255, 255, 0.10);
    color: #ffffff;
}
QPushButton#filterPill:checked {
    color: #ffffff;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(123, 92, 255, 0.95), stop:1 rgba(34, 211, 238, 0.75));
    border: 1px solid rgba(200, 190, 255, 0.55);
}
QPushButton#loadMoreButton {
    color: #cfc9f0; font-size: 12.5px; font-weight: 600; padding: 10px 20px; border-radius: 14px;
    background-color: rgba(255, 255, 255, 0.05);
    border: 1px dashed rgba(255, 255, 255, 0.20);
}
QPushButton#loadMoreButton:hover {
    background-color: rgba(255, 255, 255, 0.10);
    border: 1px dashed rgba(160, 140, 255, 0.6);
}

/* ---- tarih seçiciler ---- */
QDateEdit {
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
    padding: 7px 10px;
    color: #f1eeff;
    font-size: 12.5px;
    min-width: 108px;
    selection-background-color: #7b5cff;
}
QDateEdit:hover { border: 1px solid rgba(160, 140, 255, 0.5); }
QDateEdit::drop-down { border: none; width: 22px; }
QDateEdit::down-arrow {
    image: url({{CHEVRON}});
    width: 12px; height: 12px;
}
QCalendarWidget QWidget { background-color: #171033; color: #ece8ff; }
QCalendarWidget QAbstractItemView {
    background-color: #171033; color: #ece8ff; selection-background-color: #7b5cff;
    selection-color: #ffffff; outline: none;
}
QCalendarWidget QToolButton { color: #ece8ff; background: transparent; font-weight: 600; }
QCalendarWidget QSpinBox { background: #221a47; color: #fff; border: 1px solid #3b3170; }

/* ---- kaydırma çubuğu ---- */
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px 0; }
QScrollBar::handle:vertical {
    background: rgba(170, 160, 230, 0.30); border-radius: 5px; min-height: 36px;
}
QScrollBar::handle:vertical:hover { background: rgba(180, 170, 255, 0.55); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

/* ---- diyaloglar ---- */
QDialog { background-color: #120c2b; }
QDialog QLabel { color: #ece8ff; font-size: 13px; }
QLabel#dialogTitle { font-size: 18px; font-weight: 700; color: #ffffff; }
QLabel#dialogMuted { font-size: 12px; color: #a59fc6; }
QFrame#infoBox {
    background-color: rgba(123, 92, 255, 0.12);
    border: 1px solid rgba(160, 140, 255, 0.28);
    border-radius: 14px;
}
QCheckBox { color: #ece8ff; font-size: 13px; spacing: 10px; }
QCheckBox::indicator {
    width: 18px; height: 18px; border-radius: 6px;
    border: 1px solid rgba(255, 255, 255, 0.30);
    background-color: rgba(255, 255, 255, 0.06);
}
QCheckBox::indicator:hover { border: 1px solid rgba(160, 140, 255, 0.8); }
QCheckBox::indicator:checked {
    border: 1px solid #b9a3ff;
    image: url({{CHECK}});
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7b5cff, stop:1 #22d3ee);
}
QCheckBox::indicator:disabled { border: 1px solid rgba(255,255,255,0.12); background-color: rgba(255,255,255,0.02); }

QMessageBox { background-color: #151030; }
QMessageBox QLabel { color: #f1eeff; font-size: 13px; }
QMessageBox QPushButton {
    color: #ffffff; font-size: 12.5px; font-weight: 600; padding: 8px 18px; border-radius: 10px;
    background-color: rgba(123, 92, 255, 0.85); border: 1px solid rgba(190, 175, 255, 0.4);
    min-width: 76px;
}
QMessageBox QPushButton:hover { background-color: rgba(143, 116, 255, 0.95); }

QMenu {
    background-color: #171033; color: #ece8ff; border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px; padding: 6px;
}
QMenu::item { padding: 8px 22px 8px 14px; border-radius: 8px; }
QMenu::item:selected { background-color: rgba(123, 92, 255, 0.55); }
QMenu::separator { height: 1px; background: rgba(255, 255, 255, 0.10); margin: 5px 8px; }
"""


def _find_asset(name: str) -> Path | None:
    """Simge dosyasını hem kaynak ağacında hem PyInstaller EXE içinde bulur."""
    bases: list[Path] = []
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        bases.extend([Path(bundle) / "assets", Path(bundle) / "pckayit" / "assets"])
    here = Path(__file__).resolve().parent
    bases.extend([here.parent / "assets", here / "assets"])
    for base in bases:
        candidate = base / name
        if candidate.is_file():
            return candidate
    return None


def build_stylesheet() -> str:
    assets = Path(__file__).resolve().parent / "assets"
    chevron = (assets / "chevron-down.svg").as_posix()
    check = (assets / "check.svg").as_posix()
    return STYLESHEET.replace("{{CHEVRON}}", chevron).replace("{{CHECK}}", check)


def _rounded_pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    return pm


def make_app_icon(size: int = 128) -> QIcon:
    """Uygulama simgesi: assets/app.ico (koyu cam zemin üzerinde parlak halka ve kayıt noktası)."""
    icon_path = _find_asset("app.ico")
    if icon_path is not None:
        return QIcon(str(icon_path))
    return QIcon(_drawn_app_icon(size))


def _drawn_app_icon(size: int = 128) -> QPixmap:
    """Yedek çizim: app.ico bulunamazsa kullanılan mor-turkuaz cam kare."""
    pm = _rounded_pixmap(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(2, 2, size - 4, size - 4)
    radius = size * 0.27
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#7b5cff"))
    grad.setColorAt(1.0, QColor("#22d3ee"))
    p.fillPath(path, QBrush(grad))

    # iç parlama
    glow = QRadialGradient(QPointF(size * 0.3, size * 0.22), size * 0.7)
    glow.setColorAt(0.0, QColor(255, 255, 255, 95))
    glow.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(path, QBrush(glow))

    # nabız / etkinlik çizgisi
    pen = QPen(QColor(255, 255, 255, 240), max(2.0, size * 0.075))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    pts = [0.20, 0.54, 0.35, 0.54, 0.43, 0.30, 0.54, 0.74, 0.63, 0.50, 0.70, 0.50, 0.80, 0.50]
    coords = [(pt, 0.52) for pt in pts]
    coords[2] = (0.35, 0.52)
    coords[5] = (0.54, 0.74)
    coords[6] = (0.63, 0.50)
    # küçük yuvarlak nokta (saat hissi)
    dot_pen = QPen(QColor(255, 255, 255, 200), max(1.5, size * 0.05))
    p.drawEllipse(QPointF(size * 0.5, size * 0.5), size * 0.255, size * 0.255)
    p.drawLine(QPointF(size * 0.5, size * 0.5), QPointF(size * 0.5, size * 0.33))
    p.drawLine(QPointF(size * 0.5, size * 0.5), QPointF(size * 0.63, size * 0.56))
    p.end()
    return pm


def make_tray_icon(size: int = 64) -> QIcon:
    """Sistem tepsisi simgesi: pencereyle aynı .ico dosyası."""
    icon_path = _find_asset("app.ico")
    if icon_path is not None:
        return QIcon(str(icon_path))
    return QIcon(_drawn_app_icon(size))


class CosmicBackground(QWidget):
    """Koyu uzay arka planı: gradyan, yumuşak ışık lekeleri ve hafif parıldayan yıldızlar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._phase = 0.0
        self._rng = random.Random(42)
        self._stars = [
            (
                self._rng.random(),
                self._rng.random(),
                self._rng.uniform(0.6, 1.7),
                self._rng.uniform(0.20, 0.75),
                self._rng.uniform(0.0, math.tau),
            )
            for _ in range(90)
        ]
        self._timer = QTimer(self)
        self._timer.setInterval(70)
        self._timer.timeout.connect(self._tick)

    def start_animation(self) -> None:
        self._timer.start()

    def stop_animation(self) -> None:
        self._timer.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.start_animation()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.stop_animation()

    def _tick(self) -> None:
        self._phase += 0.035
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()

        base = QLinearGradient(0, 0, w * 0.35, h)
        base.setColorAt(0.0, QColor("#080614"))
        base.setColorAt(0.45, QColor("#110a2a"))
        base.setColorAt(1.0, QColor("#070512"))
        p.fillRect(self.rect(), base)

        # yumuşak hareket eden ışık lekeleri
        dx = math.sin(self._phase * 0.6) * w * 0.02
        dy = math.cos(self._phase * 0.5) * h * 0.02

        g1 = QRadialGradient(QPointF(w * 0.14 + dx, h * 0.06 + dy), max(w, h) * 0.48)
        g1.setColorAt(0.0, QColor(123, 92, 255, 95))
        g1.setColorAt(0.55, QColor(123, 92, 255, 22))
        g1.setColorAt(1.0, QColor(123, 92, 255, 0))
        p.fillRect(self.rect(), g1)

        g2 = QRadialGradient(QPointF(w * 0.92 - dx, h * 0.28 + dy), max(w, h) * 0.42)
        g2.setColorAt(0.0, QColor(34, 211, 238, 58))
        g2.setColorAt(0.55, QColor(34, 211, 238, 14))
        g2.setColorAt(1.0, QColor(34, 211, 238, 0))
        p.fillRect(self.rect(), g2)

        g3 = QRadialGradient(QPointF(w * 0.58 + dx * 2, h * 1.02 - dy), max(w, h) * 0.5)
        g3.setColorAt(0.0, QColor(216, 76, 255, 46))
        g3.setColorAt(0.6, QColor(216, 76, 255, 10))
        g3.setColorAt(1.0, QColor(216, 76, 255, 0))
        p.fillRect(self.rect(), g3)

        # yıldızlar
        p.setPen(Qt.PenStyle.NoPen)
        for rx, ry, r, alpha, phase in self._stars:
            twinkle = 0.55 + 0.45 * math.sin(self._phase * 1.1 + phase)
            a = int(255 * alpha * twinkle)
            if a <= 2:
                continue
            p.setBrush(QColor(220, 225, 255, a))
            p.drawEllipse(QPointF(rx * w, ry * h), r, r)
        p.end()
