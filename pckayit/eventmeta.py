"""Olay türleri için ortak simge, etiket ve renkler."""

from __future__ import annotations

CATEGORY_LABELS = {
    "apps": "Uygulamalar",
    "sessions": "Oturumlar",
    "windows": "Pencereler",
    "usb": "USB / Disk",
}

EVENT_TYPES = {
    "process_start": {
        "icon": "🚀",
        "label": "Uygulama açıldı",
        "category": "apps",
        "color": "#8be9ff",
    },
    "process_stop": {
        "icon": "⏹",
        "label": "Uygulama kapandı",
        "category": "apps",
        "color": "#9aa8ff",
    },
    "app_installed": {
        "icon": "📦",
        "label": "Program kuruldu",
        "category": "apps",
        "color": "#7dffc4",
    },
    "app_uninstalled": {
        "icon": "🗑",
        "label": "Program kaldırıldı",
        "category": "apps",
        "color": "#ff9db5",
    },
    "logon": {
        "icon": "👤",
        "label": "Oturum açıldı",
        "category": "sessions",
        "color": "#b89bff",
    },
    "logoff": {
        "icon": "🚪",
        "label": "Oturum kapandı",
        "category": "sessions",
        "color": "#9d8cff",
    },
    "lock": {
        "icon": "🔒",
        "label": "Bilgisayar kilitlendi",
        "category": "sessions",
        "color": "#ffd479",
    },
    "unlock": {
        "icon": "🔓",
        "label": "Kilit açıldı",
        "category": "sessions",
        "color": "#ffe9a8",
    },
    "time_change": {
        "icon": "🕒",
        "label": "Sistem saati değişti",
        "category": "sessions",
        "color": "#ffc38b",
    },
    "window": {
        "icon": "🪟",
        "label": "Ön plandaki pencere",
        "category": "windows",
        "color": "#74f2ce",
    },
    "usb_connected": {
        "icon": "🔌",
        "label": "USB / disk takıldı",
        "category": "usb",
        "color": "#6ff0ff",
    },
    "usb_disconnected": {
        "icon": "⏏",
        "label": "USB / disk çıkarıldı",
        "category": "usb",
        "color": "#ff9fb8",
    },
}

DEFAULT_META = {
    "icon": "•",
    "label": "Olay",
    "category": "sessions",
    "color": "#b9c2e6",
}


def meta_for(event_type: str) -> dict:
    return EVENT_TYPES.get(event_type, DEFAULT_META)
