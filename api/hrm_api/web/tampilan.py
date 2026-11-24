"""Template Jinja, format angka dan tanggal Indonesia, ikon, render() dan alihkan()."""
import json
import secrets
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

WIB = ZoneInfo("Asia/Jakarta")
AKAR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(AKAR / "templates"))
COOKIE_CSRF = "hrm_csrf"
COOKIE_FLASH = "hrm_flash"

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]


def _titik(teks):
    # 1,234.5 (gaya Inggris) -> 1.234,5 (gaya Indonesia)
    return teks.replace(",", "\0").replace(".", ",").replace("\0", ".")


def rupiah(n):
    if n is None:
        return "–"
    n = int(n)
    return ("−" if n < 0 else "") + "Rp" + _titik(f"{abs(n):,}")


def angka(n):
    f = float(n or 0)
    return _titik(f"{f:,.1f}" if f % 1 else f"{int(f):,}")


def _wib(x):
    return x.astimezone(WIB) if isinstance(x, datetime) else x


def tgl(x):
    x = _wib(x)
    return f"{x.day} {BULAN[x.month - 1][:3]}"


def tgl_panjang(x):
    x = _wib(x)
    return f"{HARI[x.weekday()]}, {x.day} {BULAN[x.month - 1]} {x.year}"


def hari_singkat(x):
    return HARI[_wib(x).weekday()][:3]


def jam(x):
    if x is None:
        return "--.--"
    x = _wib(x)
    return f"{x.hour:02d}.{x.minute:02d}"


def salam():
    h = datetime.now(WIB).hour
    return "pagi" if h < 11 else "siang" if h < 15 else "sore" if h < 18 else "malam"


def inisial(nama):
    bagian = (nama or "?").split()
    return (bagian[0][0] + (bagian[1][0] if len(bagian) > 1 else "")).upper()


def lajur(kunci):
    return sum(map(ord, kunci or "")) % 6 + 1


NAMA_MODUL = {"CRM": "CRM", "SCM": "SCM", "FINANCE": "Finance", "SEMUA": "Semua modul"}


def nama_modul(kode):
    return NAMA_MODUL.get(kode, kode)


STATUS = {
    "DIAJUKAN": ("warn", "Menunggu"), "DISETUJUI_TAHAP_1": ("warn", "Menunggu Manajer HR"),
    "DISETUJUI": ("ok", "Disetujui"), "DITOLAK": ("bad", "Ditolak"), "DIBATALKAN": ("", "Dibatalkan"),
    "HADIR": ("ok", "Hadir"), "TERLAMBAT": ("warn", "Terlambat"), "SETENGAH_HARI": ("warn", "Setengah hari"),
    "ALPA": ("bad", "Alpa"), "CUTI": ("leave", "Cuti"), "SAKIT": ("leave", "Sakit"), "IZIN": ("leave", "Izin"),
    "LIBUR": ("", "Libur"), "BELUM": ("", "Belum absen"),
    "MENUNGGU": ("info", "Menunggu"), "TERKIRIM": ("ok", "Terkirim"), "DIPROSES": ("ok", "Diproses"),
    "GAGAL": ("bad", "Gagal"), "DEAD_LETTER": ("bad", "Gagal permanen"), "DIABAIKAN": ("", "Dobel, diabaikan"),
    "DRAFT": ("", "Draf"), "CALCULATED": ("info", "Dihitung"), "HR_APPROVED": ("ok", "Disetujui HR"),
    "FINANCE_APPROVED": ("ok", "Disetujui Finance"), "PAID": ("ok", "Dibayar"), "LOCKED": ("", "Dikunci"),
}


def status(kode):
    return STATUS.get(kode, ("", (kode or "").replace("_", " ").capitalize()))


IKON = {
    "home": '<path d="M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "cal": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "leave": '<path d="M12 21c4.4-2.2 7-5.6 7-10a7 7 0 0 0-14 0c0 4.4 2.6 7.8 7 10z"/><path d="M12 7v4l2.5 1.5"/>',
    "money": '<rect x="3" y="6" width="18" height="12" rx="2.5"/><circle cx="12" cy="12" r="2.6"/><path d="M6.5 9.5v.01M17.5 14.5v.01"/>',
    "check": '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    "users": '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20c.4-3.6 3-6 6.5-6s6.1 2.4 6.5 6"/><path d="M16 5a3.5 3.5 0 0 1 0 7M21.5 20c-.3-2.6-1.8-4.6-4-5.5"/>',
    "doc": '<path d="M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8z"/><path d="M14 3.5V8h4.5M9 13h6M9 16.5h4"/>',
    "badge": '<circle cx="12" cy="9" r="5.5"/><path d="m8.5 13.5-1.5 7 5-2.5 5 2.5-1.5-7"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="m11 12 8.5-8.5M16.5 6.5 19 9M14 9l2 2"/>',
    "team": '<circle cx="12" cy="8" r="3"/><circle cx="5.5" cy="10.5" r="2.2"/><circle cx="18.5" cy="10.5" r="2.2"/><path d="M7 20c.3-3 2.3-5 5-5s4.7 2 5 5M2 19c.2-2 1.5-3.4 3.5-3.4M22 19c-.2-2-1.5-3.4-3.5-3.4"/>',
    "slider": '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
    "pin": '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>',
    "chev": '<path d="m9 6 6 6-6 6"/>',
    "down": '<path d="m6 9 6 6 6-6"/>',
    "ok": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "send": '<path d="M21 3 10 14M21 3l-7 18-4-7-7-4z"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.6-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5L20 16M20 20v-4h-4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h10"/>',
    "keluar": '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>',
    "panel": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/>',
}


def ikon(nama, kelas=""):
    return Markup(f'<svg class="{kelas}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                  f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                  f'{IKON[nama]}</svg>')


def logo():
    return Markup('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
                  'stroke-linecap="round" aria-hidden="true"><path d="M5 8.5a10 10 0 0 1 14 0M8 12a5.6 5.6 0 0 1 8 0"/>'
                  '<circle cx="12" cy="16" r="1.6" fill="currentColor" stroke="none"/></svg>')


templates.env.globals.update(
    rupiah=rupiah, angka=angka, tgl=tgl, tgl_panjang=tgl_panjang, hari_singkat=hari_singkat, jam=jam,
    salam=salam, inisial=inisial, lajur=lajur, status=status, ikon=ikon, logo=logo, nama_modul=nama_modul)


def hari_ini(request):
    """Tanggal kerja. HARI_DEMO di .env dipakai untuk demo dan tes dengan data contoh."""
    v = request.app.state.cfg.get("HARI_DEMO")
    return date.fromisoformat(v) if v else datetime.now(WIB).date()


def render(request, nama, status=200, **ctx):
    from . import kueri, menu  # ditunda supaya tidak melingkar

    csrf = request.cookies.get(COOKIE_CSRF) or secrets.token_urlsafe(24)
    p = getattr(request.state, "pengguna", None)
    flash = request.cookies.get(COOKIE_FLASH)
    aktif = ctx.pop("aktif", None)
    isi = {"pengguna": p, "csrf": csrf, "flash": unquote(flash) if flash else None, "aktif": aktif,
           "judul_halaman": ctx.get("judul") or (menu.cari(aktif).label if aktif else "")}
    if p:
        daftar = menu.menu_untuk(p.peran)
        isi.update(
            nav=menu.grup_menu(p.peran), tab=menu.tab_hp(p.peran), peran_label=menu.label_peran(p.peran),
            angka_menu=kueri.angka_menu(p),
            menu_json=Markup(json.dumps([{"label": m.label, "url": m.url, "ikon": str(ikon(m.ikon))}
                                         for m in daftar]).replace("</", "<\\/")))
    isi.update(ctx)
    resp = templates.TemplateResponse(request, nama, isi, status_code=status)
    if COOKIE_CSRF not in request.cookies:
        resp.set_cookie(COOKIE_CSRF, csrf, httponly=True, samesite="lax", path="/",
                        secure=request.url.scheme == "https")
    if flash:
        resp.delete_cookie(COOKIE_FLASH, path="/")
    return resp


def alihkan(url, flash=None):
    resp = RedirectResponse(url, status_code=303)
    if flash:
        resp.set_cookie(COOKIE_FLASH, quote(flash), max_age=30, path="/", samesite="lax")
    return resp
