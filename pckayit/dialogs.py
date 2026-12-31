"""Ayarlar penceresi."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from . import autostart
from .paths import IS_WINDOWS, data_dir


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: dict, autostart_enabled: bool,
                 security_mode: bool | None, tray_available: bool):
        super().__init__(parent)
        self.setWindowTitle("Ayarlar — PC Aktivite Kaydı")
        self.setModal(True)
        self.setMinimumWidth(560)
        self._autostart_initial = bool(autostart_enabled)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        title = QLabel("Ayarlar")
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        self.chk_autostart = QCheckBox("Windows açılışında otomatik başla (varsayılan: kapalı)")
        self.chk_autostart.setChecked(self._autostart_initial)
        if not IS_WINDOWS:
            self.chk_autostart.setEnabled(False)
            self.chk_autostart.setText("Windows açılışında otomatik başla (yalnızca Windows'ta)")
        root.addWidget(self.chk_autostart)

        self.chk_hide_own = QCheckBox("Kendi penceremi ve kayıtlarımı listede gizle")
        self.chk_hide_own.setChecked(bool(settings.get("hide_own", True)))
        root.addWidget(self.chk_hide_own)

        self.chk_auto_record = QCheckBox("Uygulama açılınca kaydı otomatik başlat")
        self.chk_auto_record.setChecked(bool(settings.get("auto_record_on_launch", True)))
        root.addWidget(self.chk_auto_record)

        self.chk_tray = QCheckBox("Pencereyi kapatınca sistem tepsisinde çalışmaya devam et")
        self.chk_tray.setChecked(bool(settings.get("minimize_to_tray", True)))
        if not tray_available:
            self.chk_tray.setEnabled(False)
        root.addWidget(self.chk_tray)

        # --- bilgi kutusu: gizlilik + çevrimdışı + veri yolu
        box = QFrame()
        box.setObjectName("infoBox")
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(16, 14, 16, 14)
        box_layout.setSpacing(8)

        privacy = QLabel(
            "🔒 <b>Gizlilik:</b> Şifreler, tuş vuruşları, panoya kopyalananlar ve diğer "
            "uygulamalara girilen içerikler asla kaydedilmez. Ekran görüntüsü alınmaz. "
            "Yalnızca olaylar (uygulama açılış/kapanışı, oturum ve kilit olayları, "
            "ön plandaki pencere başlığı, USB/disk hareketleri, program kurulum değişiklikleri) tutulur."
        )
        privacy.setWordWrap(True)
        privacy.setObjectName("dialogMuted")
        privacy.setTextFormat(Qt.TextFormat.RichText)
        box_layout.addWidget(privacy)

        offline = QLabel(
            "📡 <b>Tamamen çevrimdışı:</b> Uygulama yerel ağa veya internete hiçbir veri göndermez, "
            "hiçbir sunucuya bağlanmaz. Tüm kayıtlar yalnızca bu bilgisayarda kalır."
        )
        offline.setWordWrap(True)
        offline.setObjectName("dialogMuted")
        offline.setTextFormat(Qt.TextFormat.RichText)
        box_layout.addWidget(offline)

        if security_mode is True:
            sec_text = "🛡 Oturum olayları: Güvenlik günlüğü erişilebilir; oturum açma/kapanma olayları doğrudan okunur."
        elif security_mode is False:
            sec_text = (
                "🛡 Oturum olayları: Güvenlik günlüğü okunamıyor (yönetici hakkı yok). "
                "Kilit/açılma ve oturum değişimleri yedek yöntemle izlenir."
            )
        else:
            sec_text = (
                "🛡 Oturum olayları: Kayıt başlatıldığında belirlenir. Güvenlik günlüğüne erişim "
                "yoksa kilit ve oturum değişimleri yedek yöntemle izlenir."
            )
        sec = QLabel(sec_text)
        sec.setWordWrap(True)
        sec.setObjectName("dialogMuted")
        box_layout.addWidget(sec)

        path_row = QHBoxLayout()
        path_lbl = QLabel(f"📁 Kayıt yeri: <span style='color:#c9c3ea'>{data_dir()}</span>")
        path_lbl.setObjectName("dialogMuted")
        path_lbl.setTextFormat(Qt.TextFormat.RichText)
        path_lbl.setWordWrap(True)
        path_row.addWidget(path_lbl, 1)
        btn_open = QPushButton("Klasörü aç")
        btn_open.setObjectName("glassButton")
        btn_open.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir())))
        )
        path_row.addWidget(btn_open)
        box_layout.addLayout(path_row)

        root.addWidget(box)

        # --- alt düğmeler
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_cancel = QPushButton("Vazgeç")
        btn_cancel.setObjectName("glassButton")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Kaydet")
        btn_save.setObjectName("primaryButton")
        btn_save.clicked.connect(self.accept)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        root.addLayout(btn_row)

    def result_settings(self) -> dict:
        return {
            "hide_own": self.chk_hide_own.isChecked(),
            "auto_record_on_launch": self.chk_auto_record.isChecked(),
            "minimize_to_tray": self.chk_tray.isChecked(),
        }

    @property
    def autostart_changed(self) -> bool:
        return self.chk_autostart.isChecked() != self._autostart_initial

    @property
    def autostart_requested(self) -> bool:
        return self.chk_autostart.isChecked()
