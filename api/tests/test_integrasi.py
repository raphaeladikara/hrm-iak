"""Tes integrasi yang tersisa: halaman Koneksi, payroll ke Finance, KPI dari CRM. Jalankan lewat scripts/uji_lokal.py.

Server Finance dan CRM dipalsukan dengan mengganti requests.request di modules.integrasi.klien.
"""
import os
import re
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
import requests
from fastapi.testclient import TestClient

from core import db, mitra
from main import create_app
from modules.akun import services as akun

PW = "demo-rahasia-123"


@pytest.fixture(scope="module")
def client():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL belum diisi")
    cfg = {"DATABASE_URL": dsn, "DB_POOL_MAX": 2, "JWT_SECRET": "w" * 40, "JWT_MENIT": 60,
           "HARI_DEMO": "2026-11-24", "DEMO": True}
    with TestClient(create_app(cfg)) as c:
        akun.buat_akun_demo(PW)
        yield c


def masuk(c, username):
    c.cookies.clear()
    token = re.search(r'name="csrf" value="([^"]+)"', c.get("/masuk").text).group(1)
    assert c.post("/masuk", data={"username": username, "password": PW, "csrf": token, "lanjut": "/"},
                  follow_redirects=False).status_code == 303


def kirim(c, alamat, **data):
    data["csrf"] = re.search(r'name="csrf" value="([^"]+)"', c.get("/").text).group(1)
    r = c.post(alamat, data=data, follow_redirects=False)
    assert r.status_code == 303, (alamat, r.status_code, r.text[:300])
    return unquote(r.cookies.get("hrm_flash") or "")


class Palsu:
    """Pengganti requests.request: mencatat panggilan dan menjawab sesuai jalur."""

    def __init__(self, jawaban):
        self.jawaban, self.panggilan = jawaban, []

    def __call__(self, metode, url, headers=None, timeout=None, **kw):
        self.panggilan.append(SimpleNamespace(metode=metode, url=url, headers=headers, **kw))
        for awal, (kode, isi) in self.jawaban.items():
            if f"{metode} {url}".startswith(awal):
                return SimpleNamespace(status_code=kode, content=b"x", json=lambda isi=isi: isi)
        raise requests.ConnectionError("tidak ada")


@pytest.fixture
def finance(monkeypatch):
    mitra.simpan("FINANCE", "https://finance.contoh/", "kunci-finance", "EMP-0002")
    palsu = Palsu({})
    monkeypatch.setattr("modules.integrasi.klien.requests.request", palsu)
    return palsu


def periode_hr_approved(kode, mulai, akhir):
    with db.transaksi() as conn:
        pid = conn.execute("""insert into hrm.periode_payroll (kode_periode, periode_mulai, periode_akhir, tgl_bayar_rencana, dibuat_oleh_id)
                              values (%s, %s, %s, %s, 'EMP-0003') returning periode_payroll_id""",
                           (kode, mulai, akhir, akhir)).fetchone()["periode_payroll_id"]
        conn.execute("""insert into hrm.payroll_karyawan (periode_payroll_id, karyawan_id, departemen_id, gaji_pokok_snapshot,
                                                          total_pendapatan, total_potongan, total_beban_perusahaan, gaji_bersih,
                                                          status_perhitungan)
                        select %s, k.karyawan_id, j.departemen_id, k.gaji_pokok, 6000000, 300000, 600000, 5700000, 'CALCULATED'
                          from hrm.karyawan k join hrm.jabatan j using (jabatan_id)
                         where k.karyawan_id in ('EMP-0043', 'EMP-0044')""", (pid,))
        conn.execute("update hrm.periode_payroll set status_periode = 'CALCULATED', dihitung_oleh_id = 'EMP-0003' "
                     "where periode_payroll_id = %s", (pid,))
        conn.execute("""insert into hrm.persetujuan_payroll (periode_payroll_id, tahap, penyetuju_id, keputusan)
                        values (%s, 'HR', 'EMP-0002', 'DISETUJUI')""", (pid,))
    return pid


def status(pid):
    return db.satu("select status_periode from hrm.periode_payroll where periode_payroll_id = %s", (pid,))["status_periode"]


# ---------- Data contoh yang dipakai tes lain ----------

def test_pay_2026_11_dibayar_lewat_finance(client, finance):
    """PAY-2026-11 (Rina, angka blueprint) dibawa sampai PAID. test_modul memakai slip-nya."""
    pid = db.satu("select periode_payroll_id from hrm.periode_payroll where kode_periode = 'PAY-2026-11'")["periode_payroll_id"]
    db.satu("""insert into hrm.persetujuan_payroll (periode_payroll_id, tahap, penyetuju_id, keputusan)
               values (%s, 'HR', 'EMP-0002', 'DISETUJUI') returning 1""", (pid,))
    finance.jawaban = {"POST https://finance.contoh/api/v1/payroll-requests":
                           (201, {"invoice_no": "INV-2026-11", "amount": 6_432_209, "status": "ISSUED"})}
    masuk(client, "dimas")
    pesan = kirim(client, f"/payroll/{pid}/kirim-finance")
    assert "terkirim" in pesan and "berbeda" not in pesan
    assert status(pid) == "FINANCE_APPROVED"
    kirim(client, f"/payroll/{pid}/lunas")
    assert status(pid) == "PAID"


def test_siapkan_pay_2026_12_dengan_komisi_dan_pinjaman():
    """PAY-2026-12 Draf berisi komisi dan cicilan pinjaman (data contoh), dihitung di test_modul."""
    with db.transaksi() as conn:
        conn.execute("insert into hrm.periode_payroll (kode_periode, periode_mulai, periode_akhir, "
                     "tgl_bayar_rencana, dibuat_oleh_id) values ('PAY-2026-12','2026-11-21','2026-12-20',"
                     "'2026-12-28','EMP-0003')")
        conn.execute("insert into hrm.payroll_karyawan (periode_payroll_id, karyawan_id, departemen_id, "
                     "gaji_pokok_snapshot) select p.periode_payroll_id, 'EMP-0042', j.departemen_id, 5000000 "
                     "from hrm.periode_payroll p, hrm.karyawan k join hrm.jabatan j using (jabatan_id) "
                     "where p.kode_periode = 'PAY-2026-12' and k.karyawan_id = 'EMP-0042'")
        for kode, nominal, ref in (("KOMISI", 40000, "COM-000077"), ("POT_PINJAMAN", 250000, "LOAN-0012")):
            conn.execute("""insert into hrm.detail_payroll (payroll_karyawan_id, komponen_id, nominal, ref_sumber_external)
                            select pk.payroll_karyawan_id, kg.komponen_id, %s, %s
                              from hrm.payroll_karyawan pk join hrm.periode_payroll p using (periode_payroll_id),
                                   hrm.komponen_gaji kg
                             where p.kode_periode = 'PAY-2026-12' and pk.karyawan_id = 'EMP-0042'
                               and kg.kode_komponen = %s""", (nominal, ref, kode))


# ---------- Halaman Koneksi ----------

def test_koneksi_simpan_tes_dan_buat_api_key(client, monkeypatch):
    monkeypatch.setattr("modules.integrasi.klien.requests.request", Palsu({"GET https://crm.contoh/api/v1/health": (200, {})}))
    masuk(client, "sari")
    assert "Alamat harus diawali https://" in kirim(client, "/koneksi/CRM", url="crm.contoh")
    assert "disimpan dan tersambung" in kirim(client, "/koneksi/CRM", url="https://crm.contoh/", api_key="rahasia-crm-123")
    assert mitra.ambil("CRM")["url"] == "https://crm.contoh"
    # Simpan lagi tanpa mengetik API key: key lama tetap.
    kirim(client, "/koneksi/CRM", url="https://crm.contoh")
    assert mitra.ambil("CRM")["api_key_mereka"] == "rahasia-crm-123"
    assert "belum tersambung" in kirim(client, "/koneksi/SCM", url="https://scm-mati.contoh")
    html = client.get("/koneksi").text
    assert "Tersambung" in html and "rahasia-crm-123" not in html

    kirim(client, "/koneksi/SCM/api-key")
    key = mitra.ambil("SCM")["api_key_hrm"]
    assert key.startswith("hrm_scm_") and f"HRM_API_KEY={key}" in client.get("/koneksi").text
    assert client.post("/koneksi/HR/api-key", data={"csrf": "x"}).status_code in (400, 404)


def test_koneksi_role_hr_hanya_melihat(client):
    masuk(client, "dimas")
    html = client.get("/koneksi").text
    assert "Finance" in html and "HRM_API_KEY=" not in html and "Simpan dan tes" not in html
    token = re.search(r'name="csrf" value="([^"]+)"', client.get("/").text).group(1)
    assert client.post("/koneksi/FINANCE/api-key", data={"csrf": token}, follow_redirects=False).status_code == 403
    assert client.post("/koneksi/FINANCE", data={"csrf": token, "url": "https://x.contoh"},
                       follow_redirects=False).status_code == 403
    masuk(client, "rina")
    assert client.get("/koneksi", follow_redirects=False).status_code in (303, 403)


# ---------- API HRM untuk Finance, CRM, SCM ----------

def kunci(modul):
    return {"Authorization": "Bearer " + mitra.buat_api_key_hrm(modul, "EMP-0002")}


def test_api_butuh_key_dan_mencatat_pemanggil(client):
    assert client.get("/api/v1/employees").status_code == 401
    assert client.get("/api/v1/employees", headers={"Authorization": "Bearer salah"}).status_code == 401
    h = kunci("SCM")
    assert client.get("/api/v1/health", headers=h).json()["caller"] == "SCM"
    assert client.get("/api/v1/health").json()["caller"] is None
    r = client.get("/api/v1/employees", headers=h)
    assert r.status_code == 200
    m = mitra.ambil("SCM")
    assert m["terakhir_dipanggil"] and m["endpoint_terakhir"] == "GET /api/v1/employees"
    # Key lama tidak berlaku setelah diganti.
    kunci("SCM")
    assert client.get("/api/v1/employees", headers=h).status_code == 401


def test_api_karyawan_tanpa_gaji_dan_bisa_disaring(client):
    h = kunci("CRM")
    semua = client.get("/api/v1/employees", headers=h).json()
    assert semua["total"] == len(semua["data"]) > 10
    rina = client.get("/api/v1/employees/EMP-0042", headers=h).json()
    assert rina["name"] == "Rina Marlina" and rina["work_group"] == "TEKNISI" and rina["cost_center"]
    assert not {"gaji_pokok", "nomor_rekening", "account_number", "net_pay"} & set(rina)
    teknisi = client.get("/api/v1/employees", headers=h, params={"work_group": "teknisi"}).json()["data"]
    assert teknisi and all(t["work_group"] == "TEKNISI" for t in teknisi)
    dep = client.get("/api/v1/employees", headers=h, params={"department": rina["cost_center"]}).json()["data"]
    assert "EMP-0042" in [d["employee_id"] for d in dep]
    assert client.get("/api/v1/employees", headers=h, params={"q": "rina"}).json()["total"] >= 1
    assert client.get("/api/v1/employees/EMP-9999", headers=h).status_code == 404
    d = client.get("/api/v1/departments", headers=h).json()
    assert d["total"] >= 5 and {"department_code", "cost_center", "active_employees"} <= set(d["data"][0])


def test_api_tersedia_membuang_yang_cuti(client):
    h = kunci("CRM")
    with db.transaksi() as conn:
        conn.execute("""insert into hrm.cuti (karyawan_id, jenis_cuti_id, tgl_mulai, tgl_akhir, durasi_hari, status_pengajuan)
                        select 'EMP-0043', jenis_cuti_id, '2027-03-01', '2027-03-03', 3, 'DISETUJUI'
                          from hrm.jenis_cuti where kode = 'TAHUNAN'""")
    ids = lambda tgl: [x["employee_id"] for x in client.get(  # noqa: E731
        "/api/v1/employees", headers=h, params={"available_on": tgl}).json()["data"]]
    assert "EMP-0043" not in ids("2027-03-02") and "EMP-0043" in ids("2027-03-04")


def test_api_payroll_hanya_untuk_finance(client):
    assert client.get("/api/v1/payroll/PAY-2026-11", headers=kunci("CRM")).status_code == 403
    h = kunci("FINANCE")
    r = client.get("/api/v1/payroll/PAY-2026-11", headers=h)
    assert r.status_code == 200
    rina = next(k for k in r.json()["employees"] if k["employee_id"] == "EMP-0042")
    assert rina["net_pay"] > 0 and rina["account_number"] and rina["bank_name"]
    assert client.get("/api/v1/payroll/PAY-2026-12", headers=h).status_code == 409


# ---------- Payroll ke Finance ----------

def test_kirim_rincian_ambil_invoice_lalu_lunas(client, finance):
    pid = periode_hr_approved("PAY-2028-01", "2027-12-21", "2028-01-20")
    finance.jawaban = {
        "POST https://finance.contoh/api/v1/payroll-requests": (201, {"status": "RECEIVED"}),
        "GET https://finance.contoh/api/v1/payroll-requests/PAY-2028-01":
            (200, {"invoice_no": "INV-PAY-0001", "invoice_date": "2028-01-22", "amount": 11_400_000, "status": "ISSUED"}),
    }
    masuk(client, "dimas")
    assert "terkirim ke Finance" in kirim(client, f"/payroll/{pid}/kirim-finance")
    kirim_ = finance.panggilan[-1]
    assert kirim_.headers["Authorization"] == "Bearer kunci-finance"
    assert kirim_.json["payroll_id"] == "PAY-2028-01" and kirim_.json["employee_count"] == 2
    assert kirim_.json["total_net_pay"] == 11_400_000 and kirim_.json["employees"][0]["account_number"]
    assert status(pid) == "HR_APPROVED"

    assert "Ambil invoice dari Finance dulu" in kirim(client, f"/payroll/{pid}/lunas")
    assert status(pid) == "HR_APPROVED"
    assert "Invoice dari Finance tersimpan" in kirim(client, f"/payroll/{pid}/ambil-invoice")
    assert status(pid) == "FINANCE_APPROVED"
    assert "INV-PAY-0001" in client.get("/payroll?p=PAY-2028-01").text

    assert "ditandai lunas" in kirim(client, f"/payroll/{pid}/lunas")
    assert status(pid) == "PAID"
    hasil = db.semua("""select t.status_transfer, t.ref_pembayaran_finance, s.status_terbit
                          from hrm.payroll_karyawan pk join hrm.hasil_transfer_gaji t using (payroll_karyawan_id)
                          join hrm.slip_gaji s using (payroll_karyawan_id) where pk.periode_payroll_id = %s""", (pid,))
    assert len(hasil) == 2 and all(h["status_transfer"] == "BERHASIL" and h["ref_pembayaran_finance"] == "INV-PAY-0001"
                                   and h["status_terbit"] == "TERBIT" for h in hasil)


def test_invoice_belum_terbit_dan_nominal_beda(client, finance):
    pid = periode_hr_approved("PAY-2028-02", "2028-01-21", "2028-02-20")
    finance.jawaban = {"POST https://finance.contoh/api/v1/payroll-requests": (201, {}),
                       "GET https://finance.contoh/api/v1/payroll-requests/PAY-2028-02": (200, {"status": "PENDING"})}
    masuk(client, "dimas")
    kirim(client, f"/payroll/{pid}/kirim-finance")
    assert "belum menerbitkan invoice" in kirim(client, f"/payroll/{pid}/ambil-invoice")
    finance.jawaban["GET https://finance.contoh/api/v1/payroll-requests/PAY-2028-02"] = (200, {"invoice_no": "INV-2", "amount": 1})
    assert "berbeda dengan total gaji bersih" in kirim(client, f"/payroll/{pid}/ambil-invoice")


def test_finance_mati_pakai_file_dan_invoice_manual(client, finance):
    pid = periode_hr_approved("PAY-2028-03", "2028-02-21", "2028-03-20")
    masuk(client, "dimas")
    assert "tidak bisa dihubungi" in kirim(client, f"/payroll/{pid}/kirim-finance")
    r = client.get(f"/payroll/{pid}/rincian.json")
    assert r.status_code == 200 and r.json()["employee_count"] == 2
    assert "Invoice dicatat" in kirim(client, f"/payroll/{pid}/catat-invoice", no_invoice="INV-MANUAL-7",
                                      tgl_invoice="2028-03-22", nominal="11.400.000")
    assert status(pid) == "FINANCE_APPROVED"
    kirim(client, f"/payroll/{pid}/lunas")
    assert status(pid) == "PAID"


def test_finance_tanpa_alamat_dan_peran_lain(client):
    pid = periode_hr_approved("PAY-2028-04", "2028-03-21", "2028-04-20")
    mitra.simpan("FINANCE", "", None, "EMP-0002")
    masuk(client, "dimas")
    assert "belum diisi di halaman Koneksi" in kirim(client, f"/payroll/{pid}/kirim-finance")
    masuk(client, "sari")
    data = {"csrf": re.search(r'name="csrf" value="([^"]+)"', client.get("/").text).group(1)}
    assert client.post(f"/payroll/{pid}/lunas", data=data, follow_redirects=False).status_code == 403


# ---------- KPI dari CRM ----------

def test_kpi_diambil_dari_crm(client, monkeypatch):
    mitra.simpan("CRM", "https://crm.contoh", "kunci-crm", "EMP-0002")
    palsu = Palsu({"GET https://crm.contoh/api/v1/kpi": (200, {"score": 87.5, "kpi_id": "KPI-77"})})
    monkeypatch.setattr("modules.integrasi.klien.requests.request", palsu)
    masuk(client, "lina")
    kirim(client, "/kinerja/penilaian", karyawan_id="EMP-0042", tahun="2026", kuartal="2", perilaku="80",
          kehadiran="90", sumber="CRM")
    assert palsu.panggilan[-1].params == {"employee_id": "EMP-0042", "period": "2026-Q2"}
    n = db.satu("""select nilai_kpi, sumber_kpi, referensi_kpi_external from hrm.penilaian_kinerja
                    where karyawan_id = 'EMP-0042' and tahun = 2026 and kuartal = 2""")
    assert float(n["nilai_kpi"]) == 87.5 and n["sumber_kpi"] == "CRM" and n["referensi_kpi_external"] == "KPI-77"


# ---------- Log koneksi ----------

def test_log_mencatat_dua_arah(client, monkeypatch):
    h = kunci("SCM")
    client.get("/api/v1/employees", headers=h)
    client.get("/api/v1/payroll/PAY-2026-11", headers=h)
    client.get("/api/v1/employees", headers={"Authorization": "Bearer palsu"})
    client.get("/api/v1/health")  # tanpa key: tidak dicatat
    masuk_scm = mitra.log_terbaru("SCM", "MASUK", 2)
    assert [(x["endpoint"], x["status_http"]) for x in masuk_scm] == [
        ("/api/v1/payroll/PAY-2026-11", 403), ("/api/v1/employees", 200)]
    asing = mitra.log_terbaru(arah="MASUK", batas=1)[0]
    assert asing["modul"] is None and asing["status_http"] == 401 and "tidak dikenal" in asing["keterangan"]

    mitra.simpan("CRM", "https://crm.contoh", "kunci-crm", "EMP-0002")
    monkeypatch.setattr("modules.integrasi.klien.requests.request",
                        Palsu({"GET https://crm.contoh/api/v1/kpi": (404, {})}))
    from modules.integrasi import klien
    with pytest.raises(Exception):
        klien.ambil_kpi("EMP-0042", "2026-Q1")
    keluar = mitra.log_terbaru("CRM", "KELUAR", 1)[0]
    assert keluar["endpoint"] == "/api/v1/kpi" and keluar["status_http"] == 404 and keluar["durasi_ms"] is not None

    masuk(client, "sari")
    html = client.get("/koneksi?log=SCM&arah=MASUK").text
    assert "Log koneksi" in html and "/api/v1/payroll/PAY-2026-11" in html and 'data-muat-ulang="/koneksi/log?log=SCM&amp;arah=MASUK"' in html
    potongan = client.get("/koneksi/log?log=CRM&arah=KELUAR").text
    assert "<html" not in potongan and "/api/v1/kpi" in potongan and "/api/v1/employees" not in potongan
    masuk(client, "lina")
    assert client.get("/koneksi/log").status_code == 200
    masuk(client, "rina")
    assert client.get("/koneksi/log", follow_redirects=False).status_code in (303, 403)
