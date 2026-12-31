"""Windows açılışında otomatik başlatma (HKCU Run anahtarı).

Varsayılan olarak kapalıdır; yalnızca kullanıcı ayarlardan açarsa yazılır.
Yönetici hakkı gerektirmez (kullanıcıya özel kayıt defteri anahtarı).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_ID
from .paths import IS_WINDOWS

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _start_command() -> str:
    """Açılışta çalıştırılacak komut (gizli pencere, tepsiye küçültülmüş)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    interpreter = pythonw if pythonw.exists() else exe
    # app.py, bu paketin bir üst dizininde yer alır.
    entry = Path(__file__).resolve().parent.parent / "app.py"
    return f'"{interpreter}" "{entry}" --minimized'


def is_enabled() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            try:
                value, _ = winreg.QueryValueEx(key, APP_ID)
                return bool(value)
            except FileNotFoundError:
                return False
    except OSError:
        return False


def enable() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, _start_command())
        return True
    except OSError:
        return False


def disable() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            try:
                winreg.DeleteValue(key, APP_ID)
            except FileNotFoundError:
                pass
        return True
    except OSError:
        return False


def set_enabled(on: bool) -> bool:
    return enable() if on else disable()
