"""Zaman çizelgesi kartı ve yardımcı arayüz parçaları."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPointF, QRectF, Qt, QPropertyAnimation, QSequentialAnimationGroup, QPauseAnimation
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget,
)

from .eventmeta import EVENT_TYPES, meta_for
from .report import AYLAR, format_duration

KISA_AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def _ts(ts: str) -> datetime:
    try:
        return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return datetime.fromtimestamp(0)


def _shorten(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class EventCard(QFrame):
    """Tek bir zaman çizelgesi kaydı. Belirerek ve yumuşakça açılarak gelir."""

    def __init__(self, event: dict, animate: bool = True, delay_ms: int = 0, parent=None):
        super().__init__(parent)
        self.event_data = event
        self.setObjectName("eventCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        meta = meta_for(event.get("type", ""))
        color = QColor(meta["color"])
        dt = _ts(event.get("ts", ""))
        full_detail = (event.get("detail") or "").strip()

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(14)

        # --- saat + tarih
        time_col = QVBoxLayout()
        time_col.setSpacing(1)
        time_col.setContentsMargins(0, 0, 0, 0)
        lbl_time = QLabel(dt.strftime("%H:%M:%S"))
        lbl_time.setStyleSheet("font-size: 14px; font-weight: 700; color: #f6f3ff;")
        lbl_time.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        lbl_date = QLabel(f"{dt.day} {KISA_AYLAR[dt.month - 1]} {dt.year}")
        lbl_date.setStyleSheet("font-size: 10.5px; color: #928cba;")
        time_col.addWidget(lbl_time)
        time_col.addWidget(lbl_date)
        time_wrap = QWidget()
        time_wrap.setLayout(time_col)
        time_wrap.setFixedWidth(82)
        root.addWidget(time_wrap)

        # --- renkli ince çizgi
        bar = QFrame()
        bar.setFixedWidth(3)
        bar.setStyleSheet(
            f"background-color: rgba({color.red()}, {color.green()}, {color.blue()}, 210);"
            "border-radius: 1px; border: none;"
        )
        bar.setFixedHeight(40)
        root.addWidget(bar)

        # --- simge rozeti
        badge = QLabel(meta["icon"])
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(42, 42)
        badge.setStyleSheet(
            f"background-color: rgba({color.red()}, {color.green()}, {color.blue()}, 38);"
            f"border: 1px solid rgba({color.red()}, {color.green()}, {color.blue()}, 105);"
            "border-radius: 13px; font-size: 19px;"
        )
        root.addWidget(badge)

        # --- başlık + detay
        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        text_col.setContentsMargins(0, 0, 0, 0)
        title_text = event.get("title") or ""
        lbl_title = QLabel(_shorten(title_text, 64))
        lbl_title.setStyleSheet("font-size: 13.5px; font-weight: 600; color: #f4f1ff;")
        lbl_title.setToolTip(title_text)
        lbl_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lbl_title.setMinimumWidth(60)
        detail_text = full_detail.replace("\n", " • ") if full_detail else ""
        lbl_detail = QLabel(_shorten(detail_text, 92) if detail_text else "—")
        lbl_detail.setStyleSheet(
            f"font-size: 11.5px; color: {'#a9a3c9' if detail_text else '#6f6a93'};"
        )
        lbl_detail.setToolTip(detail_text)
        lbl_detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lbl_detail.setMinimumWidth(60)
        text_col.addWidget(lbl_title)
        text_col.addWidget(lbl_detail)
        text_wrap = QWidget()
        text_wrap.setLayout(text_col)
        text_wrap.setMinimumWidth(80)
        text_wrap.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        root.addWidget(text_wrap, 1)

        # --- sağ: tür etiketi + uygulama adı
        right_col = QVBoxLayout()
        right_col.setSpacing(3)
        right_col.setContentsMargins(0, 0, 0, 0)
        lbl_type = QLabel(meta["label"])
        lbl_type.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_type.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {meta['color']};"
        )
        app_name = event.get("app_name") or ""
        lbl_app = QLabel(_shorten(app_name, 22) if app_name else "")
        lbl_app.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_app.setStyleSheet("font-size: 10.5px; color: #928cba;")
        right_col.addWidget(lbl_type)
        right_col.addWidget(lbl_app)
        right_wrap = QWidget()
        right_wrap.setLayout(right_col)
        right_wrap.setFixedWidth(130)
        right_wrap.setToolTip(app_name)
        root.addWidget(right_wrap)

        # erişilebilirlik
        self.setToolTip(
            f"{dt.strftime('%d.%m.%Y %H:%M:%S')} • {meta['label']}\n{title_text}\n{full_detail}"
        )

        self._group = None
        if animate:
            self.setMaximumHeight(0)
            self._animate_in(delay_ms)

    def _animate_in(self, delay_ms: int) -> None:
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(0.0)
        self.setGraphicsEffect(effect)

        fade = QPropertyAnimation(effect, b"opacity", self)
        fade.setDuration(430)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        grow = QPropertyAnimation(self, b"maximumHeight", self)
        grow.setDuration(320)
        grow.setStartValue(0)
        # Nihai yükseklik: yerleşimden önce hesaplanan boyut.
        target = max(64, self.sizeHint().height())
        grow.setEndValue(target + 2)
        grow.setEasingCurve(QEasingCurve.Type.OutCubic)

        inner = QParallelAnimationGroup(self)
        inner.addAnimation(fade)
        inner.addAnimation(grow)

        if delay_ms > 0:
            group = QSequentialAnimationGroup(self)
            pause = QPauseAnimation(delay_ms, self)
            group.addAnimation(pause)
            group.addAnimation(inner)
            self._group = group
            group.finished.connect(self._finish_animation)
            group.start()
        else:
            self._group = inner
            inner.finished.connect(self._finish_animation)
            inner.start()

    def _finish_animation(self) -> None:
        self.setMaximumHeight(16777215)
