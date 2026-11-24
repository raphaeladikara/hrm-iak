# Fondasi Dashboard HRMS - Rencana Implementasi

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aplikasi web HRMS (login, menu per peran, beranda 5 peran, Akun & peran, Integrasi modul) yang disajikan FastAPI yang sama dengan API integrasi, sesuai mockup `mockup/fondasi.html`.

**Architecture:** Router web (Jinja2, path `/`) dipasang berdampingan dengan router API (`/api/v1`) di `create_app()`. Sesi web memakai cookie JWT ber-`aud="web"` yang dicek ulang ke `hrm.pengguna` setiap request. Satu daftar `menu.MENU` menentukan sidebar, tab bar HP, Ctrl K, dan hak akses. Beranda hanya membaca data lewat `web/kueri.py`.

**Tech Stack:** Python 3.11, FastAPI 0.115, Jinja2, psycopg 3, PyJWT, PostgreSQL (Supabase), pytest, pgserver (PostgreSQL sementara untuk tes).

Spec: [`docs/superpowers/specs/2026-11-24-fondasi-dashboard-design.md`](../specs/2026-11-24-fondasi-dashboard-design.md)

Semua perintah dijalankan dari folder `api/` di PowerShell, kecuali disebut lain.

---

## Peta file

| File | Tugas |
|---|---|
| `api/requirements.txt` | tambah `jinja2`, `python-multipart` |
| `api/requirements-dev.txt` (baru) | `pgserver`, `tzdata` untuk tes lokal |
| `api/scripts/uji_lokal.py` (baru) | nyalakan PostgreSQL sementara, muat `supabase/01-06`, jalankan pytest |
| `api/scripts/ambil_font.py` (baru) | unduh Manrope dan JetBrains Mono ke `static/font` |
| `api/hrm_api/config.py` | `HARI_DEMO`, `DEMO`, `DEMO_PASSWORD` |
| `api/hrm_api/errors.py` | galat path web dijawab HTML |
| `api/hrm_api/__init__.py` | panggil `pasang_web(app)` |
| `api/hrm_api/cli.py` | perintah `buat-akun`, `akun-demo` |
| `api/hrm_api/web/__init__.py` | `pasang_web`, halaman galat |
| `api/hrm_api/web/tampilan.py` | Jinja, format Indonesia, ikon, `render()`, `alihkan()` |
| `api/hrm_api/web/sesi.py` | hash password, token sesi, pembatas login |
| `api/hrm_api/web/menu.py` | daftar menu, peran, beranda per peran |
| `api/hrm_api/web/kueri.py` | semua query database untuk web |
| `api/hrm_api/web/akses.py` | dependency `pengguna_aktif`, `butuh_menu`, `cek_csrf` |
| `api/hrm_api/web/halaman_masuk.py` | `/masuk`, `/keluar` |
| `api/hrm_api/web/beranda.py` | `/` |
| `api/hrm_api/web/placeholder.py` | halaman modul yang belum dibangun |
| `api/hrm_api/web/akun.py` | `/akun` |
| `api/hrm_api/web/integrasi.py` | `/integrasi` |
| `api/hrm_api/templates/*.html` | kerangka, komponen, halaman |
| `api/hrm_api/static/app.css`, `app.js`, `wave.js`, `font/` | tampilan |
| `api/tests/test_web_unit.py` (baru) | tes tanpa database |
| `api/tests/test_web.py` (baru) | tes dengan database |
| `supabase/06_data_contoh.sql` | tambah EMP-0010 Lina Rahma |

Catatan terhadap spec: menu Manajer HR "Payroll" memakai entri yang sama dengan Staf Payroll ("Periode payroll", grup Payroll), supaya satu URL hanya punya satu entri menu. Dua menu yang labelnya kembar untuk orang yang sama diberi nama berbeda: "Slip semua karyawan" (Staf Payroll) dan "Pengajuan cuti & lembur" (Staf HR). Halaman galat memakai satu template `galat.html` untuk 400/403/404/500.

---

### Task 1: Alat tes lokal dan ketergantungan

**Files:**
- Modify: `api/requirements.txt`
- Create: `api/requirements-dev.txt`, `api/scripts/uji_lokal.py`

- [ ] **Step 1: Tambah ketergantungan**

`api/requirements.txt` jadi:

```
fastapi==0.115.12
uvicorn==0.34.2
psycopg[binary,pool]==3.2.9
pyjwt==2.10.1
python-dotenv==1.1.0
requests==2.32.3
jinja2==3.1.6
python-multipart==0.0.20
pytest==8.3.5
httpx==0.28.1
```

`api/requirements-dev.txt`:

```
-r requirements.txt
pgserver==0.1.4
tzdata
```

- [ ] **Step 2: Tulis `api/scripts/uji_lokal.py`**

```python
"""Jalankan semua tes dengan PostgreSQL sementara (tanpa Docker, tanpa menyentuh Supabase).

    .venv\\Scripts\\pip install -r requirements-dev.txt
    .venv\\Scripts\\python scripts\\uji_lokal.py            semua tes
    .venv\\Scripts\\python scripts\\uji_lokal.py -k web     argumen diteruskan ke pytest
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pgserver
import psycopg
import tzdata

API = Path(__file__).resolve().parent.parent
SQL = API.parent / "supabase"


def pasang_zona_waktu():
    # Build pgserver untuk Windows tidak membawa data zona waktu, padahal skema memakai
    # 'Asia/Jakarta'. Datanya disalin dari paket tzdata (formatnya sama).
    tujuan = Path(pgserver.__file__).parent / "pginstall" / "share" / "postgresql" / "timezone"
    if not tujuan.exists():
        shutil.copytree(Path(tzdata.__file__).parent / "zoneinfo", tujuan)


def main():
    pasang_zona_waktu()
    data = Path(tempfile.mkdtemp(prefix="hrm_uji_"))
    srv = pgserver.get_server(data, cleanup_mode="stop")
    try:
        dasar = srv.get_uri()
        with psycopg.connect(dasar, autocommit=True) as c:
            c.execute("create database hrm_test")
        uri = dasar.rsplit("/", 1)[0] + "/hrm_test"
        with psycopg.connect(uri, autocommit=True) as c:
            for f in sorted(SQL.glob("0[1-6]_*.sql")):
                c.execute(f.read_text(encoding="utf-8"))
                print("dimuat", f.name)
        env = dict(os.environ, TEST_DATABASE_URL=uri)
        hasil = subprocess.run([sys.executable, "-m", "pytest", "-q", *sys.argv[1:]], cwd=API, env=env)
        sys.exit(hasil.returncode)
    finally:
        srv.cleanup()


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Pasang dan jalankan tes yang sudah ada**

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python scripts\uji_lokal.py
```

Expected: `dimuat 01_skema.sql` sampai `06_data_contoh.sql`, lalu `17 passed`.

- [ ] **Step 4: Commit**

```powershell
git add requirements.txt requirements-dev.txt scripts/uji_lokal.py
git commit -m "Tambah alat tes lokal dengan PostgreSQL sementara"
```

---

### Task 2: Sesi, password, dan pembatas login

**Files:**
- Create: `api/hrm_api/web/__init__.py` (kosong dulu), `api/hrm_api/web/sesi.py`
- Test: `api/tests/test_web_unit.py`

- [ ] **Step 1: Tulis tes yang gagal**

`api/tests/test_web_unit.py`:

```python
"""Tes bagian web yang tidak butuh database."""
import jwt

from hrm_api.web import sesi

KUNCI = "k" * 40


def test_hash_password_bisa_dicek():
    h = sesi.hash_password("rahasia123")
    assert h.startswith("scrypt$")
    assert sesi.cek_password("rahasia123", h)
    assert not sesi.cek_password("salah", h)
    assert not sesi.cek_password("apa saja", "bukan-hash")


def test_hash_beda_tiap_kali():
    assert sesi.hash_password("sama") != sesi.hash_password("sama")


def test_token_sesi_bolak_balik():
    t = sesi.buat_token_sesi(7, KUNCI)
    assert sesi.baca_token_sesi(t, KUNCI) == 7
    assert sesi.baca_token_sesi(t, "x" * 40) is None
    assert sesi.baca_token_sesi("bukan-token", KUNCI) is None


def test_token_sesi_kedaluwarsa():
    t = sesi.buat_token_sesi(7, KUNCI, sekarang=1000)
    assert sesi.baca_token_sesi(t, KUNCI) is None


def test_token_api_tidak_bisa_jadi_sesi():
    api = jwt.encode({"iss": "hrm", "sub": "CRM", "scope": "employees:read", "exp": 9999999999},
                     KUNCI, algorithm="HS256")
    assert sesi.baca_token_sesi(api, KUNCI) is None


def test_pembatas_menahan_setelah_lima_gagal():
    b = sesi.PembatasLogin()
    for i in range(4):
        b.catat_gagal("rina", sekarang=100 + i)
    assert b.boleh("rina", sekarang=104)
    b.catat_gagal("rina", sekarang=105)
    assert not b.boleh("rina", sekarang=106)
    assert b.boleh("rina", sekarang=106 + 600)
    assert b.boleh("teguh", sekarang=106)


def test_pembatas_hanya_menghitung_sepuluh_menit_terakhir():
    b = sesi.PembatasLogin()
    for i in range(5):
        b.catat_gagal("rina", sekarang=i * 200)
    assert b.boleh("rina", sekarang=1000)
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: FAIL, `ModuleNotFoundError: No module named 'hrm_api.web'`.

- [ ] **Step 3: Implementasi**

Buat `api/hrm_api/web/__init__.py` kosong (diisi di Task 6). Lalu `api/hrm_api/web/sesi.py`:

```python
"""Password, token sesi web, dan pembatas percobaan login."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

import jwt

COOKIE_SESI = "hrm_sesi"
AUD = "web"
ISS = "hrm-web"
DURASI_DETIK = 8 * 3600
_N, _R, _P = 2 ** 14, 8, 1


def hash_password(password):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${h.hex()}"


def cek_password(password, tersimpan):
    try:
        _, n, r, p, salt, h = tersimpan.split("$")
        hitung = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                                n=int(n), r=int(r), p=int(p), dklen=len(h) // 2)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(hitung.hex(), h)


def buat_token_sesi(pengguna_id, secret, sekarang=None):
    t = int(sekarang if sekarang is not None else time.time())
    klaim = {"sub": str(pengguna_id), "aud": AUD, "iss": ISS, "iat": t, "exp": t + DURASI_DETIK}
    return jwt.encode(klaim, secret, algorithm="HS256")


def baca_token_sesi(token, secret):
    """Kembalikan pengguna_id, atau None kalau token tidak sah, kedaluwarsa, atau token API."""
    try:
        klaim = jwt.decode(token, secret, algorithms=["HS256"], audience=AUD, issuer=ISS)
        return int(klaim["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


class PembatasLogin:
    """Tahan username setelah `batas` kali gagal dalam `jendela` detik, selama `tahan` detik.
    Disimpan di memori proses: cukup untuk satu server di laptop."""

    def __init__(self, batas=5, jendela=600, tahan=600):
        self.batas, self.jendela, self.tahan = batas, jendela, tahan
        self.gagal = defaultdict(deque)
        self.ditahan = {}

    def boleh(self, username, sekarang=None):
        now = time.monotonic() if sekarang is None else sekarang
        sampai = self.ditahan.get(username)
        return not (sampai and now < sampai)

    def catat_gagal(self, username, sekarang=None):
        now = time.monotonic() if sekarang is None else sekarang
        q = self.gagal[username]
        q.append(now)
        while q and now - q[0] > self.jendela:
            q.popleft()
        if len(q) >= self.batas:
            self.ditahan[username] = now + self.tahan
            q.clear()

    def reset(self, username):
        self.gagal.pop(username, None)
        self.ditahan.pop(username, None)
```

- [ ] **Step 4: Jalankan, pastikan lolos**

```powershell
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: `7 passed`.

- [ ] **Step 5: Commit**

```powershell
git add hrm_api/web/__init__.py hrm_api/web/sesi.py tests/test_web_unit.py
git commit -m "Tambah hash password, token sesi web, dan pembatas login"
```

---

### Task 3: Daftar menu dan peran

**Files:**
- Create: `api/hrm_api/web/menu.py`
- Test: `api/tests/test_web_unit.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

Tambahkan ke `api/tests/test_web_unit.py`:

```python
from hrm_api.web import menu

SEMUA_PERAN = ["KARYAWAN", "ATASAN", "STAF_HR", "STAF_PAYROLL", "MANAJER_HR", "ADMIN_SISTEM"]


def kunci(peran):
    return [m.kunci for m in menu.menu_untuk(frozenset(peran))]


def test_menu_karyawan():
    assert kunci({"KARYAWAN"}) == ["beranda", "absen", "jadwal", "cuti_saya", "slip"]


def test_menu_dua_peran_digabung():
    k = kunci({"KARYAWAN", "ATASAN"})
    assert "absen" in k and "persetujuan" in k and "tim" in k
    assert k.count("beranda") == 1


def test_beranda_mengikuti_prioritas():
    assert menu.beranda_untuk(frozenset({"KARYAWAN", "ATASAN"})) == "atasan"
    assert menu.beranda_untuk(frozenset({"KARYAWAN", "MANAJER_HR"})) == "manajer_hr"
    assert menu.beranda_untuk(frozenset({"ADMIN_SISTEM"})) == "integrasi"
    assert menu.beranda_untuk(frozenset()) is None


def test_url_dan_kunci_menu_unik():
    assert len({m.url for m in menu.MENU}) == len(menu.MENU)
    assert len({m.kunci for m in menu.MENU}) == len(menu.MENU)


def test_tab_hp_hanya_berisi_menu_yang_boleh():
    for p in SEMUA_PERAN:
        peran = frozenset({p})
        boleh = set(kunci(peran))
        assert {m.kunci for m in menu.tab_hp(peran)} <= boleh


def test_grup_menu_urut():
    grup = [g for g, _ in menu.grup_menu(frozenset({"KARYAWAN", "STAF_HR"}))]
    assert grup == ["", "Saya", "Kelola", "Sistem"]
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: FAIL, `ImportError: cannot import name 'menu'`.

- [ ] **Step 3: Implementasi `api/hrm_api/web/menu.py`**

```python
"""Satu-satunya daftar menu. Sidebar, tab bar HP, Ctrl K, dan pengecekan akses dibaca dari sini.

Menambah halaman modul: tambah satu Menu di MENU (kosongkan `rencana` kalau halamannya sudah
dibangun), lalu buat route dengan Depends(butuh_menu("<kunci>")).
"""
from dataclasses import dataclass

SEMUA = frozenset({"KARYAWAN", "ATASAN", "STAF_HR", "STAF_PAYROLL", "MANAJER_HR", "ADMIN_SISTEM"})


@dataclass(frozen=True)
class Menu:
    kunci: str
    label: str
    ikon: str
    url: str
    peran: frozenset
    grup: str = ""
    hitung: str | None = None      # nama penghitung di kueri.HITUNG
    rencana: tuple = ()            # berisi = halaman belum dibangun, tampil sebagai placeholder

    @property
    def placeholder(self):
        return bool(self.rencana)


def _m(kunci, label, ikon, url, peran, grup="", hitung=None, rencana=()):
    return Menu(kunci, label, ikon, url, frozenset(peran), grup, hitung, tuple(rencana))


MENU = [
    _m("beranda", "Beranda", "home", "/", SEMUA),
    _m("absen", "Absensi saya", "clock", "/absensi-saya", {"KARYAWAN"}, "Saya",
       rencana=("Absen masuk dan pulang", "Riwayat absen per bulan", "Ajukan koreksi absen")),
    _m("jadwal", "Jadwal shift", "cal", "/jadwal-saya", {"KARYAWAN"}, "Saya",
       rencana=("Kalender shift per minggu dan per bulan",)),
    _m("cuti_saya", "Cuti & lembur", "leave", "/cuti-saya", {"KARYAWAN"}, "Saya",
       rencana=("Ajukan cuti, izin, sakit, dan lembur", "Status pengajuan dan saldo cuti")),
    _m("slip", "Slip gaji", "money", "/slip-saya", {"KARYAWAN"}, "Saya",
       rencana=("Daftar slip per bulan", "Unduh slip dalam PDF")),
    _m("persetujuan", "Persetujuan", "check", "/persetujuan", {"ATASAN"}, "Tim saya", "antrean_atasan",
       rencana=("Antrean cuti, izin, dan lembur dari tim", "Setujui atau tolak dengan alasan")),
    _m("tim", "Kehadiran tim", "team", "/tim", {"ATASAN"}, "Tim saya",
       rencana=("Kehadiran harian dan rekap bulanan tim",)),
    _m("keputusan", "Menunggu saya", "check", "/keputusan", {"MANAJER_HR"}, "Persetujuan", "keputusan_manajer",
       rencana=("Persetujuan payroll", "Cuti tahap 2, kontrak, dan sanksi")),
    _m("karyawan", "Karyawan", "users", "/karyawan", {"STAF_HR", "MANAJER_HR"}, "Kelola",
       rencana=("Daftar dan profil karyawan", "Tambah karyawan, ubah jabatan, offboarding")),
    _m("absensi", "Absensi & shift", "clock", "/absensi", {"STAF_HR"}, "Kelola",
       rencana=("Jadwal shift semua karyawan", "Periksa koreksi absen")),
    _m("cuti", "Pengajuan cuti & lembur", "leave", "/cuti", {"STAF_HR"}, "Kelola", "cuti_menunggu",
       rencana=("Semua pengajuan cuti dan lembur", "Saldo cuti per karyawan")),
    _m("kinerja", "Kinerja & sertifikat", "badge", "/kinerja", {"STAF_HR", "MANAJER_HR"}, "Kelola",
       rencana=("Penilaian kinerja", "Sertifikat dan masa berlakunya", "Catatan disiplin")),
    _m("rekrut", "Rekrutmen", "doc", "/rekrutmen", {"STAF_HR"}, "Kelola",
       rencana=("Pelamar dan tahap seleksi", "Onboarding karyawan baru")),
    _m("payroll", "Periode payroll", "money", "/payroll", {"STAF_PAYROLL", "MANAJER_HR"}, "Payroll",
       rencana=("Daftar periode payroll", "Hitung, periksa, dan setujui payroll")),
    _m("komponen", "Komponen gaji", "slider", "/komponen-gaji", {"STAF_PAYROLL"}, "Payroll",
       rencana=("Komponen pendapatan, potongan, dan beban perusahaan",)),
    _m("slip_semua", "Slip semua karyawan", "doc", "/slip", {"STAF_PAYROLL"}, "Payroll",
       rencana=("Slip gaji semua karyawan per periode",)),
    _m("integrasi", "Integrasi modul", "link", "/integrasi", {"STAF_HR", "MANAJER_HR", "ADMIN_SISTEM"},
       "Sistem", "event_gagal"),
    _m("akun", "Akun & peran", "key", "/akun", {"STAF_HR", "MANAJER_HR", "ADMIN_SISTEM"}, "Sistem"),
]

URUTAN_GRUP = ["", "Saya", "Tim saya", "Persetujuan", "Kelola", "Payroll", "Sistem"]
PRIORITAS = ["MANAJER_HR", "STAF_PAYROLL", "STAF_HR", "ADMIN_SISTEM", "ATASAN", "KARYAWAN"]
BERANDA = {"MANAJER_HR": "manajer_hr", "STAF_PAYROLL": "staf_payroll", "STAF_HR": "staf_hr",
           "ADMIN_SISTEM": "integrasi", "ATASAN": "atasan", "KARYAWAN": "karyawan"}
LABEL_PERAN = {"KARYAWAN": "Karyawan", "ATASAN": "Atasan", "STAF_HR": "Staf HR",
               "STAF_PAYROLL": "Staf Payroll", "MANAJER_HR": "Manajer HR", "ADMIN_SISTEM": "Admin sistem"}
TAB_HP = {
    "karyawan": ["beranda", "absen", "cuti_saya", "slip"],
    "atasan": ["beranda", "persetujuan", "tim", "absen"],
    "staf_hr": ["beranda", "karyawan", "cuti", "integrasi"],
    "staf_payroll": ["beranda", "payroll", "komponen", "slip_semua"],
    "manajer_hr": ["beranda", "keputusan", "payroll", "integrasi"],
    "integrasi": ["integrasi", "akun"],
}


def peran_utama(peran):
    return next((p for p in PRIORITAS if p in peran), None)


def beranda_untuk(peran):
    utama = peran_utama(peran)
    return BERANDA[utama] if utama else None


def label_peran(peran):
    return LABEL_PERAN.get(peran_utama(peran), "")


def menu_untuk(peran):
    return [m for m in MENU if m.peran & peran]


def grup_menu(peran):
    ms = menu_untuk(peran)
    return [(g, [m for m in ms if m.grup == g]) for g in URUTAN_GRUP if any(m.grup == g for m in ms)]


def tab_hp(peran):
    boleh = {m.kunci: m for m in menu_untuk(peran)}
    return [boleh[k] for k in TAB_HP.get(beranda_untuk(peran), []) if k in boleh]


def cari(kunci):
    return next(m for m in MENU if m.kunci == kunci)


def boleh(peran, kunci):
    return bool(cari(kunci).peran & peran)
```

- [ ] **Step 4: Jalankan, pastikan lolos**

```powershell
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: `13 passed`.

- [ ] **Step 5: Commit**

```powershell
git add hrm_api/web/menu.py tests/test_web_unit.py
git commit -m "Tambah daftar menu dan aturan peran"
```

---

### Task 4: Format tampilan dan ikon

**Files:**
- Create: `api/hrm_api/web/tampilan.py`, `api/hrm_api/templates/` (folder kosong dulu)
- Test: `api/tests/test_web_unit.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

```python
from datetime import date, datetime, time, timezone
from decimal import Decimal

from hrm_api.web import tampilan


def test_format_indonesia():
    assert tampilan.rupiah(6432209) == "Rp6.432.209"
    assert tampilan.rupiah(-327906) == "−Rp327.906"
    assert tampilan.angka(Decimal("4.00")) == "4"
    assert tampilan.angka(Decimal("1.5")) == "1,5"
    assert tampilan.tgl(date(2026, 11, 24)) == "24 Nov"
    assert tampilan.tgl_panjang(date(2026, 11, 24)) == "Selasa, 24 November 2026"
    assert tampilan.jam(time(8, 0)) == "08.00"
    assert tampilan.jam(datetime(2026, 11, 24, 0, 52, tzinfo=timezone.utc)) == "07.52"
    assert tampilan.hari_singkat(date(2026, 11, 24)) == "Sel"
    assert tampilan.inisial("Rina Marlina") == "RM"
    assert tampilan.inisial("Hendra") == "H"


def test_status_dan_ikon():
    assert tampilan.status("DISETUJUI") == ("ok", "Disetujui")
    assert tampilan.status("KODE_BARU") == ("", "Kode baru")
    assert "<svg" in tampilan.ikon("home")
    assert 1 <= tampilan.lajur("EMP-0042") <= 6
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: FAIL, `ImportError: cannot import name 'tampilan'`.

- [ ] **Step 3: Implementasi `api/hrm_api/web/tampilan.py`**

Buat folder `api/hrm_api/templates/` dan `api/hrm_api/static/` (kosong), lalu:

```python
"""Template Jinja, format angka dan tanggal Indonesia, ikon, render() dan alihkan()."""
import json
import secrets
from datetime import date, datetime, time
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
```

- [ ] **Step 4: Pasang jinja2 lalu jalankan tes**

```powershell
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pytest tests/test_web_unit.py -q
```

Expected: `15 passed`.

- [ ] **Step 5: Commit**

```powershell
git add hrm_api/web/tampilan.py tests/test_web_unit.py
git commit -m "Tambah format tampilan Indonesia, ikon, dan render template"
```

---

### Task 5: Data akun dan kueri pengguna

**Files:**
- Create: `api/hrm_api/web/kueri.py`
- Modify: `supabase/06_data_contoh.sql` (tambah di akhir file), `api/hrm_api/config.py`, `api/hrm_api/cli.py`, `api/.env.example`

- [ ] **Step 1: Tambah Lina Rahma ke data contoh**

Tambahkan di akhir `supabase/06_data_contoh.sql`:

```sql
-- Staf HR untuk akun demo dashboard. Aman dijalankan ulang di database yang sudah terisi.
insert into hrm.karyawan (karyawan_id, nama_lengkap, jabatan_id, area_id, atasan_id, email_kantor,
                          tgl_masuk, status_kerja, gaji_pokok, status_ptkp, nama_bank, nomor_rekening)
select 'EMP-0010', 'Lina Rahma', j.jabatan_id, a.area_id, 'EMP-0002', 'lina@telkonusa.test',
       date '2023-06-01', 'AKTIF', 6500000, 'TK/0', 'BANK CONTOH', '0000000010'
  from hrm.jabatan j, hrm.area_kerja a
 where j.nama_jabatan = 'Staf HR' and a.kode = 'AREA-JKT-HQ'
on conflict (karyawan_id) do nothing;
```

Catatan: trigger `trg_event_karyawan` ikut menulis event `employee.hired` ke outbox. Di Supabase asli event itu akan dicoba kirim ke alamat webhook di `.env`; selama alamat kelompok lain belum ada, event berakhir `DEAD_LETTER` dan bisa diabaikan.

- [ ] **Step 2: Tambah konfigurasi**

Di `api/hrm_api/config.py`, di dalam dict `cfg` setelah baris `"SECRET_HRM_DI": ...`, tambahkan:

```python
        # Tanggal kerja tetap untuk demo dan tes (YYYY-MM-DD). Kosong = tanggal hari ini.
        "HARI_DEMO": os.getenv("HARI_DEMO") or None,
        # DEMO=1 menampilkan daftar akun demo di halaman masuk.
        "DEMO": os.getenv("DEMO", "0") == "1",
        "DEMO_PASSWORD": os.getenv("DEMO_PASSWORD") or None,
```

Tambahkan di akhir `api/.env.example`:

```
# Dashboard web
# DEMO=1 menampilkan pilihan akun demo di halaman masuk. Matikan (0) kalau dipakai sungguhan.
DEMO=1
# Password akun demo (rina, teguh, lina, dimas, sari), dipakai perintah: py -m hrm_api.cli akun-demo
DEMO_PASSWORD=
# Tanggal kerja tetap untuk demo dengan data contoh, mis. 2026-11-24. Kosongkan untuk tanggal hari ini.
HARI_DEMO=
```

- [ ] **Step 3: Tulis `api/hrm_api/web/kueri.py`**

```python
"""Semua query database untuk dashboard web. Beranda hanya membaca."""
from dataclasses import dataclass
from datetime import timedelta

from .. import db
from .sesi import hash_password


# ---------- Pengguna dan akun ----------

@dataclass(frozen=True)
class Pengguna:
    pengguna_id: int
    karyawan_id: str
    username: str
    nama: str
    jabatan: str
    peran: frozenset


_SQL_PENGGUNA = """
select p.pengguna_id, p.karyawan_id, p.username, p.password_hash, p.is_aktif,
       k.nama_lengkap as nama, j.nama_jabatan as jabatan,
       coalesce(array_agg(r.nama_peran) filter (where r.nama_peran is not null), '{{}}') as peran
  from hrm.pengguna p
  join hrm.karyawan k using (karyawan_id)
  join hrm.jabatan j using (jabatan_id)
  left join hrm.pengguna_peran pp using (pengguna_id)
  left join hrm.peran r using (peran_id)
 where {kondisi}
 group by p.pengguna_id, k.nama_lengkap, j.nama_jabatan"""


def _jadi(row):
    return Pengguna(row["pengguna_id"], row["karyawan_id"], row["username"], row["nama"],
                    row["jabatan"], frozenset(row["peran"]))


def pengguna_login(username):
    """Baris lengkap termasuk password_hash dan is_aktif, untuk proses masuk."""
    return db.satu(_SQL_PENGGUNA.format(kondisi="p.username = lower(%s)"), (username,))


def pengguna_by_id(pengguna_id):
    row = db.satu(_SQL_PENGGUNA.format(kondisi="p.pengguna_id = %s and p.is_aktif"), (pengguna_id,))
    return _jadi(row) if row else None


def pengguna_demo(usernames):
    rows = db.semua(_SQL_PENGGUNA.format(kondisi="p.username = any(%s) and p.is_aktif"), (list(usernames),))
    urut = {u: i for i, u in enumerate(usernames)}
    return sorted((_jadi(r) for r in rows), key=lambda p: urut[p.username])


def catat_login(pengguna_id):
    db.satu("update hrm.pengguna set login_terakhir = now() where pengguna_id = %s returning 1", (pengguna_id,))


def _isi_peran(conn, pengguna_id, peran):
    conn.execute("delete from hrm.pengguna_peran where pengguna_id = %s", (pengguna_id,))
    conn.execute("""insert into hrm.pengguna_peran (pengguna_id, peran_id)
                    select %s, peran_id from hrm.peran where nama_peran = any(%s)""",
                 (pengguna_id, list(peran)))


def buat_akun(karyawan_id, username, password, peran):
    with db.transaksi() as conn:
        pid = conn.execute("""insert into hrm.pengguna (karyawan_id, username, password_hash)
                              values (%s, %s, %s) returning pengguna_id""",
                           (karyawan_id, username.lower(), hash_password(password))).fetchone()["pengguna_id"]
        _isi_peran(conn, pid, peran)
    return pid


def ubah_peran(pengguna_id, peran):
    with db.transaksi() as conn:
        _isi_peran(conn, pengguna_id, peran)


def ubah_status(pengguna_id, aktif):
    db.satu("update hrm.pengguna set is_aktif = %s where pengguna_id = %s returning 1", (aktif, pengguna_id))


def atur_password(pengguna_id, password):
    db.satu("update hrm.pengguna set password_hash = %s where pengguna_id = %s returning 1",
            (hash_password(password), pengguna_id))


def username_dipakai(username):
    return db.satu("select 1 from hrm.pengguna where username = lower(%s)", (username,)) is not None


def karyawan_punya_akun(karyawan_id):
    return db.satu("select 1 from hrm.pengguna where karyawan_id = %s", (karyawan_id,)) is not None


AKUN_DEMO = [
    ("EMP-0042", "rina", ["KARYAWAN"]),
    ("EMP-0007", "teguh", ["KARYAWAN", "ATASAN"]),
    ("EMP-0010", "lina", ["KARYAWAN", "STAF_HR"]),
    ("EMP-0003", "dimas", ["KARYAWAN", "STAF_PAYROLL"]),
    ("EMP-0002", "sari", ["KARYAWAN", "MANAJER_HR"]),
]


def buat_akun_demo(password):
    """Buat akun demo yang belum ada. Kembalikan daftar username yang baru dibuat."""
    dibuat = []
    for kid, username, peran in AKUN_DEMO:
        if karyawan_punya_akun(kid) or username_dipakai(username):
            continue
        if not db.satu("select 1 from hrm.karyawan where karyawan_id = %s", (kid,)):
            continue
        buat_akun(kid, username, password, peran)
        dibuat.append(username)
    return dibuat


def daftar_akun():
    return db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan,
               p.pengguna_id, p.username, p.is_aktif, p.login_terakhir,
               coalesce(array_agg(r.nama_peran order by r.peran_id)
                        filter (where r.nama_peran is not null), '{}') as peran
          from hrm.karyawan k
          join hrm.jabatan j using (jabatan_id)
          left join hrm.pengguna p using (karyawan_id)
          left join hrm.pengguna_peran pp using (pengguna_id)
          left join hrm.peran r using (peran_id)
         where k.status_kerja in ('ONBOARDING', 'PROBATION', 'AKTIF')
         group by k.karyawan_id, j.nama_jabatan, p.pengguna_id
         order by p.pengguna_id is null, k.nama_lengkap""")
```

Perhatikan `'{{}}'` di `_SQL_PENGGUNA`: dobel karena string itu dipakai dengan `.format()`. Di `daftar_akun` cukup `'{}'`.

- [ ] **Step 4: Tambah perintah CLI**

Di `api/hrm_api/cli.py`:

1. Tambah `import sys` di bawah `import json`.
2. Tambah ke docstring paling atas:

```
    py -m hrm_api.cli buat-akun EMP-0042 rina --peran KARYAWAN
    py -m hrm_api.cli akun-demo              5 akun demo, password dari DEMO_PASSWORD
```

3. Setelah parser `ekspor-openapi` (`p.add_argument("file")`), tambahkan:

```python
    p = sub.add_parser("buat-akun")
    p.add_argument("karyawan_id")
    p.add_argument("username")
    p.add_argument("--peran", default="KARYAWAN", help="pisahkan dengan koma, mis. KARYAWAN,STAF_HR")
    sub.add_parser("akun-demo")
```

4. Di dalam blok `try:` setelah cabang `elif args.perintah == "tarik-finance": ...`, tambahkan:

```python
        elif args.perintah == "buat-akun":
            import getpass
            from .web import kueri
            password = getpass.getpass("Password (minimal 8 karakter): ")
            if len(password) < 8:
                sys.exit("Password minimal 8 karakter")
            peran = [x.strip().upper() for x in args.peran.split(",") if x.strip()]
            kueri.buat_akun(args.karyawan_id, args.username, password, peran)
            print(f"Akun {args.username} dibuat dengan peran {', '.join(peran)}")
        elif args.perintah == "akun-demo":
            from .web import kueri
            password = cfg.get("DEMO_PASSWORD")
            if not password or len(password) < 8:
                sys.exit("Isi DEMO_PASSWORD di .env dulu (minimal 8 karakter)")
            dibuat = kueri.buat_akun_demo(password)
            print("Akun demo dibuat: " + (", ".join(dibuat) if dibuat else "tidak ada, semua sudah ada"))
```

- [ ] **Step 5: Cek sintaks dan tes lama**

```powershell
.venv\Scripts\python -c "import hrm_api.web.kueri, hrm_api.cli; print('ok')"
.venv\Scripts\python scripts\uji_lokal.py
```

Expected: `ok`, lalu `32 passed` (17 integrasi + 15 unit).

- [ ] **Step 6: Commit**

```powershell
git add ../supabase/06_data_contoh.sql hrm_api/config.py hrm_api/cli.py hrm_api/web/kueri.py .env.example
git commit -m "Tambah kueri akun, akun demo, dan perintah buat-akun"
```

---

### Task 6: Akses, login, dan halaman galat

**Files:**
- Create: `api/hrm_api/web/akses.py`, `api/hrm_api/web/halaman_masuk.py`, `api/hrm_api/web/beranda.py` (sementara), `api/hrm_api/templates/polos.html`, `api/hrm_api/templates/masuk.html`, `api/hrm_api/templates/galat.html`, `api/hrm_api/templates/_komponen.html`
- Modify: `api/hrm_api/web/__init__.py`, `api/hrm_api/errors.py`, `api/hrm_api/__init__.py`
- Test: `api/tests/test_web.py`

- [ ] **Step 1: Tulis tes yang gagal**

`api/tests/test_web.py`:

```python
"""Tes dashboard web terhadap database uji (supabase/01-06). Jalankan lewat scripts/uji_lokal.py."""
import os
import re

import pytest
from fastapi.testclient import TestClient

from hrm_api import create_app, db
from hrm_api.web import kueri, menu

PW = "demo-rahasia-123"
DEMO = ["rina", "teguh", "lina", "dimas", "sari"]


@pytest.fixture(scope="module")
def client():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL belum diisi")
    cfg = {"DATABASE_URL": dsn, "DB_POOL_MAX": 2, "JWT_SECRET": "w" * 40, "JWT_MENIT": 60,
           "CLIENT_SECRET": {"CRM": "rahasia-crm"}, "WEBHOOK_SECRET": {}, "WEBHOOK_URL": {},
           "BASE_URL": {}, "SECRET_HRM_DI": {}, "HARI_DEMO": "2026-11-24", "DEMO": True}
    with TestClient(create_app(cfg)) as c:
        kueri.buat_akun_demo(PW)
        yield c


def csrf(c, url="/masuk"):
    return re.search(r'name="csrf" value="([^"]+)"', c.get(url).text).group(1)


def masuk(c, username, password=PW, lanjut="/"):
    c.cookies.clear()
    token = csrf(c)
    return c.post("/masuk", data={"username": username, "password": password, "csrf": token,
                                  "lanjut": lanjut}, follow_redirects=False)


def test_login_benar(client):
    r = masuk(client, "rina")
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert client.cookies.get("hrm_sesi")


def test_login_salah_pesannya_sama(client):
    r1 = masuk(client, "rina", "salah-sekali")
    r2 = masuk(client, "tidak-ada", "salah-sekali")
    assert r1.status_code == r2.status_code == 400
    assert "Username atau password salah." in r1.text and "Username atau password salah." in r2.text


def test_login_ditahan_setelah_lima_gagal(client):
    for _ in range(5):
        masuk(client, "teguh", "salah-sekali")
    r = masuk(client, "teguh")
    assert r.status_code == 400 and "Terlalu banyak percobaan" in r.text
    client.app.state.pembatas_login.reset("teguh")


def test_tanpa_sesi_dialihkan_ke_masuk(client):
    client.cookies.clear()
    r = client.get("/akun", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/masuk?lanjut=/akun"


def test_lanjut_hanya_ke_alamat_sendiri(client):
    r = masuk(client, "rina", lanjut="//contoh.com")
    assert r.headers["location"] == "/"


def test_galat_api_json_web_html(client):
    r = client.get("/api/v1/tidak-ada")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    masuk(client, "rina")
    r = client.get("/tidak-ada")
    assert r.status_code == 404 and "text/html" in r.headers["content-type"]
    assert "Halaman tidak ditemukan" in r.text


def test_post_tanpa_csrf_ditolak(client):
    r = masuk(client, "rina")
    r = client.post("/keluar", data={}, follow_redirects=False)
    assert r.status_code == 400


def test_keluar(client):
    masuk(client, "rina")
    r = client.post("/keluar", data={"csrf": csrf(client)}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/masuk"
    assert client.get("/", follow_redirects=False).status_code == 303


def test_token_api_tidak_bisa_jadi_sesi_dan_sebaliknya(client):
    r = client.post("/api/v1/auth/token", json={"grant_type": "client_credentials", "client_id": "CRM",
                                                 "client_secret": "rahasia-crm"})
    token_api = r.json()["access_token"]
    client.cookies.clear()
    client.cookies.set("hrm_sesi", token_api)
    assert client.get("/", follow_redirects=False).status_code == 303

    masuk(client, "rina")
    token_web = client.cookies.get("hrm_sesi")
    r = client.get("/api/v1/departments", headers={"Authorization": "Bearer " + token_web})
    assert r.status_code == 401
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py
```

Expected: FAIL, `/masuk` menjawab 404 (route belum ada).

- [ ] **Step 3: `api/hrm_api/web/akses.py`**

```python
"""Dependency akses untuk route web."""
import hmac

from fastapi import Depends, HTTPException, Request

from . import kueri, menu
from .sesi import COOKIE_SESI, baca_token_sesi
from .tampilan import COOKIE_CSRF


class PerluMasuk(Exception):
    def __init__(self, lanjut):
        self.lanjut = lanjut


def pengguna_aktif(request: Request):
    token = request.cookies.get(COOKIE_SESI)
    pid = baca_token_sesi(token, request.app.state.cfg["JWT_SECRET"]) if token else None
    # Dibaca ulang dari database setiap request: akun yang dinonaktifkan langsung tertolak.
    p = kueri.pengguna_by_id(pid) if pid else None
    if not p:
        raise PerluMasuk(request.url.path)
    request.state.pengguna = p
    return p


def butuh_menu(kunci):
    def cek(p=Depends(pengguna_aktif)):
        if not menu.boleh(p.peran, kunci):
            raise HTTPException(403)
        return p
    return cek


def cek_csrf(request: Request, token):
    asli = request.cookies.get(COOKIE_CSRF)
    if not asli or not token or not hmac.compare_digest(asli, token):
        raise HTTPException(400, "Formulir kedaluwarsa. Muat ulang halaman lalu kirim lagi.")
```

- [ ] **Step 4: `api/hrm_api/web/halaman_masuk.py`**

```python
from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from . import kueri, menu
from .akses import cek_csrf
from .sesi import COOKIE_SESI, DURASI_DETIK, buat_token_sesi, cek_password
from .tampilan import render

router = APIRouter(include_in_schema=False)


def _lanjut_aman(lanjut):
    return lanjut if lanjut and lanjut.startswith("/") and not lanjut.startswith("//") else "/"


def _demo(request):
    if not request.app.state.cfg.get("DEMO"):
        return []
    return [{"username": p.username, "nama": p.nama, "jabatan": p.jabatan, "karyawan_id": p.karyawan_id,
             "peran_label": menu.label_peran(p.peran)}
            for p in kueri.pengguna_demo([u for _, u, _ in kueri.AKUN_DEMO])]


@router.get("/masuk")
def form_masuk(request: Request, lanjut: str = "/"):
    return render(request, "masuk.html", judul="Masuk", lanjut=_lanjut_aman(lanjut), demo=_demo(request))


@router.post("/masuk")
def proses_masuk(request: Request, username: str = Form(""), password: str = Form(""),
                 csrf: str = Form(""), lanjut: str = Form("/")):
    cek_csrf(request, csrf)
    pembatas = request.app.state.pembatas_login
    u = username.strip().lower()
    lanjut = _lanjut_aman(lanjut)

    def gagal(pesan):
        return render(request, "masuk.html", status=400, judul="Masuk", galat=pesan, username=username,
                      lanjut=lanjut, demo=_demo(request))

    if not pembatas.boleh(u):
        return gagal("Terlalu banyak percobaan. Coba lagi dalam 10 menit.")
    row = kueri.pengguna_login(u)
    if not row or not row["is_aktif"] or not cek_password(password, row["password_hash"]):
        pembatas.catat_gagal(u)
        return gagal("Username atau password salah.")

    pembatas.reset(u)
    kueri.catat_login(row["pengguna_id"])
    resp = RedirectResponse(lanjut, status_code=303)
    resp.set_cookie(COOKIE_SESI, buat_token_sesi(row["pengguna_id"], request.app.state.cfg["JWT_SECRET"]),
                    max_age=DURASI_DETIK, httponly=True, samesite="lax", path="/",
                    secure=request.url.scheme == "https")
    return resp


@router.post("/keluar")
def keluar(request: Request, csrf: str = Form("")):
    cek_csrf(request, csrf)
    resp = RedirectResponse("/masuk", status_code=303)
    resp.delete_cookie(COOKIE_SESI, path="/")
    return resp
```

- [ ] **Step 5: Beranda sementara `api/hrm_api/web/beranda.py`** (diganti penuh di Task 8)

```python
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from .akses import pengguna_aktif

router = APIRouter(include_in_schema=False)


@router.get("/")
def beranda(request: Request, p=Depends(pengguna_aktif)):
    return HTMLResponse(f"<p>Halo {p.nama}</p>")
```

- [ ] **Step 6: `api/hrm_api/web/__init__.py`**

```python
"""Dashboard web HRMS. Dipasang ke aplikasi FastAPI yang sama dengan API integrasi."""
from urllib.parse import quote

from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .sesi import PembatasLogin
from .tampilan import AKAR, render

JUDUL_GALAT = {
    400: ("Formulir tidak bisa diproses", "Muat ulang halaman lalu coba lagi."),
    403: ("Halaman ini bukan untuk peran Anda", "Menu yang Anda buka tidak termasuk hak akses akun ini."),
    404: ("Halaman tidak ditemukan", "Alamatnya mungkin salah ketik atau halamannya sudah dipindah."),
    500: ("Server sedang bermasalah", "Coba lagi sebentar lagi. Kalau masih gagal, kabari Staf HR."),
}


def halaman_galat(request, kode, pesan=None):
    judul, teks = JUDUL_GALAT.get(kode, JUDUL_GALAT[500])
    if kode == 500:
        # Jangan memuat menu (butuh database) di halaman galat server.
        request.state.pengguna = None
    return render(request, "galat.html", status=kode, judul=judul, teks=pesan or teks, kode=kode)


def pasang_web(app):
    from . import akun, beranda, halaman_masuk, integrasi, placeholder
    from .akses import PerluMasuk

    app.state.pembatas_login = PembatasLogin()
    app.state.halaman_galat = halaman_galat
    app.mount("/static", StaticFiles(directory=str(AKAR / "static")), name="static")
    for modul in (halaman_masuk, beranda, akun, integrasi, placeholder):
        app.include_router(modul.router)

    @app.exception_handler(PerluMasuk)
    async def perlu_masuk(request, e: PerluMasuk):
        return RedirectResponse(f"/masuk?lanjut={quote(e.lanjut)}", status_code=303)
```

Karena `akun`, `integrasi`, dan `placeholder` baru dibuat di Task 9-11, buat dulu ketiganya sebagai router kosong:

```python
# isi sementara api/hrm_api/web/akun.py, integrasi.py, placeholder.py
from fastapi import APIRouter

router = APIRouter(include_in_schema=False)
```

- [ ] **Step 7: Pisahkan galat API dan web di `api/hrm_api/errors.py`**

Tambahkan import di atas:

```python
import psycopg
from psycopg_pool import PoolTimeout
```

Tambahkan fungsi ini di atas `def pasang_penanganan`:

```python
def _web(request):
    """Path di luar /api dijawab halaman HTML kalau dashboard web terpasang."""
    return not request.url.path.startswith("/api") and hasattr(request.app.state, "halaman_galat")
```

Ganti handler `galat_http` dan `galat_server` menjadi:

```python
    @app.exception_handler(StarletteHTTPException)
    async def galat_http(request, e: StarletteHTTPException):
        if _web(request):
            pesan = e.detail if e.status_code == 400 else None
            return request.app.state.halaman_galat(request, e.status_code, pesan)
        kode = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(e.status_code, "HTTP_ERROR")
        return _galat(request, e.status_code, kode, str(e.detail))

    @app.exception_handler(Exception)
    async def galat_server(request, e: Exception):
        log.exception("Galat tidak tertangani")
        if _web(request):
            db_mati = isinstance(e, (psycopg.OperationalError, PoolTimeout))
            pesan = "Database sedang tidak bisa dihubungi. Coba lagi sebentar lagi." if db_mati else None
            return request.app.state.halaman_galat(request, 500, pesan)
        return _galat(request, 500, "INTERNAL_ERROR", "Terjadi gangguan di server HRM")
```

- [ ] **Step 8: Pasang web di `create_app()`**

Di `api/hrm_api/__init__.py`, tepat sebelum `return app`, tambahkan:

```python
    from .web import pasang_web
    pasang_web(app)
```

- [ ] **Step 9: Template dasar galat dan masuk**

`api/hrm_api/templates/_komponen.html`:

```html
{% macro pil(kelas, teks) %}<span class="pill {{ kelas }}"><i></i>{{ teks }}</span>{% endmacro %}

{% macro pil_status(kode) %}{% set s = status(kode) %}{{ pil(s[0], s[1]) }}{% endmacro %}

{% macro av(nama, kunci, ukuran='') %}<span class="av {{ ukuran }}" style="--c:var(--lane-{{ lajur(kunci) }})" aria-hidden="true">{{ inisial(nama) }}</span>{% endmacro %}

{# isi: daftar (label, nilai, keterangan, kelas_nilai). Nilai boleh berisi <small> dari template. #}
{% macro strip(isi, kelas='') %}<div class="strip {{ kelas }}" style="--n:{{ isi|length }}">{% for k, v, d, kv in isi %}<div><div class="k">{{ k }}</div><div class="v {{ kv }}">{{ v|safe }}</div>{% if d %}<div class="d">{{ d }}</div>{% endif %}</div>{% endfor %}</div>{% endmacro %}

{% macro kosong(judul, teks, ikon_nama='ok', kelas='') %}<div class="empty {{ kelas }}"><span class="ic">{{ ikon(ikon_nama) }}</span><b>{{ judul }}</b><span>{{ teks }}</span></div>{% endmacro %}

{% macro kartu_h(judul, tautan=None, label='Semua') %}<div class="card-h"><h2>{{ judul }}</h2><span class="sp"></span>{% if tautan %}<a class="link" href="{{ tautan }}">{{ label }}{{ ikon('chev') }}</a>{% endif %}</div>{% endmacro %}
```

`api/hrm_api/templates/polos.html`:

```html
<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{{ judul_halaman }} · HRMS TelkoNusa</title>
<script>document.documentElement.dataset.theme = localStorage.getItem('hrm-tema') || '';</script>
<link rel="stylesheet" href="/static/font/font.css">
<link rel="stylesheet" href="/static/app.css">
<script src="/static/app.js" defer></script>
</head>
<body class="polos">
<main class="polos-isi">{% block isi %}{% endblock %}</main>
</body>
</html>
```

`api/hrm_api/templates/galat.html`:

```html
{% extends "dasar.html" if pengguna else "polos.html" %}
{% block isi %}
<div class="galat-hal">
  <span class="kode mono">Galat {{ kode }}</span>
  <h1>{{ judul }}</h1>
  <p class="sub">{{ teks }}</p>
  <div class="aksi">
    <a class="btn p" href="/">Ke Beranda</a>
    {% if kode == 404 and pengguna %}<button class="btn s" type="button" data-aksi="cari">{{ ikon('search') }}Cari halaman</button>{% endif %}
  </div>
</div>
{% endblock %}
```

`api/hrm_api/templates/masuk.html`:

```html
{% import "_komponen.html" as k %}
<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Masuk · HRMS TelkoNusa</title>
<script>document.documentElement.dataset.theme = localStorage.getItem('hrm-tema') || '';</script>
<link rel="stylesheet" href="/static/font/font.css">
<link rel="stylesheet" href="/static/app.css">
<script src="/static/app.js" defer></script>
<script src="/static/wave.js" defer></script>
</head>
<body>
<section class="login" aria-label="Masuk">
  <div class="art">
    <canvas id="wave" aria-hidden="true"></canvas>
    <div class="brand"><div class="logo">{{ logo() }}</div><div class="brand-t"><b>TelkoNusa Digital</b><span>Sistem SDM</span></div></div>
    <div class="art-copy">
      <h2>Absen, cuti, lembur, dan slip gaji di satu tempat.</h2>
      <p>Setiap orang hanya melihat menu yang sesuai tugasnya. Data gaji dan data pribadi tidak terbuka untuk semua orang.</p>
    </div>
    <div class="art-foot">Kelompok HRM · Integrasi Aplikasi Korporasi 2026</div>
  </div>
  <form class="login-f" method="post" action="/masuk" data-sibuk novalidate>
    <div><h1>Masuk</h1><p class="sub">Pakai username dan password dari Staf HR.</p></div>
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <input type="hidden" name="lanjut" value="{{ lanjut }}">
    <div class="field {{ 'salah' if galat }}">
      <label for="u">Username</label>
      <input id="u" name="username" value="{{ username or '' }}" autocomplete="username" spellcheck="false" autofocus required {% if galat %}aria-invalid="true" aria-describedby="galat"{% endif %}>
    </div>
    <div class="field {{ 'salah' if galat }}">
      <label for="pw">Password</label>
      <input id="pw" name="password" type="password" autocomplete="current-password" required>
      {% if galat %}<span class="err" id="galat" role="alert">{{ galat }}</span>{% endif %}
    </div>
    <button class="btn p lg">Masuk</button>
    {% if demo %}
    <div class="divider">akun demo</div>
    <div class="akun">
      {% for d in demo %}
      <button type="button" data-isi-username="{{ d.username }}">{{ k.av(d.nama, d.karyawan_id, 'sm') }}<span class="t"><b>{{ d.nama }}</b><span>{{ d.jabatan }}</span></span>{{ k.pil('' if d.peran_label == 'Karyawan' else 'info', d.peran_label) }}</button>
      {% endfor %}
    </div>
    {% endif %}
  </form>
</section>
</body>
</html>
```

Setiap template anak yang memakai makro (`k.pil`, `k.av`, dan lainnya) wajib menulis `{% import "_komponen.html" as k %}` sendiri tepat di bawah `{% extends %}`, karena import di `dasar.html` tidak diwariskan ke blok anak.

Template `dasar.html` belum ada; galat untuk pengguna yang sudah masuk baru bisa tampil setelah Task 7. Untuk sementara buat `api/hrm_api/templates/dasar.html` berisi `{% extends "polos.html" %}`.

- [ ] **Step 10: Jalankan tes**

```powershell
.venv\Scripts\python scripts\uji_lokal.py
```

Expected: semua lolos (17 integrasi + 15 unit + 9 web = `41 passed`).

- [ ] **Step 11: Commit**

```powershell
git add hrm_api tests/test_web.py
git commit -m "Tambah login, sesi, dan halaman galat web"
```

---

### Task 7: Kerangka tampilan (CSS, JS, font, dasar.html)

**Files:**
- Create: `api/hrm_api/static/app.css`, `api/hrm_api/static/app.js`, `api/hrm_api/static/wave.js`, `api/scripts/ambil_font.py`, `api/hrm_api/static/font/*`
- Modify: `api/hrm_api/templates/dasar.html`

- [ ] **Step 1: Ambil CSS dari mockup**

```powershell
.venv\Scripts\python -c "import re,pathlib; t=pathlib.Path('../mockup/fondasi.html').read_text(encoding='utf-8'); css=re.search(r'<style>(.*?)</style>', t, re.S).group(1).strip(); pathlib.Path('hrm_api/static/app.css').write_text(css + '\n', encoding='utf-8'); print(len(css.splitlines()), 'baris')"
```

Expected: sekitar 330 baris.

- [ ] **Step 2: Sesuaikan CSS untuk tautan**

Di mockup, item menu dan tab bar adalah `<button>`; di aplikasi menjadi `<a>`. Jalankan:

```powershell
(Get-Content hrm_api/static/app.css -Raw) -replace '\.tabbar button', '.tabbar a' | Set-Content hrm_api/static/app.css -Encoding utf8
```

Lalu tambahkan blok ini di akhir `hrm_api/static/app.css`:

```css
/* ============ Tambahan aplikasi (di luar mockup) ============ */
a.item,a.btn,a.link,.tabbar a,.cmdk .opt{text-decoration:none}
.cmdk .opt{color:var(--text)}
.top form{display:contents}
.grp-0{display:flex;flex-direction:column;gap:1px;margin-top:4px}
.rata-atas{align-items:start}
.mt-s{margin-top:10px}
.kecil{font-size:12.5px}
.aksi{display:flex;gap:6px;flex-wrap:wrap;margin-top:16px}
.besar{display:flex;align-items:baseline;gap:6px;margin-top:10px}
.besar-n{font-size:34px;font-weight:800;letter-spacing:-.03em;line-height:1}
.uang-besar{font-size:28px;margin-top:2px;letter-spacing:-.025em}
.tgl-kotak{width:34px;text-align:center;flex:none}
.tgl-kotak span{display:block;font-size:11px;font-weight:600;color:var(--faint)}
.tgl-kotak b{display:block;font-size:16px;font-weight:800;line-height:1.1}
.tgl-kotak b.hari-ini{color:var(--primary)}
.banner{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.banner-t{flex:1;min-width:220px}
.lebar-meter{width:44%}
.strip-dalam{box-shadow:none;background:var(--surface-2)}
.v-pil{margin-top:8px}
.empty.netral .ic{background:var(--surface-3);color:var(--muted)}
.note.galat{background:var(--bad-soft);color:var(--bad)}
.note.galat svg{color:var(--bad)}
.saring{flex-wrap:wrap;gap:10px}
.form-akun{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:14px;align-items:end}
.form-akun fieldset{grid-column:1/-1;border:0;padding:0;margin:0}
.form-akun legend{font-size:12.5px;font-weight:600;color:var(--muted);margin-bottom:6px;padding:0}
.field select{height:42px;border-radius:var(--r-control);border:1px solid var(--line);background:var(--surface);padding:0 10px;font-size:14px}
.field select:focus{outline:0;border-color:var(--primary);box-shadow:0 0 0 3px var(--primary-soft)}
.cek-grup{display:flex;flex-wrap:wrap;gap:6px}
.cek{display:inline-flex;align-items:center;gap:7px;height:32px;padding:0 10px;border-radius:7px;background:var(--surface-2);font-size:13px;font-weight:600;cursor:pointer;transition:background .15s}
.cek input{accent-color:var(--primary);width:15px;height:15px;margin:0}
.cek:has(input:checked){background:var(--primary-soft);color:var(--primary)}
.pil-baris{display:flex;gap:4px;flex-wrap:wrap}
.redup td{opacity:.6}
details.ubah summary{list-style:none}
details.ubah summary::-webkit-details-marker{display:none}
.ubah-isi{display:grid;gap:10px;justify-items:end;margin-top:10px;padding:12px;border-radius:9px;background:var(--surface-2);text-align:left;min-width:300px}
.ubah-isi form{display:grid;gap:8px;justify-items:end}
.baris-form{grid-auto-flow:column;align-items:center}
.input.polos{padding-left:10px;width:180px}
.galat-hal{max-width:520px;margin:10vh auto 0;display:grid;gap:10px;justify-items:start}
.galat-hal .kode{font-size:12px;color:var(--faint)}
.polos-isi{padding:24px}
@media (max-width:900px){.form-akun{grid-template-columns:1fr}.baris-form{grid-auto-flow:row}}
```

- [ ] **Step 3: Font lokal**

`api/scripts/ambil_font.py`:

```python
"""Unduh Manrope dan JetBrains Mono (subset latin) ke hrm_api/static/font, supaya tampilan tidak
bergantung pada Google Fonts saat demo.

    .venv\\Scripts\\python scripts\\ambil_font.py
"""
import re
import sys
import urllib.request
from pathlib import Path

TUJUAN = Path(__file__).resolve().parent.parent / "hrm_api" / "static" / "font"
URL = ("https://fonts.googleapis.com/css2?family=Manrope:wght@400..800"
       "&family=JetBrains+Mono:wght@500&display=swap")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def ambil(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    TUJUAN.mkdir(parents=True, exist_ok=True)
    css = ambil(URL).decode()
    blok = re.findall(r"/\* latin \*/\s*(@font-face\s*\{[^}]*\})", css)
    if not blok:
        sys.exit("Blok latin tidak ditemukan di CSS Google Fonts")
    hasil = []
    for b in blok:
        keluarga = re.search(r"font-family:\s*'([^']+)'", b).group(1).replace(" ", "")
        berat = re.search(r"font-weight:\s*([\d ]+);", b).group(1).strip().replace(" ", "-")
        url = re.search(r"url\((https://[^)]+\.woff2)\)", b).group(1)
        nama = f"{keluarga}-{berat}.woff2"
        (TUJUAN / nama).write_bytes(ambil(url))
        hasil.append(b.replace(url, nama))
        print("diunduh", nama)
    (TUJUAN / "font.css").write_text("\n".join(hasil) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
```

Jalankan:

```powershell
.venv\Scripts\python scripts\ambil_font.py
```

Expected: `diunduh Manrope-400-800.woff2` dan `diunduh JetBrainsMono-500.woff2`, lalu `hrm_api/static/font/font.css` terbentuk.

- [ ] **Step 4: `api/hrm_api/static/app.js`**

```javascript
// Perilaku di browser: tema, sidebar, laci HP, Ctrl K, toast, tombol sibuk.
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const simpan = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* mode privat */ } };
  const baca = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const app = $('#app');

  // ---------- Tema ----------
  const MATAHARI = '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>';
  const BULAN = '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>';
  const ikonTema = () => { const s = $('[data-aksi="tema"] svg'); if (s) s.innerHTML = document.documentElement.dataset.theme === 'dark' ? MATAHARI : BULAN; };
  function tema() {
    const r = document.documentElement;
    r.dataset.theme = r.dataset.theme === 'dark' ? '' : 'dark';
    simpan('hrm-tema', r.dataset.theme);
    ikonTema();
  }

  // ---------- Sidebar ----------
  if (app && baca('hrm-ciut') === '1') app.classList.add('ciut');
  const tertutup = new Set(JSON.parse(baca('hrm-grup-tutup') || '[]'));
  $$('.grp').forEach(g => {
    if (tertutup.has(g.dataset.grup)) { g.classList.add('tutup'); $('.grp-h', g).setAttribute('aria-expanded', 'false'); }
  });
  function ciut() { app.classList.toggle('ciut'); simpan('hrm-ciut', app.classList.contains('ciut') ? '1' : '0'); }
  function grup(btn) {
    const g = btn.closest('.grp');
    const t = g.classList.toggle('tutup');
    btn.setAttribute('aria-expanded', String(!t));
    t ? tertutup.add(g.dataset.grup) : tertutup.delete(g.dataset.grup);
    simpan('hrm-grup-tutup', JSON.stringify([...tertutup]));
  }
  const laci = buka => app && app.classList.toggle('laci', buka);

  // ---------- Toast ----------
  function toast(teks) {
    const w = $('#toasts'); if (!w) return;
    const t = document.createElement('div'); t.className = 'toast'; t.textContent = teks;
    w.append(t); setTimeout(() => t.remove(), 3500);
  }
  const flash = $('#toasts')?.dataset.flash; if (flash) toast(flash);

  // ---------- Ctrl K ----------
  const dlg = $('#cmdk'), q = $('#cmdq'), res = $('#cmdres');
  const data = JSON.parse($('#data-menu')?.textContent || '[]');
  let pil = 0, opsi = [];
  function gambar() {
    res.innerHTML = opsi.length
      ? '<h3>Halaman</h3>' + opsi.map((m, i) => `<a class="opt" role="option" href="${m.url}" aria-selected="${i === pil}" data-i="${i}">${m.ikon}${m.label}</a>`).join('')
      : '<div class="empty netral"><b>Tidak ada hasil</b><span>Coba nama halaman lain.</span></div>';
  }
  function isi() { const k = q.value.toLowerCase().trim(); opsi = data.filter(m => m.label.toLowerCase().includes(k)); pil = 0; gambar(); }
  function bukaCmd() { if (!dlg) return; q.value = ''; isi(); dlg.showModal(); q.focus(); }
  if (dlg) {
    q.addEventListener('input', isi);
    q.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { e.preventDefault(); pil = Math.min(pil + 1, opsi.length - 1); gambar(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); pil = Math.max(pil - 1, 0); gambar(); }
      if (e.key === 'Enter' && opsi[pil]) { e.preventDefault(); location.href = opsi[pil].url; }
    });
    res.addEventListener('mousemove', e => { const a = e.target.closest('[data-i]'); if (a && +a.dataset.i !== pil) { pil = +a.dataset.i; gambar(); } });
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  }

  // ---------- Klik dan keyboard ----------
  const AKSI = { tema, ciut, cari: bukaCmd, laci: () => laci(true), 'tutup-laci': () => laci(false) };
  document.addEventListener('click', e => {
    const a = e.target.closest('[data-aksi]');
    if (a) { a.dataset.aksi === 'grup' ? grup(a) : AKSI[a.dataset.aksi]?.(); }
    const d = e.target.closest('[data-isi-username]');
    if (d) { $('#u').value = d.dataset.isiUsername; $('#pw').focus(); }
  });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' && dlg) { e.preventDefault(); bukaCmd(); }
    if (e.key === '[' && app && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) ciut();
  });
  document.addEventListener('submit', e => {
    if (!e.target.matches('[data-sibuk]')) return;
    const b = e.submitter || $('button:not([type=button])', e.target);
    if (b) b.setAttribute('aria-busy', 'true');
  });
  addEventListener('scroll', () => $('#top')?.classList.toggle('scrolled', scrollY > 4), { passive: true });
  ikonTema();
})();
```

- [ ] **Step 5: `api/hrm_api/static/wave.js`**

```javascript
// Gelombang WebGL di panel halaman masuk. Diadaptasi dari entri library "Gradient wave WebGL":
// warna biru TelkoNusa, jam dari requestAnimationFrame, diam kalau prefers-reduced-motion.
(() => {
  const c = document.getElementById('wave');
  if (!c) return;
  const gl = c.getContext('webgl', { premultipliedAlpha: false, antialias: false });
  if (!gl) { c.style.background = 'linear-gradient(160deg,#16306e,#2a5bd7 55%,#0e1a3a)'; return; }
  const vs = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
  const fs = `precision highp float;uniform vec2 r;uniform float t;
  vec3 navy=vec3(.055,.09,.22),deep=vec3(.09,.19,.52),blue=vec3(.17,.38,.9),sky=vec3(.42,.7,.98),ice=vec3(.86,.93,1.);
  float w(float x,float f,float s,float o){return sin(x*f+t*s+o)*.6+sin(x*f*.47-t*s*.63+o*2.1)*.4;}
  float pita(vec2 u,float pos,float lebar,float f,float s,float o){
    float y=u.y-pos-(u.x-.5)*.35+.07*w(u.x,f,s,o);return exp(-y*y/(lebar*lebar));}
  void main(){vec2 u=gl_FragCoord.xy/r;
    vec3 col=mix(navy,deep,smoothstep(.0,.95,u.y)*.9);
    float p1=pita(u,.66,.16,3.2,.21,0.),p2=pita(u,.52,.08,4.6,.27,1.7),p3=pita(u,.78,.05,5.8,.33,3.1),p4=pita(u,.42,.22,2.4,.15,4.4);
    col=mix(col,blue,p4*.55);col=mix(col,blue,p1*.85);col=mix(col,sky,p2*.8);col=mix(col,ice,p3*.55);
    col=mix(col,ice,pow(p2,6.)*.35);col*=mix(.55,1.,smoothstep(.0,.45,u.y));
    col+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)/255.;
    gl_FragColor=vec4(col,1.);}`;
  const sh = (tipe, src) => { const o = gl.createShader(tipe); gl.shaderSource(o, src); gl.compileShader(o); return o; };
  const pr = gl.createProgram();
  gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(pr); gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const lp = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(lp); gl.vertexAttribPointer(lp, 2, gl.FLOAT, false, 0, 0);
  const ur = gl.getUniformLocation(pr, 'r'), ut = gl.getUniformLocation(pr, 't');
  const ukur = () => { const d = Math.min(devicePixelRatio, 1.5); c.width = c.clientWidth * d; c.height = c.clientHeight * d; gl.viewport(0, 0, c.width, c.height); };
  new ResizeObserver(ukur).observe(c); ukur();
  const diam = matchMedia('(prefers-reduced-motion: reduce)').matches, t0 = performance.now();
  const frame = now => {
    gl.uniform2f(ur, c.width, c.height); gl.uniform1f(ut, diam ? 8 : (now - t0) / 1000);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    if (!diam) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
})();
```

- [ ] **Step 6: `api/hrm_api/templates/dasar.html`** (menggantikan isi sementara)

```html
{% import "_komponen.html" as k %}
<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{{ judul_halaman }} · HRMS TelkoNusa</title>
<script>document.documentElement.dataset.theme = localStorage.getItem('hrm-tema') || '';</script>
<link rel="stylesheet" href="/static/font/font.css">
<link rel="stylesheet" href="/static/app.css">
<script src="/static/app.js" defer></script>
</head>
<body>
<div class="toasts" id="toasts" role="status" aria-live="polite"{% if flash %} data-flash="{{ flash }}"{% endif %}></div>

<dialog class="cmdk" id="cmdk" aria-label="Cari halaman">
  <div class="box">
    <div class="q">{{ ikon('search') }}<input id="cmdq" placeholder="Cari halaman" autocomplete="off" role="combobox" aria-controls="cmdres" aria-expanded="true"></div>
    <div class="res" id="cmdres" role="listbox"></div>
    <div class="foot"><span><kbd>↑</kbd> <kbd>↓</kbd> pilih</span><span><kbd>Enter</kbd> buka</span><span><kbd>Esc</kbd> tutup</span></div>
  </div>
</dialog>

<div class="app" id="app">
  <aside class="side" aria-label="Navigasi utama">
    <div class="brand">
      <div class="logo">{{ logo() }}</div>
      <div class="brand-t"><b>HRMS TelkoNusa</b><span>Sistem SDM</span></div>
      <button class="collapse" type="button" data-aksi="ciut" aria-label="Ciutkan sidebar" title="Ciutkan sidebar ([)">{{ ikon('panel') }}</button>
    </div>
    <button class="search" type="button" data-aksi="cari" aria-label="Cari halaman (Ctrl K)">{{ ikon('search') }}<span>Cari…</span><kbd>Ctrl K</kbd></button>
    <nav class="nav" id="nav">
      {% for grup, items in nav %}
        {% if grup %}<div class="grp" data-grup="{{ grup }}"><button class="grp-h" type="button" data-aksi="grup" aria-expanded="true">{{ ikon('down') }}<span>{{ grup }}</span></button><div class="grp-b"><div>
        {% else %}<div class="grp-0">{% endif %}
        {% for m in items %}{% set n = angka_menu.get(m.kunci, 0) %}
          <a class="item" href="{{ m.url }}" title="{{ m.label }}"{% if m.kunci == aktif %} aria-current="page"{% endif %}>{{ ikon(m.ikon) }}<span class="lbl">{{ m.label }}</span>{% if n %}<span class="count" aria-label="{{ n }} menunggu">{{ n }}</span><span class="dot-n"></span>{% endif %}</a>
        {% endfor %}
        {% if grup %}</div></div></div>{% else %}</div>{% endif %}
      {% endfor %}
    </nav>
    <div class="side-foot">
      <div class="me">{{ k.av(pengguna.nama, pengguna.karyawan_id) }}<div class="me-t"><b>{{ pengguna.nama }}</b><span>{{ peran_label }} · {{ pengguna.karyawan_id }}</span></div></div>
    </div>
  </aside>
  <div class="scrim" data-aksi="tutup-laci"></div>

  <main class="main">
    <header class="top" id="top">
      <button class="ib menu-btn" type="button" data-aksi="laci" aria-label="Buka menu">{{ ikon('menu') }}</button>
      <div class="crumb"><span>{{ peran_label }}</span>{{ ikon('chev') }}<b>{{ judul_halaman }}</b></div>
      <div class="sp"></div>
      <button class="ib" type="button" data-aksi="tema" aria-label="Ganti tema terang atau gelap" title="Ganti tema">{{ ikon('moon') }}</button>
      <form method="post" action="/keluar"><input type="hidden" name="csrf" value="{{ csrf }}"><button class="ib" aria-label="Keluar" title="Keluar">{{ ikon('keluar') }}</button></form>
    </header>
    <div class="content"><div class="page">{% block isi %}{% endblock %}</div></div>
  </main>

  <nav class="tabbar" aria-label="Navigasi bawah">
    {% for m in tab %}<a href="{{ m.url }}"{% if m.kunci == aktif %} aria-current="page"{% endif %}>{{ ikon(m.ikon) }}{{ m.label.split(' ')[0] }}</a>{% endfor %}
  </nav>
</div>
<script type="application/json" id="data-menu">{{ menu_json }}</script>
</body>
</html>
```

- [ ] **Step 7: Jalankan tes, lalu commit**

```powershell
.venv\Scripts\python scripts\uji_lokal.py
git add hrm_api/static hrm_api/templates scripts/ambil_font.py
git commit -m "Tambah kerangka tampilan: CSS, JS, font lokal, dan dasar.html"
```

Expected: `41 passed`.

---

### Task 8: Beranda lima peran

**Files:**
- Modify: `api/hrm_api/web/kueri.py` (tambah), `api/hrm_api/web/beranda.py` (ganti)
- Create: `api/hrm_api/templates/beranda/karyawan.html`, `atasan.html`, `staf_hr.html`, `staf_payroll.html`, `manajer_hr.html`
- Test: `api/tests/test_web.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

```python
def test_beranda_tiap_peran(client):
    harapan = {"rina": "Absen hari ini", "teguh": "Menunggu keputusan Anda", "lina": "Beranda SDM",
               "dimas": "Tahap periode", "sari": "Integrasi modul"}
    for u, teks in harapan.items():
        masuk(client, u)
        r = client.get("/")
        assert r.status_code == 200, u
        assert teks in r.text, u


def test_beranda_kosong_tetap_tampil(client):
    if not kueri.karyawan_punya_akun("EMP-0001"):
        kueri.buat_akun("EMP-0001", "hendra", PW, ["KARYAWAN"])
    masuk(client, "hendra")
    r = client.get("/")
    assert r.status_code == 200
    assert "Belum ada pengajuan" in r.text and "Belum ada jadwal" in r.text


def test_dua_peran_melihat_gabungan_menu(client):
    masuk(client, "teguh")
    html = client.get("/").text
    assert 'href="/absensi-saya"' in html and 'href="/persetujuan"' in html
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py
```

Expected: FAIL, beranda sementara hanya berisi "Halo ...".

- [ ] **Step 3: Tambah query beranda ke `api/hrm_api/web/kueri.py`**

Tambahkan di akhir file:

```python
# ---------- Penghitung angka di menu ----------

def antrean_atasan(p):
    return db.semua("""
        select * from (
          select 'cuti' as jenis, c.cuti_id as id, k.karyawan_id, k.nama_lengkap as nama,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 c.tgl_mulai as tanggal, c.tgl_akhir as sampai, c.alasan, c.tgl_pengajuan as diajukan
            from hrm.cuti c
            join hrm.jenis_cuti jc using (jenis_cuti_id)
            join hrm.karyawan k using (karyawan_id)
           where k.atasan_id = %(k)s and c.status_pengajuan = 'DIAJUKAN'
          union all
          select 'lembur', l.lembur_id, k.karyawan_id, k.nama_lengkap,
                 'Lembur ' || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
                 l.tanggal, l.tanggal, l.alasan, l.jam_mulai
            from hrm.lembur l
            join hrm.karyawan k using (karyawan_id)
           where k.atasan_id = %(k)s and l.status_pengajuan = 'DIAJUKAN'
        ) x order by diajukan""", {"k": p.karyawan_id})


def _n(sql, params=()):
    return db.satu(sql, params)["n"]


HITUNG = {
    "antrean_atasan": lambda p: len(antrean_atasan(p)),
    "keputusan_manajer": lambda p: _n("""select (select count(*) from hrm.cuti where status_pengajuan = 'DISETUJUI_TAHAP_1')
                                              + (select count(*) from hrm.periode_payroll where status_periode = 'CALCULATED') as n"""),
    "cuti_menunggu": lambda p: _n("""select count(*) as n from hrm.cuti
                                      where status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')"""),
    "event_gagal": lambda p: _n("""select count(*) as n from hrm.catatan_event
                                    where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')"""),
}


def angka_menu(p):
    from .menu import menu_untuk
    return {m.kunci: HITUNG[m.hitung](p) for m in menu_untuk(p.peran) if m.hitung}


# ---------- Beranda ----------

def beranda_karyawan(p, hari):
    k = p.karyawan_id
    return {
        "absen": db.satu("""select jam_masuk, jam_pulang, status_absensi from hrm.absensi
                             where karyawan_id = %s and tgl_absensi = %s""", (k, hari)),
        "jadwal": db.semua("""select js.tanggal, s.nama_shift, s.jam_mulai, s.jam_selesai, js.lokasi_tugas, js.status_jadwal
                                from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                               where js.karyawan_id = %s and js.tanggal between %s and %s
                               order by js.tanggal""", (k, hari, hari + timedelta(days=3))),
        "saldo": db.satu("""select sc.hak_hari, sc.terpakai_hari
                              from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                             where sc.karyawan_id = %s and jc.kode = 'TAHUNAN' and sc.tahun = %s""", (k, hari.year)),
        "pengajuan": db.semua("""
            select * from (
              select jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                     c.tgl_mulai as tanggal, c.status_pengajuan as status, c.tgl_pengajuan as waktu
                from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id) where c.karyawan_id = %(k)s
              union all
              select 'Lembur ' || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
                     l.tanggal, l.status_pengajuan, l.jam_mulai
                from hrm.lembur l where l.karyawan_id = %(k)s
            ) x order by waktu desc limit 3""", {"k": k}),
        "slip": db.satu("""select pp.kode_periode, pp.tgl_bayar_rencana, pk.total_pendapatan, pk.total_potongan, pk.gaji_bersih
                             from hrm.slip_gaji sg
                             join hrm.payroll_karyawan pk using (payroll_karyawan_id)
                             join hrm.periode_payroll pp using (periode_payroll_id)
                            where pk.karyawan_id = %s and sg.status_terbit = 'TERBIT'
                            order by pp.periode_akhir desc limit 1""", (k,)),
        "sertifikat": db.semua("""select nama_sertifikat, tgl_kedaluwarsa, tgl_kedaluwarsa - %s as sisa_hari
                                    from hrm.sertifikat
                                   where karyawan_id = %s and status_sertifikat = 'AKTIF' and tgl_kedaluwarsa <= %s
                                   order by tgl_kedaluwarsa""", (hari, k, hari + timedelta(days=60))),
    }


def beranda_atasan(p, hari):
    tim = db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, a.jam_masuk, a.status_absensi,
               exists (select 1 from hrm.cuti c where c.karyawan_id = k.karyawan_id
                          and c.status_pengajuan = 'DISETUJUI' and %(h)s between c.tgl_mulai and c.tgl_akhir) as cuti
          from hrm.karyawan k
          left join hrm.absensi a on a.karyawan_id = k.karyawan_id and a.tgl_absensi = %(h)s
         where k.atasan_id = %(k)s and k.status_kerja in ('AKTIF', 'PROBATION')
         order by k.nama_lengkap""", {"k": p.karyawan_id, "h": hari})
    lembur = db.satu("""select coalesce(sum(l.total_jam), 0) as jam
                          from hrm.lembur l join hrm.karyawan k using (karyawan_id)
                         where k.atasan_id = %s and l.status_pengajuan = 'DISETUJUI'
                           and date_trunc('month', l.tanggal) = date_trunc('month', %s::date)""",
                     (p.karyawan_id, hari))["jam"]
    return {"tim": tim, "antrean": antrean_atasan(p), "lembur_jam": lembur,
            "hadir": sum(1 for t in tim if t["jam_masuk"]), "jumlah_cuti": sum(1 for t in tim if t["cuti"])}


def beranda_staf_hr(p, hari):
    ringkas = db.satu("""
        select (select count(*) from hrm.karyawan where status_kerja in ('AKTIF', 'PROBATION')) as aktif,
               (select count(*) from hrm.departemen) as departemen,
               (select count(*) from hrm.absensi where tgl_absensi = %(h)s and jam_masuk is not null) as hadir,
               (select count(*) from hrm.cuti where status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')) as cuti_menunggu,
               (select count(*) from hrm.catatan_event
                 where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')) as event_gagal""", {"h": hari})
    tindak = db.semua("""
        select * from (
          select 1 as urut, k.karyawan_id, k.nama_lengkap as nama, 'Onboarding ' || k.nama_lengkap as judul,
                 'Mulai' as ket, o.tgl_mulai as tanggal, null::int as sisa_hari
            from hrm.onboarding o join hrm.karyawan k using (karyawan_id) where o.status_proses = 'BERJALAN'
          union all
          select 2, k.karyawan_id, k.nama_lengkap, 'Koreksi absen ' || k.nama_lengkap, 'Untuk tanggal', ka.tanggal, null
            from hrm.koreksi_absensi ka join hrm.karyawan k using (karyawan_id) where ka.status_koreksi = 'DIAJUKAN'
          union all
          select 3, k.karyawan_id, k.nama_lengkap, 'Kontrak ' || kk.jenis_kontrak || ' ' || k.nama_lengkap,
                 'Berakhir', kk.tgl_akhir, kk.tgl_akhir - %(h)s
            from hrm.kontrak_kerja kk join hrm.karyawan k using (karyawan_id)
           where kk.tgl_akhir between %(h)s and %(batas)s
          union all
          select 4, k.karyawan_id, k.nama_lengkap, s.nama_sertifikat || ' ' || k.nama_lengkap,
                 'Berakhir', s.tgl_kedaluwarsa, s.tgl_kedaluwarsa - %(h)s
            from hrm.sertifikat s join hrm.karyawan k using (karyawan_id)
           where s.status_sertifikat = 'AKTIF' and s.tgl_kedaluwarsa between %(h)s and %(batas)s
        ) x order by urut, sisa_hari nulls first limit 8""", {"h": hari, "batas": hari + timedelta(days=60)})
    dep = db.semua("""select nama_departemen, jumlah_karyawan_aktif as jumlah from hrm.v_departemen
                       order by jumlah_karyawan_aktif desc, nama_departemen""")
    return {"ringkas": ringkas, "tindak": tindak, "departemen": dep,
            "dep_maks": max([d["jumlah"] for d in dep] + [1])}


TAHAP = [("DRAFT", "Draf", "Data absensi dan lembur dikumpulkan"), ("CALCULATED", "Dihitung", "Staf Payroll"),
         ("HR_APPROVED", "Disetujui HR", "Manajer HR"), ("FINANCE_APPROVED", "Disetujui Finance", "Manajer Keuangan"),
         ("PAID", "Dibayar", "Kabar dari Finance")]


def tahap_periode(status):
    urut = [t[0] for t in TAHAP]
    selesai = len(TAHAP) - 1 if status == "LOCKED" else -1 if status == "DRAFT" else urut.index(status)
    return [{"judul": j, "ket": ket, "keadaan": "done" if n <= selesai else ("now" if n == selesai + 1 else "")}
            for n, (_, j, ket) in enumerate(TAHAP)]


def periode_aktif():
    return db.satu("""select * from hrm.periode_payroll
                       order by status_periode in ('PAID', 'LOCKED'), periode_mulai desc limit 1""")


def _ringkas_payroll(periode_id):
    return db.satu("""select count(*) as orang, coalesce(sum(total_pendapatan), 0) as bruto,
                             coalesce(sum(gaji_bersih), 0) as bersih,
                             coalesce(sum(total_pendapatan + total_beban_perusahaan), 0) as biaya
                        from hrm.payroll_karyawan where periode_payroll_id = %s""", (periode_id,))


def beranda_staf_payroll(p, hari):
    per = periode_aktif()
    if not per:
        return {"periode": None}
    masukan = db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, kg.nama_komponen, kg.sumber_komponen, kg.jenis_komponen,
               dp.nominal, dp.keterangan
          from hrm.detail_payroll dp
          join hrm.komponen_gaji kg using (komponen_id)
          join hrm.payroll_karyawan pk using (payroll_karyawan_id)
          join hrm.karyawan k on k.karyawan_id = pk.karyawan_id
         where pk.periode_payroll_id = %s and kg.sumber_komponen in ('FINANCE', 'LEMBUR')
         order by kg.sumber_komponen, k.nama_lengkap limit 10""", (per["periode_payroll_id"],))
    lembur = db.satu("""select coalesce(sum(total_jam), 0) as jam from hrm.lembur
                         where status_pengajuan = 'DISETUJUI' and tanggal between %s and %s""",
                     (per["periode_mulai"], per["periode_akhir"]))["jam"]
    return {"periode": per, "tahap": tahap_periode(per["status_periode"]),
            "ringkas": _ringkas_payroll(per["periode_payroll_id"]), "masukan": masukan, "lembur_jam": lembur,
            "saya_penghitung": per["dihitung_oleh_id"] == p.karyawan_id}


MODUL = ["CRM", "SCM", "FINANCE"]


def status_integrasi(hari):
    rows = db.semua("""select modul_mitra,
                              count(*) filter (where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')) as gagal,
                              count(*) filter (where (dibuat_pada at time zone 'Asia/Jakarta')::date = %s) as hari_ini,
                              max(dibuat_pada) as terakhir
                         from hrm.catatan_event group by modul_mitra""", (hari,))
    per = {r["modul_mitra"]: r for r in rows}
    urutan = MODUL + sorted(set(per) - set(MODUL))
    kosong = {"gagal": 0, "hari_ini": 0, "terakhir": None}
    return [{"modul": m, **{k: per.get(m, kosong)[k] for k in kosong}} for m in urutan]


def beranda_manajer_hr(p, hari):
    per = periode_aktif()
    keputusan = db.semua("""
        select * from (
          select k.karyawan_id, k.nama_lengkap as nama,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 'Mulai' as ket, c.tgl_mulai as tanggal
            from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id) join hrm.karyawan k using (karyawan_id)
           where c.status_pengajuan = 'DISETUJUI_TAHAP_1'
          union all
          select k.karyawan_id, k.nama_lengkap, 'Kontrak ' || kk.jenis_kontrak, 'Berakhir', kk.tgl_akhir
            from hrm.kontrak_kerja kk join hrm.karyawan k using (karyawan_id)
           where kk.tgl_akhir between %s and %s
        ) x order by tanggal""", (hari, hari + timedelta(days=60)))
    return {"periode": per, "ringkas": _ringkas_payroll(per["periode_payroll_id"]) if per else None,
            "keputusan": keputusan, "integrasi": status_integrasi(hari),
            "saya_penghitung": bool(per) and per["dihitung_oleh_id"] == p.karyawan_id}
```

- [ ] **Step 4: Ganti `api/hrm_api/web/beranda.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import kueri, menu
from .akses import pengguna_aktif
from .tampilan import hari_ini, render

router = APIRouter(include_in_schema=False)


@router.get("/")
def beranda(request: Request, p=Depends(pengguna_aktif)):
    jenis = menu.beranda_untuk(p.peran)
    if jenis is None:
        raise HTTPException(403)
    if jenis == "integrasi":
        return RedirectResponse("/integrasi", status_code=303)
    hari = hari_ini(request)
    data = getattr(kueri, f"beranda_{jenis}")(p, hari)
    return render(request, f"beranda/{jenis}.html", aktif="beranda", hari=hari, **data)
```

- [ ] **Step 5: `api/hrm_api/templates/beranda/karyawan.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div>
  <h1>Selamat {{ salam() }}, {{ pengguna.nama.split(' ')[0] }}</h1>
  <p class="sub">{{ tgl_panjang(hari) }}{% if jadwal and jadwal[0].tanggal == hari and jadwal[0].status_jadwal != 'LIBUR' %} · Shift {{ jadwal[0].nama_shift|lower }} {{ jam(jadwal[0].jam_mulai) }}–{{ jam(jadwal[0].jam_selesai) }}{% endif %}</p>
</div></div>

<div class="grid g-21">
  <section class="card" aria-labelledby="h-absen">
    <div class="card-h"><h2 id="h-absen">Absen hari ini</h2><span class="sp"></span>
      {% if not absen %}{{ k.pil('warn', 'Belum absen masuk') }}{% elif not absen.jam_pulang %}{{ k.pil('warn', 'Belum absen pulang') }}{% else %}{{ k.pil('ok', 'Lengkap') }}{% endif %}
    </div>
    <div class="absen">
      <div>
        <div class="jam">{{ jam(absen.jam_pulang or absen.jam_masuk) if absen and absen.jam_masuk else '--.--' }}</div>
        <div class="jam-k">{{ ikon('pin') }}{% if absen and absen.jam_pulang %}Pulang{% elif absen %}Masuk · {{ status(absen.status_absensi)[1] }}{% else %}Belum ada catatan hari ini{% endif %}</div>
      </div>
      <div class="track" aria-label="Tahap absen hari ini">
        <div class="{{ 'done' if absen and absen.jam_masuk else 'now' }}">{{ ('Masuk ' ~ jam(absen.jam_masuk)) if absen and absen.jam_masuk else 'Masuk' }}</div>
        <div class="{{ 'done' if absen and absen.jam_pulang else ('now' if absen and absen.jam_masuk else '') }}">Bekerja</div>
        <div class="{{ 'done' if absen and absen.jam_pulang else '' }}">{{ ('Pulang ' ~ jam(absen.jam_pulang)) if absen and absen.jam_pulang else 'Pulang' }}</div>
      </div>
      <a class="btn p" href="/absensi-saya">{{ ikon('clock') }}{% if not absen %}Absen masuk{% elif not absen.jam_pulang %}Absen pulang{% else %}Riwayat absen{% endif %}</a>
    </div>
    <div class="note mt">{{ ikon('info') }}<span>Lokasi absen dicek terhadap area kerja. Kalau lupa absen, ajukan koreksi dari halaman <a href="/absensi-saya">Absensi saya</a>.</span></div>
  </section>

  <section class="card" aria-labelledby="h-cuti">
    <div class="card-h"><h2 id="h-cuti">Sisa cuti tahunan</h2></div>
    {% if saldo %}{% set sisa = saldo.hak_hari - saldo.terpakai_hari %}
      <div class="besar"><span class="besar-n">{{ angka(sisa) }}</span><span class="muted">dari {{ angka(saldo.hak_hari) }} hari</span></div>
      <div class="meter mt-s" role="meter" aria-valuenow="{{ sisa }}" aria-valuemin="0" aria-valuemax="{{ saldo.hak_hari }}" aria-label="Sisa cuti tahunan"><i style="width:{{ (sisa / saldo.hak_hari * 100) if saldo.hak_hari else 0 }}%"></i></div>
      <div class="faint kecil mt-s">Terpakai {{ angka(saldo.terpakai_hari) }} hari · berlaku sampai 31 Des {{ hari.year }}</div>
    {% else %}
      {{ k.kosong('Saldo cuti belum diatur', 'Staf HR mengisi saldo cuti tahunan di awal tahun.', 'leave', 'netral') }}
    {% endif %}
    <div class="aksi"><a class="btn s sm" href="/cuti-saya">{{ ikon('plus') }}Ajukan cuti</a><a class="btn g sm" href="/cuti-saya">Ajukan lembur</a></div>
  </section>
</div>

<div class="grid g-3 mt">
  <section class="card">{{ k.kartu_h('Pengajuan saya', '/cuti-saya') }}
    {% if pengajuan %}<div class="list">{% for r in pengajuan %}
      <div class="row"><div class="t"><b>{{ r.judul }}</b><span>{{ tgl(r.tanggal) }}</span></div>{{ k.pil_status(r.status) }}</div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Belum ada pengajuan', 'Ajukan cuti atau lembur dari halaman Cuti & lembur.', 'leave', 'netral') }}{% endif %}
  </section>

  <section class="card">{{ k.kartu_h('Slip gaji terakhir', '/slip-saya', 'Buka') }}
    {% if slip %}
      <div class="faint kecil mt-s">Periode {{ slip.kode_periode }} · dibayar {{ tgl(slip.tgl_bayar_rencana) }}</div>
      <div class="money uang-besar">{{ rupiah(slip.gaji_bersih) }}</div>
      <div class="list">
        <div class="row"><div class="t"><span>Gaji kotor</span></div><span class="money kecil">{{ rupiah(slip.total_pendapatan) }}</span></div>
        <div class="row"><div class="t"><span>Potongan BPJS dan PPh 21</span></div><span class="money kecil muted">{{ rupiah(-slip.total_potongan) }}</span></div>
      </div>
    {% else %}{{ k.kosong('Belum ada slip yang terbit', 'Slip muncul di sini setelah Finance mengabarkan gaji sudah dibayar.', 'money', 'netral') }}{% endif %}
  </section>

  <section class="card">{{ k.kartu_h('Jadwal minggu ini', '/jadwal-saya') }}
    {% if jadwal %}<div class="list">{% for j in jadwal %}
      <div class="row">
        <div class="tgl-kotak"><span>{{ hari_singkat(j.tanggal) }}</span><b{% if j.tanggal == hari %} class="hari-ini"{% endif %}>{{ j.tanggal.day }}</b></div>
        <div class="t"><b>{{ 'Libur' if j.status_jadwal == 'LIBUR' else j.nama_shift }}</b><span>{% if j.status_jadwal == 'LIBUR' %}Tidak ada shift{% else %}{{ jam(j.jam_mulai) }}–{{ jam(j.jam_selesai) }}{% if j.lokasi_tugas %} · {{ j.lokasi_tugas }}{% endif %}{% endif %}</span></div>
        {% if j.tanggal == hari %}{{ k.pil('info', 'Hari ini') }}{% endif %}
      </div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Belum ada jadwal', 'Jadwal shift minggu ini belum dibuat Staf HR.', 'cal', 'netral') }}{% endif %}
  </section>
</div>

{% for s in sertifikat %}
<section class="card mt banner">
  <span class="av lg" style="--c:var(--warn)">{{ ikon('badge') }}</span>
  <div class="banner-t"><b>{{ s.nama_sertifikat }} berakhir {{ tgl(s.tgl_kedaluwarsa) }} {{ s.tgl_kedaluwarsa.year }}</b>
    <div class="muted kecil">{{ s.sisa_hari }} hari lagi. Teknisi tanpa sertifikat aktif tidak muncul di daftar teknisi tersedia untuk CRM.</div></div>
</section>
{% endfor %}
{% endblock %}
```

- [ ] **Step 6: `api/hrm_api/templates/beranda/atasan.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div>
  <h1>Selamat {{ salam() }}, {{ pengguna.nama.split(' ')[0] }}</h1>
  <p class="sub">{{ tgl_panjang(hari) }} · Tim Anda, {{ tim|length }} orang</p>
</div><div class="sp"></div><a class="btn s" href="/absensi-saya">{{ ikon('clock') }}Absensi saya</a></div>

{{ k.strip([
  ('Hadir hari ini', hadir ~ '<small>dari ' ~ tim|length ~ '</small>', (jumlah_cuti ~ ' orang cuti') if jumlah_cuti else 'tidak ada yang cuti', ''),
  ('Menunggu keputusan Anda', antrean|length, 'pengajuan cuti dan lembur', ''),
  ('Lembur tim bulan ini', angka(lembur_jam) ~ '<small>jam</small>', 'yang sudah disetujui', ''),
]) }}

<div class="grid g-21 mt rata-atas">
  <section class="card">{{ k.kartu_h('Menunggu keputusan Anda', '/persetujuan') }}
    {% if antrean %}<div class="list">{% for a in antrean %}
      <div class="row">{{ k.av(a.nama, a.karyawan_id) }}
        <div class="t"><b>{{ a.nama }} · {{ a.judul }}</b><span>{{ tgl(a.tanggal) }}{% if a.sampai != a.tanggal %}–{{ tgl(a.sampai) }}{% endif %}{% if a.alasan %} · {{ a.alasan }}{% endif %}</span></div>
        <a class="btn s sm" href="/persetujuan">Tinjau</a></div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Semua pengajuan sudah diputuskan', 'Pengajuan baru dari tim akan muncul di sini.') }}{% endif %}
  </section>

  <section class="card">{{ k.kartu_h('Kehadiran tim', '/tim') }}
    {% if tim %}<div class="list">{% for t in tim %}
      <div class="row">{{ k.av(t.nama, t.karyawan_id, 'sm') }}
        <div class="t"><b>{{ t.nama }}</b><span>{% if t.cuti %}Sedang cuti{% elif t.jam_masuk %}Masuk {{ jam(t.jam_masuk) }}{% else %}Belum absen{% endif %}</span></div>
        {% if t.cuti %}{{ k.pil('leave', 'Cuti') }}{% elif t.status_absensi %}{{ k.pil_status(t.status_absensi) }}{% else %}{{ k.pil_status('BELUM') }}{% endif %}</div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Belum ada anggota tim', 'Anggota tim diatur lewat kolom atasan di data karyawan.', 'team', 'netral') }}{% endif %}
  </section>
</div>
{% endblock %}
```

- [ ] **Step 7: `api/hrm_api/templates/beranda/staf_hr.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div><h1>Beranda SDM</h1><p class="sub">{{ tgl_panjang(hari) }}</p></div>
  <div class="sp"></div><a class="btn p" href="/karyawan">{{ ikon('plus') }}Tambah karyawan</a></div>

{{ k.strip([
  ('Karyawan aktif', ringkas.aktif, ringkas.departemen ~ ' departemen', ''),
  ('Hadir hari ini', ringkas.hadir ~ '<small>dari ' ~ ringkas.aktif ~ '</small>', 'sudah absen masuk', ''),
  ('Cuti menunggu', ringkas.cuti_menunggu, 'diajukan atau tahap 2', ''),
  ('Event integrasi gagal', ringkas.event_gagal, 'buka Integrasi modul' if ringkas.event_gagal else 'semua terkirim', 'bad' if ringkas.event_gagal else ''),
]) }}

<div class="grid g-2 mt rata-atas">
  <section class="card">{{ k.kartu_h('Perlu ditindak') }}
    {% if tindak %}<div class="list">{% for r in tindak %}
      <div class="row">{{ k.av(r.nama, r.karyawan_id) }}
        <div class="t"><b>{{ r.judul }}</b><span>{{ r.ket }} {{ tgl(r.tanggal) }} {{ r.tanggal.year }}</span></div>
        {% if r.sisa_hari is not none %}{{ k.pil('warn', r.sisa_hari ~ ' hari') }}{% endif %}</div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Tidak ada yang perlu ditindak', 'Onboarding, koreksi absen, kontrak, dan sertifikat yang hampir habis muncul di sini.') }}{% endif %}
  </section>

  <section class="card">{{ k.kartu_h('Karyawan per departemen') }}
    <table class="tbl mt-s">
      <thead><tr><th>Departemen</th><th class="r">Orang</th><th class="lebar-meter"><span class="sr">Proporsi</span></th></tr></thead>
      <tbody>{% for d in departemen %}
        <tr><td>{{ d.nama_departemen }}</td><td class="r money">{{ d.jumlah }}</td><td><div class="meter"><i style="width:{{ d.jumlah / dep_maks * 100 }}%"></i></div></td></tr>
      {% endfor %}</tbody>
    </table>
  </section>
</div>
{% endblock %}
```

- [ ] **Step 8: `api/hrm_api/templates/beranda/staf_payroll.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
{% if not periode %}
<div class="head"><div><h1>Payroll</h1><p class="sub">{{ tgl_panjang(hari) }}</p></div></div>
<section class="card">{{ k.kosong('Belum ada periode payroll', 'Periode dibuat dari halaman Periode payroll.', 'money', 'netral') }}</section>
{% else %}
<div class="head"><div>
  <h1>Payroll {{ periode.kode_periode }}</h1>
  <p class="sub">{{ tgl(periode.periode_mulai) }} – {{ tgl(periode.periode_akhir) }} {{ periode.periode_akhir.year }} · dibayar {{ tgl(periode.tgl_bayar_rencana) }}</p>
</div><div class="sp"></div>{{ k.pil_status(periode.status_periode) }}</div>

<section class="card">{{ k.kartu_h('Tahap periode', '/payroll', 'Buka periode') }}
  <ol class="pipe">{% for t in tahap %}
    <li class="{{ t.keadaan }}"><div class="node"><span class="dot">{% if t.keadaan == 'done' %}{{ ikon('ok') }}{% else %}{{ loop.index }}{% endif %}</span><span class="ln"></span></div><b>{{ t.judul }}</b><span>{{ t.ket }}</span></li>
  {% endfor %}</ol>
  {% if saya_penghitung %}<div class="note mt">{{ ikon('info') }}<span>Anda yang menghitung periode ini, jadi Anda tidak bisa menyetujuinya. Database menolak persetujuan dari penghitung yang sama.</span></div>{% endif %}
</section>

<div class="mt">{{ k.strip([
  ('Karyawan dihitung', ringkas.orang, '', ''),
  ('Gaji kotor', rupiah(ringkas.bruto), '', ''),
  ('Gaji bersih', rupiah(ringkas.bersih), '', ''),
  ('Lembur disetujui', angka(lembur_jam) ~ '<small>jam</small>', 'dalam periode ini', ''),
]) }}</div>

<section class="card mt">{{ k.kartu_h('Masukan dari lembur dan Finance', '/payroll', 'Semua masukan') }}
  {% if masukan %}<div class="tbl-wrap"><table class="tbl mt-s">
    <thead><tr><th>Karyawan</th><th>Komponen</th><th>Sumber</th><th class="r">Nilai</th></tr></thead>
    <tbody>{% for m in masukan %}
      <tr>
        <td><div class="who">{{ k.av(m.nama, m.karyawan_id, 'sm') }}<div><b>{{ m.nama }}</b><span class="mono">{{ m.karyawan_id }}</span></div></div></td>
        <td>{{ m.nama_komponen }}{% if m.keterangan %}<div class="faint kecil">{{ m.keterangan }}</div>{% endif %}</td>
        <td>{{ k.pil('info', 'Finance') if m.sumber_komponen == 'FINANCE' else k.pil('', 'Lembur') }}</td>
        <td class="r money">{{ rupiah(-m.nominal if m.jenis_komponen == 'POTONGAN' else m.nominal) }}</td>
      </tr>
    {% endfor %}</tbody>
  </table></div>
  {% else %}{{ k.kosong('Belum ada masukan', 'Lembur yang disetujui dan komisi atau pinjaman dari Finance muncul di sini.', 'doc', 'netral') }}{% endif %}
</section>
{% endif %}
{% endblock %}
```

- [ ] **Step 9: `api/hrm_api/templates/beranda/manajer_hr.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div>
  <h1>Selamat {{ salam() }}, {{ pengguna.nama.split(' ')[0] }}</h1>
  <p class="sub">{{ tgl_panjang(hari) }}</p>
</div></div>

{% if periode %}
<section class="card" aria-labelledby="h-pay">
  <div class="card-h"><h2 id="h-pay">Payroll {{ periode.kode_periode }}{{ ' siap disetujui' if periode.status_periode == 'CALCULATED' else '' }}</h2><span class="sp"></span>{{ k.pil_status(periode.status_periode) }}</div>
  <div class="mt">{{ k.strip([
    ('Gaji kotor', rupiah(ringkas.bruto), '', ''),
    ('Gaji bersih', rupiah(ringkas.bersih), '', ''),
    ('Biaya perusahaan', rupiah(ringkas.biaya), 'gaji kotor + iuran perusahaan', ''),
    ('Karyawan dihitung', ringkas.orang, '', ''),
  ], 'strip-dalam') }}</div>
  {% if periode.status_periode == 'CALCULATED' %}
    {% if saya_penghitung %}
      <div class="note mt">{{ ikon('info') }}<span>Anda yang menghitung periode ini, jadi persetujuan harus dilakukan Manajer HR lain.</span></div>
    {% else %}
      <div class="aksi"><a class="btn p" href="/keputusan">{{ ikon('send') }}Tinjau dan setujui</a><a class="btn s" href="/payroll">Rincian per pusat biaya</a></div>
    {% endif %}
  {% endif %}
</section>
{% endif %}

<div class="grid g-2 mt rata-atas">
  <section class="card">{{ k.kartu_h('Keputusan lain', '/keputusan') }}
    {% if keputusan %}<div class="list">{% for r in keputusan %}
      <div class="row">{{ k.av(r.nama, r.karyawan_id) }}
        <div class="t"><b>{{ r.judul }} · {{ r.nama }}</b><span>{{ r.ket }} {{ tgl(r.tanggal) }} {{ r.tanggal.year }}</span></div>
        <a class="btn s sm" href="/keputusan">Tinjau</a></div>
    {% endfor %}</div>
    {% else %}{{ k.kosong('Tidak ada keputusan yang menunggu', 'Cuti tahap 2 dan kontrak yang hampir habis muncul di sini.') }}{% endif %}
  </section>

  <section class="card">{{ k.kartu_h('Integrasi modul', '/integrasi', 'Log event') }}
    <div class="list">{% for m in integrasi %}
      <div class="row"><div class="t"><b>{{ nama_modul(m.modul) }}</b><span>{% if m.terakhir %}Terakhir {{ tgl(m.terakhir) }} {{ jam(m.terakhir) }}{% else %}Belum ada event{% endif %}</span></div>
        {% if m.gagal %}{{ k.pil('bad', m.gagal ~ ' gagal') }}{% elif m.terakhir %}{{ k.pil('ok', 'Tersambung') }}{% else %}{{ k.pil('', 'Belum ada') }}{% endif %}</div>
    {% endfor %}</div>
  </section>
</div>
{% endblock %}
```

- [ ] **Step 10: Jalankan tes**

```powershell
.venv\Scripts\python scripts\uji_lokal.py
```

Expected: `44 passed`.

- [ ] **Step 11: Commit**

```powershell
git add hrm_api/web/kueri.py hrm_api/web/beranda.py hrm_api/templates/beranda tests/test_web.py
git commit -m "Tambah beranda untuk lima peran"
```

---

### Task 9: Halaman placeholder dan akses per menu

**Files:**
- Modify: `api/hrm_api/web/placeholder.py`
- Create: `api/hrm_api/templates/placeholder.html`
- Test: `api/tests/test_web.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

```python
@pytest.mark.parametrize("username", DEMO)
def test_menu_dan_akses_sesuai_peran(client, username):
    masuk(client, username)
    p = kueri.pengguna_demo([username])[0]
    boleh = {m.url for m in menu.menu_untuk(p.peran)}
    html = client.get("/integrasi" if menu.beranda_untuk(p.peran) == "integrasi" else "/").text
    nav = re.search(r'<nav class="nav" id="nav">(.*?)</nav>', html, re.S).group(1)
    assert set(re.findall(r'href="([^"]+)"', nav)) == boleh
    for m in menu.MENU:
        r = client.get(m.url, follow_redirects=False)
        assert r.status_code == (200 if m.url in boleh else 403), (username, m.url)
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py -k menu_dan_akses
```

Expected: FAIL, URL seperti `/absensi-saya` menjawab 404.

- [ ] **Step 3: `api/hrm_api/web/placeholder.py`**

```python
"""Halaman menu yang modulnya belum dibangun. Route dibuat otomatis dari menu.MENU."""
from fastapi import APIRouter, Depends, Request

from . import menu
from .akses import butuh_menu
from .tampilan import render

router = APIRouter(include_in_schema=False)


def _halaman(m):
    def halaman(request: Request, p=Depends(butuh_menu(m.kunci))):
        return render(request, "placeholder.html", aktif=m.kunci, rencana=m.rencana)
    return halaman


for _m in menu.MENU:
    if _m.placeholder:
        router.add_api_route(_m.url, _halaman(_m), methods=["GET"], name=f"menu_{_m.kunci}")
```

- [ ] **Step 4: `api/hrm_api/templates/placeholder.html`**

```html
{% extends "dasar.html" %}
{% block isi %}
<div class="head"><div><h1>{{ judul_halaman }}</h1><p class="sub">Halaman ini dibangun di tahap modul berikutnya.</p></div></div>
<div class="ph">
  <b>Isi yang direncanakan</b>
  <ul>{% for x in rencana %}<li>{{ x }}</li>{% endfor %}</ul>
  <a class="btn s sm" href="/">Kembali ke Beranda</a>
</div>
{% endblock %}
```

Tes ini juga memanggil `/akun` dan `/integrasi`, yang baru dibuat di Task 10 dan 11, jadi untuk sementara tes ini masih gagal di dua URL itu. Lanjutkan ke Task 10 tanpa commit terpisah kalau ingin semua hijau, atau commit sekarang dengan catatan tersebut.

- [ ] **Step 5: Commit**

```powershell
git add hrm_api/web/placeholder.py hrm_api/templates/placeholder.html tests/test_web.py
git commit -m "Tambah halaman placeholder untuk menu modul"
```

---

### Task 10: Akun & peran

**Files:**
- Modify: `api/hrm_api/web/akun.py`
- Create: `api/hrm_api/templates/akun.html`
- Test: `api/tests/test_web.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

```python
def test_staf_hr_membuat_akun(client):
    masuk(client, "lina")
    r = client.post("/akun", data={"karyawan_id": "EMP-0004", "username": "maya", "password": "maya-rahasia-1",
                                   "peran": ["KARYAWAN"], "csrf": csrf(client, "/akun")}, follow_redirects=False)
    assert r.status_code == 303
    assert masuk(client, "maya", "maya-rahasia-1").status_code == 303


def test_buat_akun_tanpa_csrf_ditolak(client):
    masuk(client, "lina")
    r = client.post("/akun", data={"karyawan_id": "EMP-0005", "username": "fajar", "password": "fajar-rahasia",
                                   "peran": ["KARYAWAN"]}, follow_redirects=False)
    assert r.status_code == 400


def test_tidak_bisa_mencabut_akses_akun_sendiri(client):
    masuk(client, "lina")
    pid = kueri.pengguna_demo(["lina"])[0].pengguna_id
    r = client.post(f"/akun/{pid}/peran", data={"peran": ["KARYAWAN"], "csrf": csrf(client, "/akun")})
    assert r.status_code == 400 and "tidak bisa mencabut" in r.text


def test_akun_nonaktif_langsung_tertolak(client):
    masuk(client, "rina")
    sesi_rina = client.cookies.get("hrm_sesi")
    masuk(client, "sari")
    pid = kueri.pengguna_demo(["rina"])[0].pengguna_id
    r = client.post(f"/akun/{pid}/status", data={"aktif": "0", "csrf": csrf(client, "/akun")},
                    follow_redirects=False)
    assert r.status_code == 303
    client.cookies.clear()
    client.cookies.set("hrm_sesi", sesi_rina)
    assert client.get("/", follow_redirects=False).status_code == 303
    kueri.ubah_status(pid, True)
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py -k akun
```

Expected: FAIL, `/akun` menjawab 404.

- [ ] **Step 3: `api/hrm_api/web/akun.py`**

```python
import re

from fastapi import APIRouter, Depends, Form, Request

from . import kueri, menu
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, render

router = APIRouter(include_in_schema=False)
PILIHAN = ["KARYAWAN", "ATASAN", "STAF_HR", "STAF_PAYROLL", "MANAJER_HR", "ADMIN_SISTEM"]


def _halaman(request, status=200, **ctx):
    return render(request, "akun.html", status=status, aktif="akun", daftar=kueri.daftar_akun(),
                  pilihan=PILIHAN, label=menu.LABEL_PERAN, **ctx)


def _bersihkan(peran):
    return [x for x in peran if x in PILIHAN]


@router.get("/akun")
def daftar(request: Request, p=Depends(butuh_menu("akun"))):
    return _halaman(request)


@router.post("/akun")
def buat(request: Request, karyawan_id: str = Form(""), username: str = Form(""), password: str = Form(""),
         peran: list[str] = Form([]), csrf: str = Form(""), p=Depends(butuh_menu("akun"))):
    cek_csrf(request, csrf)
    username = username.strip().lower()
    peran = _bersihkan(peran)
    galat = None
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", username):
        galat = "Username 3 sampai 30 karakter: huruf kecil, angka, titik, minus, atau garis bawah."
    elif len(password) < 8:
        galat = "Password awal minimal 8 karakter."
    elif not peran:
        galat = "Pilih minimal satu peran."
    elif kueri.username_dipakai(username):
        galat = f"Username {username} sudah dipakai. Pilih yang lain."
    elif kueri.karyawan_punya_akun(karyawan_id):
        galat = "Karyawan ini sudah punya akun."
    if galat:
        return _halaman(request, status=400, galat=galat,
                        isian={"karyawan_id": karyawan_id, "username": username, "peran": peran})
    kueri.buat_akun(karyawan_id, username, password, peran)
    return alihkan("/akun", f"Akun {username} dibuat")


@router.post("/akun/{pengguna_id}/peran")
def ganti_peran(request: Request, pengguna_id: int, peran: list[str] = Form([]), csrf: str = Form(""),
                p=Depends(butuh_menu("akun"))):
    cek_csrf(request, csrf)
    peran = _bersihkan(peran)
    if not peran:
        return _halaman(request, status=400, galat="Pilih minimal satu peran.")
    if pengguna_id == p.pengguna_id and not menu.boleh(frozenset(peran), "akun"):
        return _halaman(request, status=400,
                        galat="Anda tidak bisa mencabut akses Akun & peran dari akun Anda sendiri.")
    kueri.ubah_peran(pengguna_id, peran)
    return alihkan("/akun", "Peran disimpan")


@router.post("/akun/{pengguna_id}/status")
def ganti_status(request: Request, pengguna_id: int, aktif: str = Form("1"), csrf: str = Form(""),
                 p=Depends(butuh_menu("akun"))):
    cek_csrf(request, csrf)
    if pengguna_id == p.pengguna_id:
        return _halaman(request, status=400, galat="Anda tidak bisa menonaktifkan akun Anda sendiri.")
    kueri.ubah_status(pengguna_id, aktif == "1")
    return alihkan("/akun", "Akun diaktifkan" if aktif == "1" else "Akun dinonaktifkan")


@router.post("/akun/{pengguna_id}/password")
def ganti_password(request: Request, pengguna_id: int, password: str = Form(""), csrf: str = Form(""),
                   p=Depends(butuh_menu("akun"))):
    cek_csrf(request, csrf)
    if len(password) < 8:
        return _halaman(request, status=400, galat="Password baru minimal 8 karakter.")
    kueri.atur_password(pengguna_id, password)
    return alihkan("/akun", "Password diatur ulang")
```

- [ ] **Step 4: `api/hrm_api/templates/akun.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div><h1>Akun & peran</h1><p class="sub">Siapa bisa masuk dan menu apa yang ia lihat. Satu orang boleh punya lebih dari satu peran.</p></div></div>

{% set belum = daftar | selectattr('pengguna_id', 'none') | list %}
<section class="card" aria-labelledby="h-buat">
  <div class="card-h"><h2 id="h-buat">Buat akun</h2></div>
  {% if galat %}<div class="note galat mt-s" role="alert">{{ ikon('info') }}<span>{{ galat }}</span></div>{% endif %}
  {% if belum %}
  <form class="form-akun" method="post" action="/akun" data-sibuk>
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <div class="field"><label for="kid">Karyawan</label>
      <select id="kid" name="karyawan_id" required>{% for r in belum %}<option value="{{ r.karyawan_id }}"{% if isian and isian.karyawan_id == r.karyawan_id %} selected{% endif %}>{{ r.nama }} · {{ r.jabatan }}</option>{% endfor %}</select></div>
    <div class="field"><label for="un">Username</label>
      <input id="un" name="username" required pattern="[a-z0-9._\-]{3,30}" value="{{ isian.username if isian else '' }}" autocomplete="off" spellcheck="false"></div>
    <div class="field"><label for="pwa">Password awal</label>
      <input id="pwa" name="password" type="password" minlength="8" required autocomplete="new-password"></div>
    <fieldset><legend>Peran</legend><div class="cek-grup">{% for x in pilihan %}
      <label class="cek"><input type="checkbox" name="peran" value="{{ x }}"{% if (isian and x in isian.peran) or (not isian and x == 'KARYAWAN') %} checked{% endif %}>{{ label[x] }}</label>
    {% endfor %}</div></fieldset>
    <div><button class="btn p">{{ ikon('plus') }}Buat akun</button></div>
  </form>
  {% else %}{{ k.kosong('Semua karyawan aktif sudah punya akun', 'Karyawan baru akan muncul di sini setelah datanya dibuat.') }}{% endif %}
</section>

<section class="card mt"><div class="card-h"><h2>Akun yang ada</h2></div>
  <div class="tbl-wrap"><table class="tbl mt-s">
    <thead><tr><th>Karyawan</th><th>Username</th><th>Peran</th><th>Login terakhir</th><th><span class="sr">Ubah</span></th></tr></thead>
    <tbody>{% for r in daftar if r.pengguna_id %}
      <tr{% if not r.is_aktif %} class="redup"{% endif %}>
        <td><div class="who">{{ k.av(r.nama, r.karyawan_id, 'sm') }}<div><b>{{ r.nama }}</b><span class="mono">{{ r.karyawan_id }}</span></div></div></td>
        <td class="mono">{{ r.username }}</td>
        <td><div class="pil-baris">{% for x in r.peran %}{{ k.pil('' if x == 'KARYAWAN' else 'info', label[x]) }}{% endfor %}{% if not r.is_aktif %}{{ k.pil('bad', 'Nonaktif') }}{% endif %}</div></td>
        <td class="muted">{{ (tgl(r.login_terakhir) ~ ' ' ~ jam(r.login_terakhir)) if r.login_terakhir else 'Belum pernah' }}</td>
        <td class="r"><details class="ubah"><summary class="btn g sm">Ubah</summary><div class="ubah-isi">
          <form method="post" action="/akun/{{ r.pengguna_id }}/peran" data-sibuk>
            <input type="hidden" name="csrf" value="{{ csrf }}">
            <div class="cek-grup">{% for x in pilihan %}<label class="cek"><input type="checkbox" name="peran" value="{{ x }}"{% if x in r.peran %} checked{% endif %}>{{ label[x] }}</label>{% endfor %}</div>
            <button class="btn s sm">Simpan peran</button>
          </form>
          <form class="baris-form" method="post" action="/akun/{{ r.pengguna_id }}/password" data-sibuk>
            <input type="hidden" name="csrf" value="{{ csrf }}">
            <input class="input polos" name="password" type="password" minlength="8" required placeholder="Password baru" aria-label="Password baru untuk {{ r.username }}" autocomplete="new-password">
            <button class="btn s sm">Atur ulang</button>
          </form>
          <form method="post" action="/akun/{{ r.pengguna_id }}/status" data-sibuk>
            <input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="aktif" value="{{ '0' if r.is_aktif else '1' }}">
            <button class="btn {{ 'g' if r.is_aktif else 's' }} sm">{{ 'Nonaktifkan akun' if r.is_aktif else 'Aktifkan lagi' }}</button>
          </form>
        </div></details></td>
      </tr>
    {% endfor %}</tbody>
  </table></div>
</section>
{% endblock %}
```

- [ ] **Step 5: Jalankan tes, lalu commit**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py -k akun
git add hrm_api/web/akun.py hrm_api/templates/akun.html tests/test_web.py
git commit -m "Tambah halaman Akun & peran"
```

Expected: 4 tes akun lolos.

---

### Task 11: Integrasi modul

**Files:**
- Modify: `api/hrm_api/web/integrasi.py`, `api/hrm_api/web/kueri.py` (tambah)
- Create: `api/hrm_api/templates/integrasi.html`
- Test: `api/tests/test_web.py` (tambah)

- [ ] **Step 1: Tambah tes yang gagal**

```python
def test_integrasi_saring_dan_kirim_ulang(client):
    db.satu("""insert into hrm.catatan_event (event_id, arah, jenis_event, modul_mitra, payload, status_proses, jumlah_percobaan)
               values ('uji-gagal-1', 'KELUAR', 'employee.hired', 'SCM', '{}', 'DEAD_LETTER', 4)
               on conflict do nothing returning 1""")
    masuk(client, "sari")
    r = client.get("/integrasi?f=gagal")
    assert r.status_code == 200 and "employee.hired" in r.text and "Kirim ulang yang gagal" in r.text
    r = client.post("/integrasi/kirim-ulang", data={"csrf": csrf(client, "/integrasi")}, follow_redirects=False)
    assert r.status_code == 303
    assert db.satu("select status_proses from hrm.catatan_event where event_id = 'uji-gagal-1'")["status_proses"] == "MENUNGGU"
```

- [ ] **Step 2: Jalankan, pastikan gagal**

```powershell
.venv\Scripts\python scripts\uji_lokal.py tests/test_web.py -k integrasi
```

Expected: FAIL, `/integrasi` menjawab 404.

- [ ] **Step 3: Tambah ke `api/hrm_api/web/kueri.py`**

```python
# ---------- Integrasi modul ----------

SARINGAN = {
    "semua": "true",
    "gagal": "arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')",
    "masuk": "arah = 'MASUK'",
    "keluar": "arah = 'KELUAR'",
}


def daftar_event(saring, cari):
    return db.semua(f"""
        select event_id, arah, jenis_event, modul_mitra, status_proses, jumlah_percobaan, coba_lagi_pada, dibuat_pada
          from hrm.catatan_event
         where {SARINGAN[saring]} and (jenis_event ilike %(q)s or modul_mitra ilike %(q)s)
         order by dibuat_pada desc limit 50""", {"q": f"%{cari}%"})


def jumlah_saringan():
    kolom = ", ".join(f"count(*) filter (where {kondisi}) as {nama}" for nama, kondisi in SARINGAN.items())
    return db.satu(f"select {kolom} from hrm.catatan_event")


def kirim_ulang_gagal():
    rows = db.semua("""update hrm.catatan_event set status_proses = 'MENUNGGU', coba_lagi_pada = null
                        where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')
                       returning event_id""")
    return len(rows)
```

`SARINGAN` hanya berisi teks tetap milik kode, bukan masukan pengguna; nilai `f` dari URL dicocokkan dulu ke kuncinya di route.

- [ ] **Step 4: `api/hrm_api/web/integrasi.py`**

```python
from fastapi import APIRouter, Depends, Form, Request

from . import kueri
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


@router.get("/integrasi")
def integrasi(request: Request, f: str = "semua", q: str = "", p=Depends(butuh_menu("integrasi"))):
    f = f if f in kueri.SARINGAN else "semua"
    return render(request, "integrasi.html", aktif="integrasi", saring=f, cari=q,
                  events=kueri.daftar_event(f, q), jumlah=kueri.jumlah_saringan(),
                  modul=kueri.status_integrasi(hari_ini(request)))


@router.post("/integrasi/kirim-ulang")
def kirim_ulang(request: Request, csrf: str = Form(""), p=Depends(butuh_menu("integrasi"))):
    cek_csrf(request, csrf)
    n = kueri.kirim_ulang_gagal()
    return alihkan("/integrasi", f"{n} event dijadwalkan kirim ulang" if n else "Tidak ada event yang gagal")
```

- [ ] **Step 5: `api/hrm_api/templates/integrasi.html`**

```html
{% extends "dasar.html" %}
{% import "_komponen.html" as k %}
{% block isi %}
<div class="head"><div><h1>Integrasi modul</h1><p class="sub">Event antara HRM dan modul lain. 50 catatan terbaru.</p></div>
  <div class="sp"></div>
  {% if jumlah.gagal %}<form method="post" action="/integrasi/kirim-ulang" data-sibuk><input type="hidden" name="csrf" value="{{ csrf }}"><button class="btn s">{{ ikon('refresh') }}Kirim ulang yang gagal</button></form>{% endif %}
</div>

<div class="strip" style="--n:{{ modul|length }}">{% for m in modul %}
  <div><div class="k">{{ nama_modul(m.modul) }}</div>
    <div class="v-pil">{% if m.gagal %}{{ k.pil('bad', m.gagal ~ ' gagal') }}{% elif m.terakhir %}{{ k.pil('ok', 'Tersambung') }}{% else %}{{ k.pil('', 'Belum ada event') }}{% endif %}</div>
    <div class="d">{{ m.hari_ini }} event hari ini</div></div>
{% endfor %}</div>

<section class="card mt">
  <div class="card-h saring">
    <form method="get" action="/integrasi" class="seg" role="group" aria-label="Saring event">
      <input type="hidden" name="q" value="{{ cari }}">
      {% for kunci, label in [('semua', 'Semua'), ('gagal', 'Gagal'), ('masuk', 'Masuk'), ('keluar', 'Keluar')] %}
        <button class="chip" name="f" value="{{ kunci }}" aria-pressed="{{ 'true' if saring == kunci else 'false' }}">{{ label }}<span class="n">{{ jumlah[kunci] }}</span></button>
      {% endfor %}
    </form>
    <span class="sp"></span>
    <form method="get" action="/integrasi" class="input-w" role="search">
      <input type="hidden" name="f" value="{{ saring }}">
      {{ ikon('search') }}<input class="input" name="q" value="{{ cari }}" placeholder="Cari event atau modul" aria-label="Cari event atau modul">
    </form>
  </div>
  <div class="tbl-wrap"><table class="tbl mt-s">
    <thead><tr><th>Waktu</th><th>Arah</th><th>Event</th><th>Modul</th><th>Status</th></tr></thead>
    <tbody>{% for e in events %}
      <tr>
        <td class="mono">{{ tgl(e.dibuat_pada) }} {{ jam(e.dibuat_pada) }}</td>
        <td>{{ 'Masuk' if e.arah == 'MASUK' else 'Keluar' }}</td>
        <td class="mono">{{ e.jenis_event }}</td>
        <td>{{ nama_modul(e.modul_mitra) }}</td>
        <td>{{ k.pil_status(e.status_proses) }}{% if e.jumlah_percobaan and e.status_proses not in ('TERKIRIM', 'DIPROSES') %}<div class="faint kecil">percobaan ke-{{ e.jumlah_percobaan }}{% if e.coba_lagi_pada %} · dicoba lagi {{ jam(e.coba_lagi_pada) }}{% endif %}</div>{% endif %}</td>
      </tr>
    {% else %}
      <tr><td colspan="5">{{ k.kosong('Tidak ada event yang cocok', 'Coba kata lain atau pilih saringan Semua.', 'search', 'netral') }}</td></tr>
    {% endfor %}</tbody>
  </table></div>
</section>
{% endblock %}
```

- [ ] **Step 6: Jalankan semua tes**

```powershell
.venv\Scripts\python scripts\uji_lokal.py
```

Expected: semua lolos (17 integrasi + 15 unit + 22 web = `54 passed`, termasuk 5 kasus parametrize menu).

- [ ] **Step 7: Commit**

```powershell
git add hrm_api/web/integrasi.py hrm_api/web/kueri.py hrm_api/templates/integrasi.html tests/test_web.py
git commit -m "Tambah halaman Integrasi modul"
```

---

### Task 12: Kontrak OpenAPI tetap, pemeriksaan browser, dan README

**Files:**
- Modify: `api/README.md`, `README.md`
- Check: `api/openapi.json` tidak berubah

- [ ] **Step 1: Pastikan kontrak API tidak berubah**

```powershell
.venv\Scripts\python -m hrm_api.cli ekspor-openapi openapi-baru.json
fc.exe openapi.json openapi-baru.json
Remove-Item openapi-baru.json
```

Expected: `FC: no differences encountered`. Route web memakai `include_in_schema=False`, jadi `/docs` tetap hanya berisi API integrasi.

- [ ] **Step 2: Siapkan Supabase dan akun demo**

Jalankan blok insert EMP-0010 dari Task 5 Step 1 di SQL Editor Supabase, isi `DEMO=1`, `DEMO_PASSWORD`, dan `HARI_DEMO=2026-11-24` di `api/.env`, lalu:

```powershell
.venv\Scripts\python -m hrm_api.cli akun-demo
.\jalankan.ps1 -Lokal
```

Expected: `Akun demo dibuat: rina, teguh, lina, dimas, sari`, lalu API siap di `http://127.0.0.1:5000`.

- [ ] **Step 3: Periksa di browser**

Buka `http://127.0.0.1:5000/masuk` dan periksa, di lebar 1280, 768, dan 375 px, tema terang dan gelap:

1. Halaman masuk: gelombang bergerak, pesan galat muncul di bawah password saat salah, tombol akun demo mengisi username.
2. Setiap akun demo: beranda sesuai mockup, angka di menu sesuai data, Ctrl K membuka pencarian, `[` menciutkan sidebar, tema tersimpan setelah muat ulang.
3. Akun & peran: buat akun, ubah peran, nonaktifkan, toast muncul setelah aksi.
4. Integrasi modul: saringan dan pencarian bekerja.
5. Console browser tanpa galat.

Bandingkan dengan `mockup/fondasi.html`. Perbedaan yang disengaja: tombol aksi beranda mengarah ke halaman modul, dan tidak ada pilihan "Lihat sebagai".

- [ ] **Step 4: Tambah bagian dashboard ke `api/README.md`**

Tambahkan setelah bagian "Menjalankan":

````markdown
## Dashboard web

Dashboard dibuka di alamat yang sama dengan API: `http://127.0.0.1:5000/` di laptop, atau alamat
ngrok untuk orang lain. `/api/v1/...` tetap untuk kelompok lain, halaman lain untuk staf HR dan karyawan.

Akun pertama:

```powershell
.venv\Scripts\python -m hrm_api.cli buat-akun EMP-0002 sari --peran KARYAWAN,MANAJER_HR
.venv\Scripts\python -m hrm_api.cli akun-demo    # 5 akun demo, password dari DEMO_PASSWORD
```

Selebihnya akun dibuat dari halaman Akun & peran.

### Menambah halaman modul

1. Di `hrm_api/web/menu.py`, cari entri menu modulnya dan kosongkan `rencana` (atau tambah entri baru).
2. Buat `hrm_api/web/<modul>.py`:

   ```python
   from fastapi import APIRouter, Depends, Request
   from .akses import butuh_menu
   from .tampilan import render

   router = APIRouter(include_in_schema=False)

   @router.get("/cuti-saya")
   def cuti_saya(request: Request, p=Depends(butuh_menu("cuti_saya"))):
       return render(request, "cuti/saya.html", aktif="cuti_saya")
   ```

3. Daftarkan modulnya di `pasang_web()` (`hrm_api/web/__init__.py`).
4. Buat template di `hrm_api/templates/<modul>/` yang diawali `{% extends "dasar.html" %}` dan memakai
   makro dari `_komponen.html` (`k.pil`, `k.av`, `k.strip`, `k.kosong`, `k.kartu_h`).
5. Form POST wajib membawa `<input type="hidden" name="csrf" value="{{ csrf }}">` dan route-nya
   memanggil `cek_csrf(request, csrf)`. Setelah berhasil, kembalikan `alihkan(url, "pesan toast")`.

### Tes

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python scripts\uji_lokal.py
```

Tes memakai PostgreSQL sementara yang diisi `supabase/01-06`, jadi Supabase asli tidak tersentuh.
````

Di `README.md` root, ganti baris `| \`api/\` | ...` menjadi:

```
| `api/` | API HRM dan dashboard web (FastAPI + Jinja2 + psycopg). Dijalankan di laptop dan dibuka ke internet lewat ngrok. Lihat `api/README.md` |
```

- [ ] **Step 5: Commit dan push**

```powershell
git add README.md api/README.md
git commit -m "Dokumentasikan dashboard web dan cara menambah halaman modul"
git push
```
