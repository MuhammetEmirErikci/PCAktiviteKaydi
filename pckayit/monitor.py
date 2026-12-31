"""Arka plan izleyicisi.

Kaydedilenler:
  - Yeni açılan / kapanan işlemler (psutil)
  - Ön plandaki pencere başlığı (Win32 GetForegroundWindow)
  - Oturum olayları: güvenlik günlüğü okunabiliyorsa 4624/4634/4616,
    her durumda masaüstü değişimiyle kilit/açılma ve WTS oturum değişimleri
  - USB / çıkarılabilir disk takma-çıkarma (sürücü harfi izleme)
  - Kurulan / kaldırılan programlar (Kayıt Defteri Uninstall anahtarları)

Kaydedilmeyenler: tuş vuruşları, şifreler, panoya kopyalananlar, form içerikleri,
ekran görüntüleri. Hiçbir ağ isteği yapılmaz.
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import psutil
from PySide6.QtCore import QThread, Signal

from .paths import IS_WINDOWS, own_process_names

# Sık görülen Windows arka plan bileşenleri: listede gürültü yapmasınlar diye atlanır.
IGNORED_PROCESS_NAMES = {
    "svchost.exe", "conhost.exe", "dllhost.exe", "runtimebroker.exe",
    "backgroundtaskhost.exe", "searchprotocolhost.exe", "searchfilterhost.exe",
    "wmiprvse.exe", "taskhostw.exe", "ctfmon.exe", "textinputhost.exe",
    "shellexperiencehost.exe", "startmenuexperiencehost.exe", "sihost.exe",
    "smartscreen.exe", "compattelrunner.exe", "mousocoreworker.exe",
    "usocoreworker.exe", "wuauclt.exe", "csrss.exe", "winlogon.exe",
    "wininit.exe", "services.exe", "lsass.exe", "smss.exe", "dwm.exe",
    "fontdrvhost.exe", "lockapp.exe", "logonui.exe", "registry",
    "memory compression", "system", "secure system", "idle", "system idle process",
    "widgets.exe", "widgetservice.exe", "backgroundtaskhost.exe",
}

VOLUME_LABELS = {"2": "Çıkarılabilir disk", "3": "Sabit disk"}

SECURITY_QUERY = (
    "*[System[(EventID=4624 or EventID=4634 or EventID=4800 or EventID=4801 or EventID=4616)]]"
)

WTS_ACTIVE = 0
WTS_DISCONNECTED = 4


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} sa {m} dk"
    if m:
        return f"{m} dk {s} sn"
    return f"{s} sn"


def _clock(epoch: float, with_date: bool = False) -> str:
    dt = datetime.fromtimestamp(epoch)
    if with_date or dt.date() != datetime.now().date():
        return dt.strftime("%d.%m %H:%M:%S")
    return dt.strftime("%H:%M:%S")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_system_time(value: str | None) -> datetime:
    """Güvenlik günlüğü UTC zamanını yerel saate çevirir."""
    if value:
        try:
            base = value[:19]
            dt = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            return dt.astimezone().replace(tzinfo=None)
        except ValueError:
            pass
    return datetime.now()


if IS_WINDOWS:  # pragma: no cover - yalnızca Windows'ta çalışır
    from ctypes import wintypes

    class WTS_SESSION_INFOW(ctypes.Structure):
        _fields_ = [
            ("SessionId", wintypes.DWORD),
            ("pWinStationName", wintypes.LPWSTR),
            ("State", wintypes.DWORD),
        ]


class ActivityMonitor(QThread):
    """Kayıt motoru. Arayüzden bağımsız bir Qt iş parçacığında çalışır."""

    event_recorded = Signal(dict)
    info = Signal(str)

    PROC_INTERVAL = 1.5
    WINDOW_INTERVAL = 1.0
    LOCK_INTERVAL = 1.0
    SECURITY_INTERVAL = 2.5
    DRIVE_INTERVAL = 2.0
    PROGRAM_INTERVAL = 30.0

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self._stop_evt = threading.Event()
        self._own_pid = os.getpid()
        self._own_names = own_process_names()
        self._own_frozen_exe = (
            os.path.normcase(sys.executable) if getattr(sys, "frozen", False) else None
        )
        self._start_epoch = 0.0

        self._procs: dict[tuple[int, float], dict] = {}
        self._proc_ready = False
        self._proc_cache: dict[int, tuple[str, str, float]] = {}
        self._last_window: tuple[str, str] | None = None
        self._locked: bool | None = None
        self._sessions: dict[int, tuple[int, str]] | None = None
        self._drives: dict[str, dict] | None = None

        self._security_mode = False
        self._last_record_id = 0

        self._api_ready = False
        if IS_WINDOWS:
            self._init_api()

    # ------------------------------------------------------------------ API
    def _init_api(self) -> None:  # pragma: no cover - Windows
        try:
            from ctypes import wintypes

            u32 = ctypes.WinDLL("user32", use_last_error=True)
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            wts = ctypes.WinDLL("wtsapi32", use_last_error=True)

            u32.GetForegroundWindow.restype = wintypes.HWND
            u32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
            u32.GetWindowTextLengthW.restype = ctypes.c_int
            u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            u32.GetWindowTextW.restype = ctypes.c_int
            u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            u32.GetWindowThreadProcessId.restype = wintypes.DWORD
            u32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            u32.OpenInputDesktop.restype = wintypes.HANDLE
            u32.GetUserObjectInformationW.argtypes = [
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
            ]
            u32.GetUserObjectInformationW.restype = wintypes.BOOL
            u32.CloseDesktop.argtypes = [wintypes.HANDLE]
            u32.CloseDesktop.restype = wintypes.BOOL

            k32.GetLogicalDriveStringsW.argtypes = [wintypes.DWORD, wintypes.LPWSTR]
            k32.GetLogicalDriveStringsW.restype = wintypes.DWORD
            k32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
            k32.GetDriveTypeW.restype = wintypes.UINT
            k32.GetVolumeInformationW.argtypes = [
                wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
                ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
                ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD,
            ]
            k32.GetVolumeInformationW.restype = wintypes.BOOL

            wts.WTSEnumerateSessionsW.argtypes = [
                wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                ctypes.POINTER(ctypes.POINTER(WTS_SESSION_INFOW)),
                ctypes.POINTER(wintypes.DWORD),
            ]
            wts.WTSEnumerateSessionsW.restype = wintypes.BOOL
            wts.WTSQuerySessionInformationW.argtypes = [
                wintypes.LPVOID, wintypes.DWORD, ctypes.c_int,
                ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(wintypes.DWORD),
            ]
            wts.WTSQuerySessionInformationW.restype = wintypes.BOOL
            wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
            wts.WTSFreeMemory.restype = None

            self._u32, self._k32, self._wts = u32, k32, wts
            self._api_ready = True
        except Exception:
            self._api_ready = False

    # -------------------------------------------------------------- yaşam döngüsü
    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:  # noqa: C901 - tek döngüde tüm izleyiciler
        self._stop_evt.clear()
        self._start_epoch = time.time()
        self._procs = {}
        self._proc_ready = False
        self._last_window = None
        self._locked = None
        self._sessions = None
        self._drives = None

        self._security_mode = False
        if IS_WINDOWS:
            self._security_mode = self._probe_security()

        interval = {
            "proc": self.PROC_INTERVAL,
            "win": self.WINDOW_INTERVAL,
            "lock": self.LOCK_INTERVAL,
            "sec": self.SECURITY_INTERVAL,
            "drive": self.DRIVE_INTERVAL,
            "prog": self.PROGRAM_INTERVAL,
        }
        nxt = {key: 0.0 for key in interval}

        while not self._stop_evt.is_set():
            now = time.monotonic()
            if now >= nxt["proc"]:
                nxt["proc"] = now + interval["proc"]
                self._safe(self._poll_processes)
            if now >= nxt["win"]:
                nxt["win"] = now + interval["win"]
                self._safe(self._poll_window)
            if now >= nxt["lock"]:
                nxt["lock"] = now + interval["lock"]
                self._safe(self._poll_lock)
                if not self._security_mode:
                    self._safe(self._poll_sessions)
            if self._security_mode and now >= nxt["sec"]:
                nxt["sec"] = now + interval["sec"]
                self._safe(self._poll_security_events)
            if now >= nxt["drive"]:
                nxt["drive"] = now + interval["drive"]
                self._safe(self._poll_drives)
            if now >= nxt["prog"]:
                nxt["prog"] = now + interval["prog"]
                self._safe(self._poll_programs)
            self._stop_evt.wait(0.2)

    # --------------------------------------------------------------- yardımcılar
    @staticmethod
    def _safe(fn) -> None:
        try:
            fn()
        except Exception:
            # İzleme asla çökmemeli; tek bir hata diğer kayıtları etkilemez.
            pass

    def _emit(
        self,
        category: str,
        type_: str,
        title: str,
        detail: str = "",
        app_name: str | None = None,
        pid: int | None = None,
        duration_sec: float | None = None,
        ts: datetime | None = None,
    ) -> None:
        record = self.store.add_event(
            category=category,
            type_=type_,
            title=title,
            detail=detail,
            app_name=app_name,
            pid=pid,
            duration_sec=duration_sec,
            ts=ts,
        )
        self.event_recorded.emit(record)

    def _is_own(self, pid: int, name: str, exe: str = "") -> bool:
        if pid == self._own_pid:
            return True
        low = (name or "").lower()
        if low == "pcaktivitekaydi.exe":
            return True
        if self._own_frozen_exe and exe and os.path.normcase(exe) == self._own_frozen_exe:
            return True
        return False

    def _process_ident(self, pid: int) -> tuple[str, str]:
        now = time.monotonic()
        cached = self._proc_cache.get(pid)
        if cached and now - cached[2] < 5.0:
            return cached[0], cached[1]
        name, exe = "", ""
        try:
            p = psutil.Process(pid)
            name = p.name() or ""
            try:
                exe = p.exe() or ""
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                exe = ""
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
        self._proc_cache[pid] = (name, exe, now)
        if len(self._proc_cache) > 400:
            cutoff = now - 10.0
            self._proc_cache = {k: v for k, v in self._proc_cache.items() if v[2] >= cutoff}
        return name, exe

    # ------------------------------------------------------------------ işlemler
    def _poll_processes(self) -> None:
        procs: dict[tuple[int, float], dict[str, Any]] = {}
        for p in psutil.process_iter(["pid", "name", "exe", "create_time"]):
            try:
                info = p.info
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
            pid = info.get("pid")
            if not pid or pid <= 4:
                continue
            name = info.get("name") or ""
            if not name:
                continue
            ctime = info.get("create_time") or 0.0
            procs[(pid, round(ctime, 2))] = {
                "pid": pid,
                "name": name,
                "exe": info.get("exe") or "",
                "create_time": ctime,
            }

        if not self._proc_ready:
            self._procs = procs
            self._proc_ready = True
            return

        now = time.time()
        for key, info in procs.items():
            if key in self._procs:
                continue
            name = info["name"]
            if name.lower() in IGNORED_PROCESS_NAMES:
                continue
            if self._is_own(info["pid"], name, info["exe"]):
                continue
            if info["create_time"] and info["create_time"] < self._start_epoch - 3.0:
                continue
            detail = info["exe"] or name
            self._emit(
                "apps", "process_start", f"{name} açıldı",
                detail, app_name=name, pid=info["pid"],
            )

        for key, info in self._procs.items():
            if key in procs:
                continue
            name = info["name"]
            if name.lower() in IGNORED_PROCESS_NAMES:
                continue
            if self._is_own(info["pid"], name, info["exe"]):
                continue
            end_epoch = now
            parts = []
            if info["exe"]:
                parts.append(info["exe"])
            if info["create_time"]:
                dur = max(0.0, end_epoch - info["create_time"])
                start_txt = _clock(info["create_time"], with_date=True)
                end_txt = _clock(end_epoch, with_date=True)
                parts.append(
                    f"Başlangıç: {start_txt} • Bitiş: {end_txt} • Süre: {format_duration(dur)}"
                )
                duration = dur
            else:
                parts.append(f"Bitiş: {_clock(end_epoch, with_date=True)} • Süre: bilinmiyor")
                duration = None
            self._emit(
                "apps", "process_stop", f"{name} kapandı",
                "\n".join(parts), app_name=name, pid=info["pid"], duration_sec=duration,
            )

        self._procs = procs

    # -------------------------------------------------------------- ön plan penceresi
    def _poll_window(self) -> None:
        if not self._api_ready:
            return
        if self._locked:
            return
        from ctypes import wintypes

        hwnd = self._u32.GetForegroundWindow()
        if not hwnd:
            return
        pid_val = wintypes.DWORD(0)
        self._u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_val))
        pid = int(pid_val.value)
        if not pid:
            return
        length = self._u32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return
        buf = ctypes.create_unicode_buffer(min(length, 512) + 1)
        self._u32.GetWindowTextW(hwnd, buf, len(buf))
        title = " ".join(buf.value.split())
        if not title:
            return
        if len(title) > 180:
            title = title[:177] + "…"

        name, exe = self._process_ident(pid)
        if self._is_own(pid, name, exe):
            return
        low_name = name.lower()
        if low_name in ("explorer.exe", "progman", "workerw") and title in (
            "Program Manager", "Program Yöneticisi",
        ):
            return
        if low_name in ("lockapp.exe", "logonui.exe"):
            return

        key = (low_name, title)
        if key == self._last_window:
            return
        self._last_window = key
        self._emit(
            "windows", "window", title,
            f"Uygulama: {name or 'bilinmiyor'}" + (f" • {exe}" if exe else ""),
            app_name=name or None, pid=pid,
        )

    # --------------------------------------------------------------- kilit / oturum
    def _desktop_locked(self) -> bool:
        if not self._api_ready:
            return False
        hdesk = self._u32.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
        if not hdesk:
            # Güvenli masaüstü (Winlogon) etkin: oturum kilitli.
            return True
        try:
            from ctypes import wintypes

            buf = ctypes.create_unicode_buffer(256)
            needed = wintypes.DWORD(0)
            ok = self._u32.GetUserObjectInformationW(
                hdesk, 2, ctypes.cast(ctypes.byref(buf), ctypes.c_void_p),
                ctypes.sizeof(buf), ctypes.byref(needed),
            )
            name = buf.value.lower() if ok else ""
            return name != "default"
        finally:
            self._u32.CloseDesktop(hdesk)

    def _poll_lock(self) -> None:
        if not self._api_ready:
            return
        locked = self._desktop_locked()
        if self._locked is None:
            self._locked = locked
            return
        if locked == self._locked:
            return
        self._locked = locked
        if locked:
            self._last_window = None
            self._emit("sessions", "lock", "Bilgisayar kilitlendi",
                       "Oturum kilit ekranına geçti")
        else:
            self._emit("sessions", "unlock", "Kilit açıldı",
                       "Kullanıcı oturuma geri döndü")

    def _wts_sessions(self) -> dict[int, tuple[int, str]]:
        result: dict[int, tuple[int, str]] = {}
        if not self._api_ready:
            return result
        from ctypes import wintypes

        pp = ctypes.POINTER(WTS_SESSION_INFOW)()
        count = wintypes.DWORD(0)
        ok = self._wts.WTSEnumerateSessionsW(
            None, 0, 1, ctypes.byref(pp), ctypes.byref(count)
        )
        if not ok:
            return result
        try:
            for i in range(count.value):
                sess = pp[i]
                sid = int(sess.SessionId)
                if sid == 0:
                    continue  # hizmet oturumları
                state = int(sess.State)
                if state == 6:
                    continue  # WTSListen: dinleme oturumları
                user = ""
                try:
                    buf = wintypes.LPWSTR()
                    nbytes = wintypes.DWORD(0)
                    if self._wts.WTSQuerySessionInformationW(
                        None, sid, 5, ctypes.byref(buf), ctypes.byref(nbytes)  # WTSUserName
                    ) and buf.value:
                        user = buf.value
                    if buf:
                        self._wts.WTSFreeMemory(ctypes.cast(buf, ctypes.c_void_p))
                except Exception:
                    pass
                result[sid] = (state, user)
        finally:
            self._wts.WTSFreeMemory(ctypes.cast(pp, ctypes.c_void_p))
        return result

    def _poll_sessions(self) -> None:
        """Güvenlik günlüğü okunamadığında yedek oturum algılama (WTS)."""
        if not self._api_ready:
            return
        current = self._wts_sessions()
        if self._sessions is None:
            self._sessions = current
            return
        prev = self._sessions
        state_names = {WTS_ACTIVE: "Active", WTS_DISCONNECTED: "Disconnected"}

        for sid, (state, user) in current.items():
            before = prev.get(sid)
            if state == WTS_ACTIVE and (before is None or before[0] != WTS_ACTIVE):
                self._emit(
                    "sessions", "logon", "Oturum açıldı",
                    f"Kullanıcı: {user or 'bilinmiyor'}",
                )
        for sid, (state, user) in prev.items():
            after = current.get(sid)
            if after is None:
                if state in (WTS_ACTIVE, WTS_DISCONNECTED):
                    self._emit(
                        "sessions", "logoff", "Oturum kapandı",
                        f"Kullanıcı: {user or 'bilinmiyor'} • Oturum sona erdi",
                    )
            elif state == WTS_ACTIVE and after[0] in (WTS_DISCONNECTED, 8):
                self._emit(
                    "sessions", "logoff", "Oturum bağlantısı kesildi",
                    f"Kullanıcı: {after[1] or user or 'bilinmiyor'} • "
                    f"Durum: {state_names.get(after[0], 'kapandı')}",
                )
        self._sessions = current

    # ------------------------------------------------------ güvenlik günlüğü (opsiyonel)
    def _wevtutil(self, count: int) -> str | None:
        cmd = [
            "wevtutil", "qe", "Security",
            f"/q:{SECURITY_QUERY}", "/f:xml", f"/c:{count}", "/rd:true",
        ]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            res = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=12, creationflags=flags,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if res.returncode != 0:
            return None
        return (res.stdout or "").strip()

    @staticmethod
    def _parse_security_xml(xml_text: str) -> list[dict]:
        if not xml_text:
            return []
        if "<Events" not in xml_text[:400]:
            xml_text = "<Events>" + xml_text + "</Events>"
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []
        events: list[dict] = []
        for el in root:
            if _local(el.tag) != "Event":
                continue
            system = None
            event_data = None
            for child in el:
                ln = _local(child.tag)
                if ln == "System":
                    system = child
                elif ln == "EventData":
                    event_data = child
            if system is None:
                continue
            eid = 0
            record_id = 0
            when = None
            for child in system:
                ln = _local(child.tag)
                if ln == "EventID":
                    try:
                        eid = int((child.text or "0").strip())
                    except ValueError:
                        eid = 0
                elif ln == "EventRecordID":
                    try:
                        record_id = int((child.text or "0").strip())
                    except ValueError:
                        record_id = 0
                elif ln == "TimeCreated":
                    when = child.attrib.get("SystemTime")
            data: dict[str, str] = {}
            positional: list[str] = []
            if event_data is not None:
                for d in event_data:
                    if _local(d.tag) != "Data":
                        continue
                    txt = (d.text or "").strip()
                    positional.append(txt)
                    name = d.attrib.get("Name")
                    if name:
                        data[name] = txt
            events.append({
                "id": eid, "record_id": record_id,
                "ts": _parse_system_time(when),
                "data": data, "positional": positional,
            })
        return events

    def _probe_security(self) -> bool:
        xml_text = self._wevtutil(10)
        if xml_text is None:
            return False
        events = self._parse_security_xml(xml_text)
        self._last_record_id = max((e["record_id"] for e in events), default=0)
        return True

    def _poll_security_events(self) -> None:
        xml_text = self._wevtutil(40)
        if xml_text is None:
            return
        events = self._parse_security_xml(xml_text)
        fresh = [e for e in events if e["record_id"] > self._last_record_id]
        fresh.sort(key=lambda e: e["record_id"])
        for ev in fresh:
            self._last_record_id = max(self._last_record_id, ev["record_id"])
            mapped = self._map_security_event(ev)
            if mapped:
                category, type_, title, detail = mapped
                self._emit(category, type_, title, detail, ts=ev["ts"])

    @staticmethod
    def _map_security_event(ev: dict) -> tuple[str, str, str, str] | None:
        eid = ev["id"]
        data = ev["data"]
        # 4800/4801 kilit olayları masaüstü izleyicisi tarafından her durumda yakalanır.
        if eid in (4624, 4634):
            logon_type = data.get("LogonType")
            if logon_type not in ("2", "10", "11"):
                return None
            user = data.get("TargetUserName") or data.get("SubjectUserName") or ""
            if (
                not user or user in ("-", "SYSTEM", "LOCAL SERVICE", "NETWORK SERVICE", "ANONYMOUS LOGON")
                or user.endswith("$") or user.upper().startswith("DWM-") or user.upper().startswith("UMFD-")
            ):
                return None
            if eid == 4624:
                labels = {
                    "2": "Yerel oturum açma",
                    "10": "Uzak Masaüstü bağlantısı",
                    "11": "Önbelleğe alınmış oturum",
                }
                return (
                    "sessions", "logon", "Oturum açıldı",
                    f"Kullanıcı: {user} • {labels.get(logon_type, 'Oturum türü ' + logon_type)}",
                )
            return ("sessions", "logoff", "Oturum kapandı", f"Kullanıcı: {user}")
        if eid == 4616:
            new_time = data.get("NewTime") or (ev["positional"][0] if ev["positional"] else "")
            return (
                "sessions", "time_change", "Sistem saati değiştirildi",
                f"Yeni saat: {new_time}" if new_time else "",
            )
        return None

    # ------------------------------------------------------------- USB / diskler
    def _enum_drives(self) -> dict[str, dict]:
        drives: dict[str, dict] = {}
        if not self._api_ready:
            return drives
        from ctypes import wintypes

        buf = ctypes.create_unicode_buffer(512)
        n = self._k32.GetLogicalDriveStringsW(511, buf)
        if not n:
            return drives
        raw = "".join(buf[i] for i in range(int(n)))
        roots = [part for part in raw.split("\x00") if part]
        system_root = os.environ.get("SystemDrive", "C:").rstrip("\\").upper() + "\\"
        for root in roots:
            dtype = int(self._k32.GetDriveTypeW(root))
            if dtype not in (2, 3):
                continue
            if dtype == 3 and root.upper() == system_root:
                continue
            label_buf = ctypes.create_unicode_buffer(261)
            fs_buf = ctypes.create_unicode_buffer(261)
            label = ""
            try:
                if self._k32.GetVolumeInformationW(
                    root, label_buf, 261, None, None, None, fs_buf, 261
                ):
                    label = label_buf.value.strip()
            except Exception:
                label = ""
            size_txt = ""
            try:
                total = psutil.disk_usage(root).total
                if total:
                    size_txt = f"{total / (1024 ** 3):.1f} GB"
            except Exception:
                size_txt = ""
            drives[root.upper()] = {
                "label": label or "Adsız disk",
                "kind": VOLUME_LABELS.get(str(dtype), "Disk"),
                "removable": dtype == 2,
                "size": size_txt,
            }
        return drives

    def _poll_drives(self) -> None:
        if not self._api_ready:
            return
        current = self._enum_drives()
        if self._drives is None:
            self._drives = current
            return
        for root, info in current.items():
            if root in self._drives:
                continue
            parts = [info["kind"]]
            if info["size"]:
                parts.append(info["size"])
            self._emit(
                "usb", "usb_connected",
                f"{'USB / çıkarılabilir disk' if info['removable'] else 'Disk'} takıldı: {info['label']} ({root})",
                " • ".join(parts), app_name=info["label"],
            )
        for root, info in self._drives.items():
            if root in current:
                continue
            self._emit(
                "usb", "usb_disconnected",
                f"{'USB / çıkarılabilir disk' if info['removable'] else 'Disk'} çıkarıldı: {info['label']} ({root})",
                info["kind"], app_name=info["label"],
            )
        self._drives = current

    # ------------------------------------------------------- kurulu programlar
    @staticmethod
    def _scan_programs() -> dict[str, dict]:
        if not IS_WINDOWS:
            return {}
        import winreg

        result: dict[str, dict] = {}
        locations = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY, "HKLM64"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY, "HKLM32"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0, "HKCU"),
        ]
        skip_prefixes = ("update for", "security update", "hotfix", "kb")

        for hive, subpath, view, tag in locations:
            try:
                root = winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with root:
                index = 0
                while True:
                    try:
                        sub = winreg.EnumKey(root, index)
                        index += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(root, sub, 0, winreg.KEY_READ | view) as key:
                            def val(name):
                                try:
                                    return winreg.QueryValueEx(key, name)[0]
                                except OSError:
                                    return None

                            display = val("DisplayName")
                            if not display:
                                continue
                            display = str(display).strip()
                            if not display or display.lower().startswith(skip_prefixes):
                                continue
                            if val("SystemComponent") == 1 or val("ParentKeyName"):
                                continue
                            result[f"{tag}|{sub}"] = {
                                "name": display,
                                "version": str(val("DisplayVersion") or "").strip(),
                                "publisher": str(val("Publisher") or "").strip(),
                            }
                    except OSError:
                        continue
        return result

    def _poll_programs(self) -> None:
        if not IS_WINDOWS:
            return
        snapshot = self._scan_programs()
        stored = self.store.get_meta("program_snapshot")
        if stored is None:
            self.store.set_meta("program_snapshot", json.dumps(snapshot, ensure_ascii=False))
            return
        try:
            old = json.loads(stored)
        except ValueError:
            old = {}
        if not isinstance(old, dict):
            old = {}
        if not snapshot and old:
            return  # geçici okuma hatası: toplu "kaldırıldı" kaydı üretme
        old_by_name = {
            v.get("name"): v for v in old.values() if isinstance(v, dict) and v.get("name")
        }
        new_by_name = {v["name"]: v for v in snapshot.values()}

        for name, info in new_by_name.items():
            if name in old_by_name:
                continue
            detail_parts = []
            if info.get("version"):
                detail_parts.append(f"Sürüm {info['version']}")
            if info.get("publisher"):
                detail_parts.append(info["publisher"])
            self._emit(
                "apps", "app_installed", f"Program kuruldu: {name}",
                " • ".join(detail_parts), app_name=name,
            )
        for name, info in old_by_name.items():
            if name in new_by_name:
                continue
            detail = ""
            if info.get("version"):
                detail = f"Sürüm {info['version']}"
            self._emit(
                "apps", "app_uninstalled", f"Program kaldırıldı: {name}",
                detail, app_name=name,
            )

        self.store.set_meta("program_snapshot", json.dumps(snapshot, ensure_ascii=False))
