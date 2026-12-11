"""Payroll dengan Finance: HRM mengirim rincian pembayaran, Finance membalas dengan invoice, HRM menandai lunas.

  HR_APPROVED       -> Staf Payroll mengirim rincian per karyawan ke Finance
  FINANCE_APPROVED  -> invoice dari Finance sudah diambil (atau dicatat manual)
  PAID              -> Staf Payroll menandai lunas; hasil transfer dicatat dan slip terbit
"""
from datetime import date

from core import db
from core.errors import GagalPutus
from modules.integrasi import klien


def _periode(conn, kode):
    p = conn.execute("select * from hrm.periode_payroll where kode_periode = %s for update", (kode,)).fetchone()
    if not p:
        raise GagalPutus(f"Periode {kode} tidak ditemukan.")
    return p


def rincian_pembayaran(kode):
    """Isi yang dikirim ke Finance, juga dijawab GET /api/v1/payroll/{kode}."""
    p = db.satu("select * from hrm.periode_payroll where kode_periode = %s", (kode,))
    if not p:
        raise GagalPutus(f"Periode {kode} tidak ditemukan.")
    if p["status_periode"] in ("DRAFT", "CALCULATED"):
        raise GagalPutus(f"Payroll {kode} belum disetujui Manajer HR.")
    baris = db.semua("""
        select pk.karyawan_id, k.nama_lengkap, j.nama_jabatan, d.nama_departemen, d.kode_pusat_biaya,
               k.nama_bank, k.nomor_rekening, pk.total_pendapatan, pk.total_potongan, pk.gaji_bersih,
               pk.total_beban_perusahaan
          from hrm.payroll_karyawan pk
          join hrm.karyawan k using (karyawan_id)
          join hrm.jabatan j on j.jabatan_id = k.jabatan_id
          join hrm.departemen d on d.departemen_id = pk.departemen_id
         where pk.periode_payroll_id = %s
         order by d.kode_pusat_biaya, k.nama_lengkap""", (p["periode_payroll_id"],))
    karyawan = [{
        "employee_id": b["karyawan_id"], "name": b["nama_lengkap"], "position": b["nama_jabatan"],
        "department": b["nama_departemen"], "cost_center": b["kode_pusat_biaya"],
        "bank_name": b["nama_bank"], "account_number": b["nomor_rekening"], "account_name": b["nama_lengkap"],
        "gross_pay": b["total_pendapatan"], "deductions": b["total_potongan"], "net_pay": b["gaji_bersih"],
        "employer_cost": b["total_beban_perusahaan"],
    } for b in baris]
    return {
        "payroll_id": kode, "period_start": p["periode_mulai"].isoformat(), "period_end": p["periode_akhir"].isoformat(),
        "pay_date": p["tgl_bayar_rencana"].isoformat(), "status": p["status_periode"],
        "employee_count": len(karyawan),
        "total_net_pay": sum(x["net_pay"] for x in karyawan),
        "total_employer_cost": sum(x["employer_cost"] for x in karyawan),
        "employees": karyawan,
    }


def kirim_ke_finance(kode, oleh):
    """Kirim (atau kirim ulang) rincian pembayaran. Kalau Finance langsung membalas invoice, ikut dicatat."""
    rincian = rincian_pembayaran(kode)
    if rincian["status"] not in ("HR_APPROVED", "FINANCE_APPROVED"):
        raise GagalPutus(f"Payroll {kode} sudah {rincian['status']}, tidak perlu dikirim lagi.")
    if not rincian["employees"]:
        raise GagalPutus(f"Payroll {kode} belum berisi karyawan.")
    balasan = klien.kirim_rincian_payroll(rincian)
    with db.transaksi() as conn:
        p = _periode(conn, kode)
        conn.execute("""
            insert into hrm.tagihan_payroll (periode_payroll_id, dikirim_oleh_id, total_dibayar, jumlah_karyawan)
            values (%s, %s, %s, %s)
            on conflict (periode_payroll_id) do update set dikirim_oleh_id = excluded.dikirim_oleh_id,
                   dikirim_pada = now(), total_dibayar = excluded.total_dibayar,
                   jumlah_karyawan = excluded.jumlah_karyawan""",
                     (p["periode_payroll_id"], oleh, rincian["total_net_pay"], rincian["employee_count"]))
    if isinstance(balasan, dict) and balasan.get("invoice_no"):
        return catat_invoice(kode, balasan)
    return None


def ambil_invoice(kode):
    return catat_invoice(kode, klien.ambil_invoice_payroll(kode))


def catat_invoice(kode, inv, oleh=None):
    """Simpan invoice Finance. Periode pindah ke FINANCE_APPROVED. Mengembalikan peringatan kalau nominal beda.
    Dengan oleh (catat manual), rincian dianggap sudah dikirim lewat file kalau belum pernah dikirim lewat API."""
    rincian = rincian_pembayaran(kode) if oleh else None
    no = (inv.get("invoice_no") or "").strip() if isinstance(inv, dict) else ""
    if not no:
        raise GagalPutus("Finance belum menerbitkan invoice untuk payroll ini. Coba ambil lagi nanti.")
    status = (inv.get("status") or "ISSUED").upper()
    if status not in ("ISSUED", "PAID"):
        status = "ISSUED"
    tgl = inv.get("invoice_date")
    nominal = inv.get("amount")
    with db.transaksi() as conn:
        p = _periode(conn, kode)
        t = conn.execute("select * from hrm.tagihan_payroll where periode_payroll_id = %s",
                         (p["periode_payroll_id"],)).fetchone()
        if not t and rincian:
            t = conn.execute("""insert into hrm.tagihan_payroll (periode_payroll_id, dikirim_oleh_id, total_dibayar, jumlah_karyawan)
                                values (%s, %s, %s, %s) returning *""",
                             (p["periode_payroll_id"], oleh, rincian["total_net_pay"], rincian["employee_count"])).fetchone()
        if not t:
            raise GagalPutus("Kirim rincian pembayaran ke Finance dulu.")
        if p["status_periode"] not in ("HR_APPROVED", "FINANCE_APPROVED"):
            raise GagalPutus(f"Payroll {kode} sudah {p['status_periode']}.")
        conn.execute("""update hrm.tagihan_payroll set no_invoice = %s, tgl_invoice = %s, nominal_invoice = %s,
                               status_invoice = %s, invoice_diambil_pada = now()
                         where periode_payroll_id = %s""",
                     (no, date.fromisoformat(tgl[:10]) if tgl else None, int(nominal) if nominal is not None else None,
                      status, p["periode_payroll_id"]))
        if p["status_periode"] == "HR_APPROVED":
            conn.execute("""update hrm.periode_payroll set status_periode = 'FINANCE_APPROVED', ref_jurnal_finance = %s
                             where periode_payroll_id = %s""", (no, p["periode_payroll_id"]))
    if nominal is not None and int(nominal) != t["total_dibayar"]:
        return f"Nominal invoice {int(nominal):,} berbeda dengan total gaji bersih {t['total_dibayar']:,}. Cek dengan Finance.".replace(",", ".")
    return None


def tandai_lunas(kode, oleh):
    """Semua karyawan di periode dicatat sudah ditransfer, slip terbit, periode PAID."""
    with db.transaksi() as conn:
        p = _periode(conn, kode)
        t = conn.execute("select * from hrm.tagihan_payroll where periode_payroll_id = %s",
                         (p["periode_payroll_id"],)).fetchone()
        if p["status_periode"] != "FINANCE_APPROVED" or not t or not t["no_invoice"]:
            raise GagalPutus("Ambil invoice dari Finance dulu sebelum menandai lunas.")
        conn.execute("""
            insert into hrm.hasil_transfer_gaji (payroll_karyawan_id, status_transfer, ref_pembayaran_finance, tgl_transfer)
            select payroll_karyawan_id, 'BERHASIL', %(inv)s, now() from hrm.payroll_karyawan where periode_payroll_id = %(pid)s
            on conflict (payroll_karyawan_id) do update set status_transfer = 'BERHASIL',
                   ref_pembayaran_finance = excluded.ref_pembayaran_finance, tgl_transfer = excluded.tgl_transfer,
                   alasan_gagal = null""", {"inv": t["no_invoice"], "pid": p["periode_payroll_id"]})
        conn.execute("""
            insert into hrm.slip_gaji (payroll_karyawan_id, nomor_slip, tgl_terbit, status_terbit)
            select payroll_karyawan_id, 'SLIP-' || substr(%(kode)s, 5) || '-' || substr(karyawan_id, 5), now(), 'TERBIT'
              from hrm.payroll_karyawan where periode_payroll_id = %(pid)s
            on conflict (payroll_karyawan_id) do update set status_terbit = 'TERBIT',
                   tgl_terbit = coalesce(hrm.slip_gaji.tgl_terbit, excluded.tgl_terbit)""",
                     {"kode": kode, "pid": p["periode_payroll_id"]})
        conn.execute("update hrm.periode_payroll set status_periode = 'PAID' where periode_payroll_id = %s",
                     (p["periode_payroll_id"],))
        conn.execute("""update hrm.tagihan_payroll set status_invoice = 'PAID', dilunasi_oleh_id = %s, dilunasi_pada = now()
                         where periode_payroll_id = %s""", (oleh, p["periode_payroll_id"]))


def tagihan(periode_payroll_id):
    return db.satu("""select t.*, k.nama_lengkap as pengirim, l.nama_lengkap as pelunas
                        from hrm.tagihan_payroll t
                        join hrm.karyawan k on k.karyawan_id = t.dikirim_oleh_id
                        left join hrm.karyawan l on l.karyawan_id = t.dilunasi_oleh_id
                       where t.periode_payroll_id = %s""", (periode_payroll_id,))
