"""CSV ve okunabilir HTML rapor üretimi.

Raporlar seçilen tarih aralığındaki yerel kayıtlardan üretilir.
Dosyalar yalnızca kullanıcının seçtiği yere yazılır; ağ kullanılmaz.
"""

from __future__ import annotations

import csv
import html
import os
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from . import APP_NAME, OWNER, VERSION
from .eventmeta import CATEGORY_LABELS, EVENT_TYPES, meta_for

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]


def tr_date(d: date) -> str:
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}"


def tr_date_long(d: date) -> str:
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}, {GUNLER[d.weekday()]}"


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


def _parse_ts(ts: str) -> datetime:
    try:
        return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return datetime.fromtimestamp(0)


def _row_time(row: dict) -> str:
    return _parse_ts(row["ts"]).strftime("%H:%M:%S")


def _row_date(row: dict) -> date:
    return _parse_ts(row["ts"]).date()


def _prepare(store, start: date, end: date, hide_apps) -> list[dict]:
    max_rows = 20000
    return store.query(
        start=start,
        end=end,
        hide_apps=hide_apps,
        limit=max_rows,
        offset=0,
        newest_first=False,
    )


# ----------------------------------------------------------------------- CSV
def export_csv(store, start: date, end: date, path: str | os.PathLike, hide_apps=None) -> int:
    rows = _prepare(store, start, end, hide_apps)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig + noktalı virgül: Türkçe Excel'de doğru açılır.
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(["Tarih", "Saat", "Kategori", "Tür", "Uygulama", "Başlık", "Detay"])
        for r in rows:
            dt = _parse_ts(r["ts"])
            meta = meta_for(r["type"])
            writer.writerow([
                dt.strftime("%d.%m.%Y"),
                dt.strftime("%H:%M:%S"),
                CATEGORY_LABELS.get(r["category"], r["category"]),
                meta["label"],
                r.get("app_name") or "",
                r.get("title") or "",
                (r.get("detail") or "").replace("\n", " • "),
            ])
    return len(rows)


# ---------------------------------------------------------------------- HTML
CSS = """
:root { --ink:#1c1730; --muted:#5d5878; --line:#e6e1f4; --accent:#6c4cf1; --glass:#ffffff; }
* { box-sizing: border-box; }
body { margin:0; padding:0; background:#f3f0fb; color:var(--ink);
  font-family: "Segoe UI", system-ui, -apple-system, Arial, sans-serif; line-height:1.45; }
.wrap { max-width: 1080px; margin: 0 auto; padding: 28px 20px 48px; }
.hero { border-radius: 22px; padding: 28px 30px; color:#fff; position:relative; overflow:hidden;
  background: radial-gradient(1200px 400px at 10% -20%, #7b5cff 0%, transparent 60%),
              radial-gradient(700px 300px at 100% 0%, #22d3ee55 0%, transparent 60%),
              linear-gradient(135deg,#1a1236 0%, #24164d 50%, #141029 100%);
  box-shadow: 0 18px 40px rgba(35, 20, 90, .22); }
.hero h1 { margin:0 0 6px; font-size: 28px; font-weight: 650; letter-spacing:.2px; }
.hero .owner { color:#cfc6ff; font-size:14px; }
.hero .range { margin-top:16px; display:inline-flex; gap:10px; align-items:center;
  background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.2);
  padding:8px 14px; border-radius:999px; font-size:14px; }
.hero .meta { margin-top:10px; font-size:12px; color:#aaa1d6; }
.cards { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px,1fr)); gap:12px; margin:20px 0 26px; }
.card { background:var(--glass); border:1px solid var(--line); border-radius:16px; padding:14px 16px;
  box-shadow: 0 6px 18px rgba(60,40,130,.06); }
.card .n { font-size:24px; font-weight:700; color:var(--accent); }
.card .l { font-size:12px; color:var(--muted); margin-top:2px; }
h2.day { margin:28px 0 10px; font-size:17px; font-weight:650; display:flex; align-items:center; gap:10px; }
h2.day::before { content:""; width:6px; height:20px; border-radius:3px; background:linear-gradient(#7b5cff,#22d3ee); }
table { width:100%; border-collapse:separate; border-spacing:0; background:#fff; border:1px solid var(--line);
  border-radius:16px; overflow:hidden; box-shadow:0 6px 20px rgba(60,40,130,.06); }
th { text-align:left; font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted);
  padding:10px 14px; background:#faf8ff; border-bottom:1px solid var(--line); }
td { padding:10px 14px; border-bottom:1px solid #f1eefb; font-size:13.5px; vertical-align:top; }
tr:last-child td { border-bottom:none; }
td.time { white-space:nowrap; font-variant-numeric: tabular-nums; color:#372f5c; font-weight:600; width:86px; }
td.type { white-space:nowrap; width:190px; }
.chip { display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px; font-size:12px;
  font-weight:600; white-space:nowrap; }
td.app { white-space:nowrap; color:#41396b; font-weight:600; font-size:12.5px; width:150px; overflow-wrap:anywhere; }
td.title { font-weight:600; color:#231c44; }
td.detail { color:var(--muted); font-size:12.5px; overflow-wrap:anywhere; }
.empty { text-align:center; color:var(--muted); padding:36px; background:#fff; border-radius:16px; border:1px solid var(--line); }
.foot { margin-top:30px; padding:16px 18px; border-radius:16px; background:#ece7fb; color:#4c4475; font-size:12px; }
.foot b { color:#2d2458; }
@media print { body { background:#fff; } .hero { box-shadow:none; } .cards,.card,table { box-shadow:none; } }
"""


def _esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def _hex_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    try:
        return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    except (ValueError, IndexError):
        return 185, 194, 230


def _mix_black(color: str, amount: float = 0.6) -> str:
    r, g, b = _hex_rgb(color)
    k = 1.0 - amount
    return f"rgb({int(r * k)},{int(g * k)},{int(b * k)})"


def build_html(store, start: date, end: date, hide_apps=None) -> str:
    rows = _prepare(store, start, end, hide_apps)
    counts_type = Counter(r["type"] for r in rows)
    now = datetime.now()
    generated = now.strftime("%d.%m.%Y %H:%M")

    cards = [
        (len(rows), "Toplam olay"),
        (counts_type.get("process_start", 0), "Uygulama açılışı"),
        (counts_type.get("process_stop", 0), "Uygulama kapanışı"),
        (counts_type.get("logon", 0) + counts_type.get("logoff", 0)
         + counts_type.get("lock", 0) + counts_type.get("unlock", 0), "Oturum / kilit olayı"),
        (counts_type.get("window", 0), "Pencere kaydı"),
        (counts_type.get("usb_connected", 0) + counts_type.get("usb_disconnected", 0), "USB / disk olayı"),
        (counts_type.get("app_installed", 0) + counts_type.get("app_uninstalled", 0), "Program değişikliği"),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="n">{_esc(n)}</div><div class="l">{_esc(lbl)}</div></div>'
        for n, lbl in cards
    )

    by_day: dict[date, list[dict]] = defaultdict(list)
    for r in rows:
        by_day[_row_date(r)].append(r)

    if not rows:
        body = '<div class="empty">Bu tarih aralığında kayıtlı olay yok.</div>'
    else:
        parts = []
        for day in sorted(by_day.keys(), reverse=True):
            day_rows = by_day[day]
            trs = []
            for r in day_rows:
                meta = meta_for(r["type"])
                color = meta["color"]
                r_i, g_i, b_i = _hex_rgb(color)
                chip_style = (
                    f"background:rgba({r_i},{g_i},{b_i},.16);"
                    f"color:{_mix_black(color, .62)};"
                    f"border:1px solid rgba({r_i},{g_i},{b_i},.42);"
                )
                detail = _esc(r.get("detail") or "").replace("\n", " • ")
                trs.append(
                    "<tr>"
                    f'<td class="time">{_esc(_row_time(r))}</td>'
                    f'<td class="type"><span class="chip" style="{chip_style}">'
                    f'{_esc(meta["icon"])} {_esc(meta["label"])}</span></td>'
                    f'<td class="app">{_esc(r.get("app_name") or "—")}</td>'
                    f'<td class="title">{_esc(r.get("title") or "")}</td>'
                    f'<td class="detail">{detail}</td>'
                    "</tr>"
                )
            parts.append(
                f'<h2 class="day">{_esc(tr_date_long(day))} '
                f'<span style="font-weight:400;color:#7a7398;font-size:13px">• {len(day_rows)} olay</span></h2>'
                '<table><thead><tr><th>Saat</th><th>Tür</th><th>Uygulama</th>'
                '<th>Başlık</th><th>Detay</th></tr></thead><tbody>'
                + "".join(trs)
                + "</tbody></table>"
            )
        body = "".join(parts)

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(APP_NAME)} — {tr_date(start)} – {tr_date(end)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <h1>{_esc(APP_NAME)} Raporu</h1>
    <div class="owner">Sahibi: {_esc(OWNER)}</div>
    <div class="range">📅 {_esc(tr_date(start))} – {_esc(tr_date(end))}</div>
    <div class="meta">Rapor oluşturma: {_esc(generated)} • {_esc(VERSION)} • Tamamen çevrimdışı, yerel kayıt</div>
  </section>
  <section class="cards">{cards_html}</section>
  {body}
  <div class="foot">
    <b>Gizlilik:</b> Bu kayıt yalnızca bu bilgisayarda tutulur. Şifreler, tuş vuruşları, panoya kopyalananlar
    ve diğer uygulamalara girilen içerikler kaydedilmez. Ekran görüntüsü alınmaz. Uygulama hiçbir veriyi
    yerel ağa veya internete göndermez.
  </div>
</div>
</body>
</html>
"""


def export_html(store, start: date, end: date, path: str | os.PathLike, hide_apps=None) -> int:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    html_text = build_html(store, start, end, hide_apps)
    out.write_text(html_text, encoding="utf-8")
    return len(_prepare(store, start, end, hide_apps))
