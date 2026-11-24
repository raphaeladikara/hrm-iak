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
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/masuk?lanjut=/"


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
    masuk(client, "rina")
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
