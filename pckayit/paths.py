"""Uygulama yolları ve kalıcı ayarlar.

Veriler yalnızca yerel diske yazılır:
  Windows: %LOCALAPPDATA%\\PCAktiviteKaydi
  Diğer:   ~/.local/share/PCAktiviteKaydi (geliştirme/test için)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import APP_ID

IS_WINDOWS = sys.platform == "win32"

DEFAULT_SETTINGS = {
    # Uygulama açıldığında kayıt otomatik başlasın mı?
    "auto_record_on_launch": True,
    # PCAktiviteKaydi pencereleri/olayları listede gizlensin mi?
    "hide_own": True,
    # Pencere kapatılınca sistem tepsisinde çalışmaya devam et.
    "minimize_to_tray": True,
}


def data_dir() -> Path:
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    path = Path(base) / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "aktivite.db"


def settings_path() -> Path:
    return data_dir() / "ayarlar.json"


def load_settings() -> dict:
    data = dict(DEFAULT_SETTINGS)
    try:
        raw = json.loads(settings_path().read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key in DEFAULT_SETTINGS:
                if key in raw:
                    data[key] = bool(raw[key])
    except (OSError, ValueError):
        pass
    return data


def save_settings(settings: dict) -> None:
    merged = dict(DEFAULT_SETTINGS)
    for key in DEFAULT_SETTINGS:
        if key in settings:
            merged[key] = bool(settings[key])
    try:
        settings_path().write_text(
            json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def own_process_names() -> set[str]:
    """Kendi uygulamamızın görünebileceği işlem adları (küçük harf)."""
    names = {"pcaktivitekaydi.exe"}
    if IS_WINDOWS:
        names.add("pythonw.exe")
        names.add("python.exe")
    return names
