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
