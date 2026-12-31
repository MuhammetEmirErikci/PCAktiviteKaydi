"""Ana pencere: Cosmic Glass arayüz, zaman çizelgesi, filtreler ve raporlama."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDateEdit, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton, QScrollArea,
    QSizePolicy, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from . import APP_NAME, OWNER, autostart
from .dialogs import SettingsDialog
from .eventmeta import EVENT_TYPES
from .main_window_helpers import human_count
from .monitor import ActivityMonitor
from .paths import IS_WINDOWS, load_settings, save_settings
from .report import export_csv, export_html
from .theme import CosmicBackground, make_app_icon, make_tray_icon
from .widgets import EventCard

PAGE_SIZE = 120
MAX_LIVE_CARDS = 600

FILTERS = [
    ("all", "Tümü", None),
    ("apps", "Uygulamalar", ["apps"]),
    ("sessions", "Oturumlar", ["sessions"]),
    ("windows", "Pencereler", ["windows"]),
    ("usb", "USB", ["usb"]),
]


class MainWindow(QWidget):
    def __init__(self, store, start_minimized: bool = False):
        super().__init__()
        self.store = store
        self.settings = load_settings()
        self.monitor: ActivityMonitor | None = None
        self._filter_key = "all"
        self._loaded = 0
        self._cards: list[EventCard] = []
        self._load_more_btn: QPushButton | None = None
        self._empty_widget: QWidget | None = None
        self._quitting = False
        self._tray_hint_shown = False
        self._security_mode: bool | None = None

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(make_app_icon())
        self.resize(1160, 800)
        self.setMinimumSize(940, 640)
        self.setAcceptDrops(False)

        self._build_ui()
        self._setup_tray()
        self._set_recording_ui(False)
        self._rebuild_timeline()

        if self.settings.get("auto_record_on_launch", True):
            self.start_recording()

        if start_minimized and self.tray_available:
            QTimer.singleShot(0, self.hide)

    # ------------------------------------------------------------------ arayüz
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.bg = CosmicBackground(self)
        outer.addWidget(self.bg)

        root = QVBoxLayout(self.bg)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(16)

        # ---------------- üst başlık
        header = QHBoxLayout()
        header.setSpacing(14)

        badge = QLabel()
        badge.setPixmap(make_app_icon(112).pixmap(56, 56))
        badge.setFixedSize(56, 56)
        header.addWidget(badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_title = QLabel(APP_NAME)
        lbl_title.setObjectName("appTitle")
        lbl_owner = QLabel(f"{OWNER}  •  Kişisel, yerel ve tamamen çevrimdışı")
        lbl_owner.setObjectName("appOwner")
        title_col.addWidget(lbl_title)
        title_col.addWidget(lbl_owner)
        header.addLayout(title_col)
        header.addStretch(1)

        pill = QFrame()
        pill.setObjectName("statusPill")
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(14, 7, 16, 7)
        self.lbl_status = QLabel()
        self.lbl_status.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_status.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #e9e5ff;")
        pill_layout.addWidget(self.lbl_status)
        header.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)

        self.btn_toggle = QPushButton("▶  Kaydı Başlat")
        self.btn_toggle.setObjectName("primaryButton")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setMinimumWidth(168)
        self.btn_toggle.clicked.connect(self._toggle_recording)
        header.addWidget(self.btn_toggle, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        # ---------------- kontrol kartı
        card = QFrame()
        card.setObjectName("glassCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 14, 18, 14)
        card_layout.setSpacing(12)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        lbl_range = QLabel("Rapor aralığı")
        lbl_range.setObjectName("sectionLabel")
        row1.addWidget(lbl_range)

        today = QDate.currentDate()
        earliest = self.store.earliest_date()
        default_start = today
        if earliest:
            py_today = today.toPython()
            default_start = QDate(max(earliest, py_today - timedelta(days=30)))

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("dd.MM.yyyy")
        self.start_date.setDate(default_start)
        self.start_date.setToolTip("Rapor ve dışa aktarma için başlangıç tarihi")
        row1.addWidget(self.start_date)

        sep = QLabel("–")
        sep.setStyleSheet("color: #8d87b3; font-weight: 700;")
        row1.addWidget(sep)

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("dd.MM.yyyy")
        self.end_date.setDate(today)
        self.end_date.setToolTip("Rapor ve dışa aktarma için bitiş tarihi")
        row1.addWidget(self.end_date)

        row1.addStretch(1)

        self.btn_report = QPushButton("🧾  Rapor al")
        self.btn_report.setObjectName("glassButton")
        self.btn_report.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_report.setToolTip("Seçilen tarih aralığı için okunabilir HTML raporu oluştur")
        self.btn_report.clicked.connect(self._export_report)
        row1.addWidget(self.btn_report)

        self.btn_csv = QPushButton("📄  CSV indir")
        self.btn_csv.setObjectName("glassButton")
        self.btn_csv.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_csv.setToolTip("Seçilen tarih aralığındaki kayıtları CSV olarak dışa aktar")
        self.btn_csv.clicked.connect(self._export_csv)
        row1.addWidget(self.btn_csv)

        self.btn_settings = QPushButton("⚙  Ayarlar")
        self.btn_settings.setObjectName("glassButton")
        self.btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_settings.clicked.connect(self._open_settings)
        row1.addWidget(self.btn_settings)

        card_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        for key, label, _cats in FILTERS:
            btn = QPushButton(label)
            btn.setObjectName("filterPill")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self._on_filter_clicked(k))
            self.filter_group.addButton(btn)
            self.filter_buttons[key] = btn
            row2.addWidget(btn)
        self.filter_buttons["all"].setChecked(True)

        row2.addStretch(1)
        self.lbl_count = QLabel("0 olay")
        self.lbl_count.setObjectName("countLabel")
        row2.addWidget(self.lbl_count)
        card_layout.addLayout(row2)

        root.addWidget(card)

        # ---------------- zaman çizelgesi
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.viewport().setStyleSheet("background: transparent;")

        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 8, 10)
        self.list_layout.setSpacing(10)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

    # -------------------------------------------------------------------- tepsi
    def _setup_tray(self) -> None:
        self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray: QSystemTrayIcon | None = None
        if not self.tray_available:
            return
        self.tray = QSystemTrayIcon(make_tray_icon(), self)
        self.tray.setToolTip(f"{APP_NAME} — {OWNER}")
        menu = QMenu(self)
        act_show = menu.addAction("Pencereyi göster")
        act_show.triggered.connect(self._show_window)
        self.act_tray_toggle = menu.addAction("Kaydı durdur")
        self.act_tray_toggle.triggered.connect(self._toggle_recording)
        menu.addSeparator()
        act_quit = menu.addAction("Çıkış")
        act_quit.triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_window()

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------ kayıt kontrolü
    def _hidden_apps(self) -> list[str]:
        if self.settings.get("hide_own", True):
            return ["PCAktiviteKaydi.exe"]
        return []

    def _set_recording_ui(self, running: bool) -> None:
        if running:
            self.btn_toggle.setText("⏹  Kaydı Durdur")
            self.btn_toggle.setObjectName("stopButton")
            self.lbl_status.setText(
                "<span style='color:#7dffc4'>●</span>&nbsp; Kayıt devam ediyor"
            )
        else:
            self.btn_toggle.setText("▶  Kaydı Başlat")
            self.btn_toggle.setObjectName("primaryButton")
            self.lbl_status.setText(
                "<span style='color:#ffd479'>●</span>&nbsp; Kayıt durduruldu"
            )
        self.btn_toggle.style().unpolish(self.btn_toggle)
        self.btn_toggle.style().polish(self.btn_toggle)
        if self.tray is not None and hasattr(self, "act_tray_toggle"):
            self.act_tray_toggle.setText("Kaydı durdur" if running else "Kaydı başlat")

    def is_recording(self) -> bool:
        return self.monitor is not None and self.monitor.isRunning()

    def _toggle_recording(self) -> None:
        if self.is_recording():
            self.stop_recording()
        else:
            self.start_recording()

    def start_recording(self) -> None:
        if self.is_recording():
            return
        self.monitor = ActivityMonitor(self.store)
        self.monitor.event_recorded.connect(self._on_event)
        self.monitor.start()
        self._security_mode = None
        QTimer.singleShot(1800, self._refresh_security_state)
        self._set_recording_ui(True)
        self._update_count()

    def stop_recording(self) -> None:
        if self.monitor is not None:
            self.monitor.stop()
            self.monitor.wait(4000)
            self.monitor = None
        self._security_mode = None
        self._set_recording_ui(False)
        self._update_count()

    def _refresh_security_state(self) -> None:
        if self.monitor is not None:
            self._security_mode = bool(getattr(self.monitor, "_security_mode", False))

    # ------------------------------------------------------------- zaman çizelgesi
    def _categories(self) -> list[str] | None:
        for key, _label, cats in FILTERS:
            if key == self._filter_key:
                return cats
        return None

    def _query(self, offset: int, limit: int) -> list[dict]:
        return self.store.query(
            categories=self._categories(),
            hide_apps=self._hidden_apps(),
            limit=limit,
            offset=offset,
            newest_first=True,
        )

    def _total(self) -> int:
        return self.store.count(
            categories=self._categories(), hide_apps=self._hidden_apps()
        )

    def _update_count(self) -> None:
        self.lbl_count.setText(f"{human_count(self._total())} olay")

    def _clear_layout(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._cards = []
        self._load_more_btn = None
        self._empty_widget = None

    def _rebuild_timeline(self) -> None:
        self._clear_layout()
        events = self._query(offset=0, limit=PAGE_SIZE)
        self._loaded = len(events)

        if not events:
            self._show_empty()
            self._update_count()
            return

        for index, event in enumerate(events):
            card = EventCard(event, animate=True, delay_ms=min(index * 26, 330))
            self.list_layout.addWidget(card)
            self._cards.append(card)
        self._append_load_more()
        self.list_layout.addStretch(1)
        self._update_count()
        self.scroll.verticalScrollBar().setValue(0)

    def _show_empty(self) -> None:
        empty = QWidget()
        lay = QVBoxLayout(empty)
        lay.setContentsMargins(0, 80, 0, 40)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        icon = QLabel("🛰️")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("font-size: 42px;")
        title = QLabel("Henüz kayıt yok")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text = QLabel(
            "Kayıt başladığında uygulama açılışları, oturum ve kilit olayları,\n"
            "ön plandaki pencereler, USB/disk hareketleri ve program değişiklikleri burada görünür."
        )
        text.setObjectName("emptyText")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(icon)
        lay.addWidget(title)
        lay.addWidget(text)
        self._empty_widget = empty
        self.list_layout.addWidget(empty)
        self.list_layout.addStretch(1)

    def _append_load_more(self) -> None:
        if self._loaded >= self._total():
            return
        btn = QPushButton(f"Daha fazla yükle  ({human_count(self._total() - self._loaded)} kayıt daha)")
        btn.setObjectName("loadMoreButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self._load_more)
        self._load_more_btn = btn
        # esneyen boşluk en sonda kalır
        count = self.list_layout.count()
        insert_at = count - 1 if count > 0 and self.list_layout.itemAt(count - 1).spacerItem() else count
        self.list_layout.insertWidget(insert_at, btn)

    def _load_more(self) -> None:
        if self._load_more_btn is not None:
            self.list_layout.removeWidget(self._load_more_btn)
            self._load_more_btn.deleteLater()
            self._load_more_btn = None

        events = self._query(offset=self._loaded, limit=PAGE_SIZE)
        if not events:
            self._update_count()
            return
        count = self.list_layout.count()
        insert_at = count - 1 if count > 0 and self.list_layout.itemAt(count - 1).spacerItem() else count
        for index, event in enumerate(events):
            card = EventCard(event, animate=True, delay_ms=min(index * 22, 260))
            self.list_layout.insertWidget(insert_at + index, card)
            self._cards.append(card)
        self._loaded += len(events)
        self._append_load_more()
        self._update_count()

    def _on_filter_clicked(self, key: str) -> None:
        self._filter_key = key
        self._rebuild_timeline()

    def _event_visible(self, record: dict) -> bool:
        cats = self._categories()
        if cats is not None and record.get("category") not in cats:
            return False
        app = (record.get("app_name") or "").lower()
        if app and app in [a.lower() for a in self._hidden_apps()]:
            return False
        return True

    def _on_event(self, record: dict) -> None:
        """Arka plandan gelen yeni olay: uygun filtredeyse en üste eklenir."""
        if not self._event_visible(record):
            self._update_count()
            return
        if self._empty_widget is not None:
            self.list_layout.removeWidget(self._empty_widget)
            self._empty_widget.deleteLater()
            self._empty_widget = None

        card = EventCard(record, animate=True, delay_ms=0)
        self.list_layout.insertWidget(0, card)
        self._cards.insert(0, card)
        self._loaded += 1

        # Liste aşırı büyümesin: en alttaki kartı kaldır.
        while len(self._cards) > MAX_LIVE_CARDS:
            old = self._cards.pop()
            self.list_layout.removeWidget(old)
            old.deleteLater()
            self._loaded = max(0, self._loaded - 1)
            if self._load_more_btn is not None:
                self.list_layout.removeWidget(self._load_more_btn)
                self._load_more_btn.deleteLater()
                self._load_more_btn = None
            self._append_load_more()
        self._update_count()

    # -------------------------------------------------------------------- rapor
    def _selected_range(self) -> tuple[date, date] | None:
        start = self.start_date.date().toPython()
        end = self.end_date.date().toPython()
        if end < start:
            QMessageBox.warning(
                self, "Tarih aralığı geçersiz",
                "Bitiş tarihi, başlangıç tarihinden önce olamaz.\nLütfen aralığı düzeltin.",
            )
            return None
        return start, end

    @staticmethod
    def _default_dir() -> str:
        docs = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        return docs or str(Path.home())

    def _export_report(self) -> None:
        rng = self._selected_range()
        if rng is None:
            return
        start, end = rng
        default = Path(self._default_dir()) / (
            f"PCAktiviteKaydi_Rapor_{start.isoformat()}_{end.isoformat()}.html"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "HTML raporu kaydet", str(default), "HTML raporu (*.html)"
        )
        if not path:
            return
        if not path.lower().endswith((".html", ".htm")):
            path += ".html"
        try:
            count = export_html(self.store, start, end, path, hide_apps=self._hidden_apps())
        except OSError as exc:
            QMessageBox.warning(self, "Rapor oluşturulamadı", f"Dosya yazılamadı:\n{exc}")
            return
        self._saved_dialog("HTML raporu hazır", count, path)

    def _export_csv(self) -> None:
        rng = self._selected_range()
        if rng is None:
            return
        start, end = rng
        default = Path(self._default_dir()) / (
            f"PCAktiviteKaydi_Kayitlar_{start.isoformat()}_{end.isoformat()}.csv"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "CSV dosyası kaydet", str(default), "CSV dosyası (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            count = export_csv(self.store, start, end, path, hide_apps=self._hidden_apps())
        except OSError as exc:
            QMessageBox.warning(self, "CSV oluşturulamadı", f"Dosya yazılamadı:\n{exc}")
            return
        self._saved_dialog("CSV dosyası hazır", count, path)

    def _saved_dialog(self, heading: str, count: int, path: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle(heading)
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(heading)
        box.setInformativeText(
            f"{human_count(count)} olay dışa aktarıldı.\n\n{path}"
        )
        open_btn = box.addButton("Dosyayı aç", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Tamam", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ------------------------------------------------------------------ ayarlar
    def _open_settings(self) -> None:
        dlg = SettingsDialog(
            self,
            self.settings,
            autostart_enabled=autostart.is_enabled(),
            security_mode=self._security_mode,
            tray_available=self.tray_available,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        old_hide = bool(self.settings.get("hide_own", True))

        if dlg.autostart_changed:
            ok = autostart.set_enabled(dlg.autostart_requested)
            if not ok and dlg.autostart_requested:
                QMessageBox.warning(
                    self, "Otomatik başlatma",
                    "Windows açılış kaydı güncellenemedi. Bu seçenek yalnızca Windows'ta çalışır.",
                )

        new_settings = dlg.result_settings()
        merged = dict(self.settings)
        merged.update(new_settings)
        save_settings(merged)
        self.settings = load_settings()

        if bool(self.settings.get("hide_own", True)) != old_hide:
            self._rebuild_timeline()

    # ----------------------------------------------------------- pencere olayları
    def closeEvent(self, event) -> None:
        # Windows oturumu kapanırken / bilgisayar kapanırken tepsiye gizlenme; temiz çık.
        saving = False
        try:
            saving = bool(QGuiApplication.isSavingSession())
        except Exception:
            saving = False
        if (
            not self._quitting
            and not saving
            and self.settings.get("minimize_to_tray", True)
            and self.tray_available
            and self.tray is not None
        ):
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.showMessage(
                    APP_NAME,
                    "Kayıt arka planda sürüyor. Tamamen çıkmak için tepsi simgesine sağ tıklayın.",
                    make_app_icon(),
                    4500,
                )
            return
        self._quitting = True
        self._shutdown()
        event.accept()
        QApplication.quit()

    def _shutdown(self) -> None:
        if self.monitor is not None:
            self.monitor.stop()
            self.monitor.wait(2500)
            self.monitor = None
        if self.tray is not None:
            self.tray.hide()
        try:
            self.store.close()
        except Exception:
            pass

    def quit_app(self) -> None:
        self._quitting = True
        self._shutdown()
        QApplication.quit()
