"""Semua query database untuk dashboard web. Beranda hanya membaca."""
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg
from zoneinfo import ZoneInfo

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


# ---------- Penghitung angka di menu ----------

def antrean_atasan(p):
    """Antrean tahap 1 milik pengguna ini (lihat bagian Persetujuan di bawah)."""
    return antrean_persetujuan(p.karyawan_id)


def _n(sql, params=()):
    return db.satu(sql, params)["n"]


HITUNG = {
    "antrean_atasan": lambda p: len(antrean_atasan(p)),
    "keputusan_manajer": lambda p: _n("""select (select count(*) from hrm.persetujuan_cuti pc join hrm.cuti c using (cuti_id)
                                                where pc.urutan_tahap = 2 and pc.keputusan = 'MENUNGGU' and pc.penyetuju_id = %s
                                                  and c.status_pengajuan = 'DISETUJUI_TAHAP_1')
                                              + (select count(*) from hrm.periode_payroll where status_periode = 'CALCULATED') as n""",
                                         (p.karyawan_id,)),
    "cuti_menunggu": lambda p: _n("""select count(*) as n from hrm.cuti
                                      where status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')"""),
    "event_gagal": lambda p: _n("""select count(*) as n from hrm.catatan_event
                                    where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')"""),
}


def angka_menu(p):
    from .menu import menu_untuk
    return {m.kunci: HITUNG[m.hitung](p) for m in menu_untuk(p.peran) if m.hitung}


# ---------- Beranda ----------

WIB = ZoneInfo("Asia/Jakarta")
HARI3 = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
BULAN3 = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def _menit(a, b):
    return int((b - a).total_seconds() // 60)


def _sekarang():
    return datetime.now(WIB)


def kehadiran(hari):
    """Ringkasan kehadiran karyawan aktif dan probation pada satu hari."""
    d = db.satu("""
        select count(*) as total,
               count(*) filter (where a.status_absensi = 'HADIR') as hadir,
               count(*) filter (where a.status_absensi in ('TERLAMBAT', 'SETENGAH_HARI')) as terlambat,
               count(*) filter (where a.status_absensi in ('CUTI', 'SAKIT', 'IZIN')
                                   or (a.absensi_id is null and exists (
                                        select 1 from hrm.cuti c where c.karyawan_id = k.karyawan_id
                                           and c.status_pengajuan = 'DISETUJUI'
                                           and %(h)s between c.tgl_mulai and c.tgl_akhir))) as cuti
          from hrm.karyawan k
          left join hrm.absensi a on a.karyawan_id = k.karyawan_id and a.tgl_absensi = %(h)s
         where k.status_kerja in ('AKTIF', 'PROBATION')""", {"h": hari})
    d = dict(d)
    d["masuk"] = d["hadir"] + d["terlambat"]
    d["belum"] = d["total"] - d["masuk"] - d["cuti"]
    d["persen"] = round(d["masuk"] / d["total"] * 100) if d["total"] else 0
    return d


def event_gagal():
    return db.satu("""select count(*) filter (where status_proses = 'GAGAL') as dicoba,
                             count(*) filter (where status_proses = 'DEAD_LETTER') as berhenti,
                             count(*) as total,
                             (array_agg(pesan_galat order by dibuat_pada desc))[1] as galat
                        from hrm.catatan_event
                       where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')""")


def kode_galat(teks):
    """'CRM: HTTP 404; SCM: HTTP 404' -> 'HTTP 404' untuk chip ringkas."""
    if not teks:
        return ""
    bagian = teks.split(";")[0].split(":", 1)
    return bagian[-1].strip()


def jam_kerja(k, hari):
    """Tujuh hari kerja terakhir yang ada absen masuknya, untuk grafik jam kerja karyawan."""
    rows = db.semua("""
        select a.tgl_absensi, a.jam_masuk, a.jam_pulang, a.status_absensi, a.menit_terlambat,
               ka.jam_pulang_usulan
          from hrm.absensi a
          left join hrm.koreksi_absensi ka on ka.absensi_id = a.absensi_id and ka.status_koreksi = 'DIAJUKAN'
         where a.karyawan_id = %s and a.tgl_absensi <= %s and a.jam_masuk is not null
         order by a.tgl_absensi desc limit 7""", (k, hari))
    sekarang = _sekarang()
    hasil = []
    for r in reversed(rows):
        t = r["tgl_absensi"]
        d = {"tanggal": t, "status": r["status_absensi"], "telat": r["menit_terlambat"], "masuk": r["jam_masuk"],
             "pulang": r["jam_pulang"], "l": f"{HARI3[t.weekday()]} {t.day}"}
        if r["jam_pulang"]:
            d["menit"] = _menit(r["jam_masuk"], r["jam_pulang"])
        elif t == hari:
            d["menit"] = max(0, min(_menit(r["jam_masuk"], sekarang), 9 * 60))
            d["berjalan"] = True
        elif r["jam_pulang_usulan"]:
            d["menit"] = _menit(r["jam_masuk"], r["jam_pulang_usulan"])
            d["koreksi"] = True
        else:
            d["menit"] = None
        hasil.append(d)
    return hasil


def _grafik_jam(rows):
    data, sorot, tip = [], -1, ""
    for i, r in enumerate(rows):
        warna = ("var(--primary)" if r.get("berjalan") else
                 "var(--warn)" if r["status"] == "TERLAMBAT" or r.get("koreksi") else None)
        data.append({"l": r["l"], "v": None if r["menit"] is None else r["menit"] / 60, "warna": warna,
                     "putus": r.get("koreksi"), "judul": f'{r["l"]}: {(r["menit"] or 0) // 60} jam'})
        if r["status"] == "TERLAMBAT" and sorot < 0:
            t = r["tanggal"]
            sorot = i
            tip = (f'<b>{HARI3[t.weekday()]}, {t.day} {BULAN3[t.month - 1]}</b>'
                   f'<span>Terlambat {r["telat"]} menit</span>')
    return {"data": data, "sorot": sorot, "tip": tip}


def beranda_karyawan(p, hari):
    k = p.karyawan_id
    jk = jam_kerja(k, hari)
    senin = hari - timedelta(days=hari.weekday())
    minggu = [r for r in jk if r["tanggal"] >= senin and r["menit"] is not None]
    jadwal = db.semua("""select js.tanggal, s.nama_shift, s.jam_mulai, s.jam_selesai, js.lokasi_tugas, js.status_jadwal
                           from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                          where js.karyawan_id = %s and js.tanggal between %s and %s
                          order by js.tanggal""", (k, hari, hari + timedelta(days=3)))
    return {
        "kini": next((j for j in jadwal if j["tanggal"] == hari and j["status_jadwal"] != "LIBUR"), None),
        "absen": db.satu("""select jam_masuk, jam_pulang, status_absensi, menit_terlambat from hrm.absensi
                             where karyawan_id = %s and tgl_absensi = %s""", (k, hari)),
        "jadwal": jadwal,
        "saldo": db.satu("""select sc.hak_hari, sc.terpakai_hari
                              from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                             where sc.karyawan_id = %s and jc.kode = 'TAHUNAN' and sc.tahun = %s""", (k, hari.year)),
        "pengajuan": db.semua("""
            select * from (
              select 'leave' as ikon, jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                     c.tgl_mulai as tanggal, c.tgl_akhir as sampai, null as ket, c.status_pengajuan as status, c.tgl_pengajuan as waktu
                from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id) where c.karyawan_id = %(k)s
              union all
              select 'clock', case when l.darurat then 'Lembur darurat ' else 'Lembur ' end
                              || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
                     l.tanggal, l.tanggal, l.tiket_id, l.status_pengajuan, l.jam_mulai
                from hrm.lembur l where l.karyawan_id = %(k)s
              union all
              select 'doc', 'Koreksi absen', ka.tanggal, ka.tanggal,
                     case ka.jenis_koreksi when 'LUPA_PULANG' then 'lupa absen pulang' when 'LUPA_MASUK' then 'lupa absen masuk'
                          else 'ubah status' end,
                     ka.status_koreksi, ka.tgl_pengajuan
                from hrm.koreksi_absensi ka where ka.karyawan_id = %(k)s
            ) x order by waktu desc limit 4""", {"k": k}),
        "slip": db.satu("""
            select pp.kode_periode, pp.periode_mulai, pp.periode_akhir, pp.tgl_bayar_rencana,
                   pk.total_pendapatan, pk.total_potongan, pk.gaji_bersih,
                   coalesce(sum(dp.nominal) filter (where kg.kode_komponen = 'PPH21'), 0) as pph21,
                   coalesce(sum(dp.nominal) filter (where kg.jenis_komponen = 'POTONGAN' and kg.kode_komponen <> 'PPH21'), 0) as potongan_lain,
                   t.tgl_transfer, t.ref_pembayaran_finance
              from hrm.slip_gaji sg
              join hrm.payroll_karyawan pk using (payroll_karyawan_id)
              join hrm.periode_payroll pp using (periode_payroll_id)
              left join hrm.detail_payroll dp on dp.payroll_karyawan_id = pk.payroll_karyawan_id
              left join hrm.komponen_gaji kg on kg.komponen_id = dp.komponen_id
              left join hrm.hasil_transfer_gaji t on t.payroll_karyawan_id = pk.payroll_karyawan_id
             where pk.karyawan_id = %s and sg.status_terbit = 'TERBIT'
             group by pp.periode_payroll_id, pk.payroll_karyawan_id, t.transfer_id
             order by pp.periode_akhir desc limit 1""", (k,)),
        "sertifikat": db.semua("""select nama_sertifikat, tgl_kedaluwarsa, tgl_kedaluwarsa - %s as sisa_hari
                                    from hrm.sertifikat
                                   where karyawan_id = %s and status_sertifikat = 'AKTIF' and tgl_kedaluwarsa <= %s
                                   order by tgl_kedaluwarsa""", (hari, k, hari + timedelta(days=60))),
        "jam_kerja": jk,
        "grafik_jam": _grafik_jam(jk),
        "menit_minggu": sum(r["menit"] for r in minggu),
        "hari_minggu": len(minggu),
        "koreksi_tunda": next((r for r in jk if r.get("koreksi")), None),
    }


def label_shift(nama):
    """'Teknisi pagi' -> 'Pagi', 'Support shift 1' -> 'Support 1', 'Kantor Senin-Jumat' -> 'Kantor'."""
    n = nama.replace("Teknisi ", "").replace(" shift", "").split(" Senin")[0]
    return n[:1].upper() + n[1:]


def _kelas_shift(jam_mulai):
    if jam_mulai is None:
        return ""
    return "pagi" if jam_mulai.hour < 12 else "siang"


def beranda_atasan(p, hari):
    sekarang = _sekarang()
    tim = db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan,
               a.jam_masuk, a.status_absensi, a.menit_terlambat,
               s.nama_shift, s.jam_mulai as shift_mulai, s.jam_selesai as shift_selesai,
               (select c.tgl_akhir from hrm.cuti c where c.karyawan_id = k.karyawan_id and c.status_pengajuan = 'DISETUJUI'
                   and %(h)s between c.tgl_mulai and c.tgl_akhir limit 1) as cuti_sampai,
               (select jc.nama_jenis from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                 where c.karyawan_id = k.karyawan_id and c.status_pengajuan = 'DISETUJUI'
                   and %(h)s between c.tgl_mulai and c.tgl_akhir limit 1) as cuti_jenis
          from hrm.karyawan k
          join hrm.jabatan j using (jabatan_id)
          left join hrm.absensi a on a.karyawan_id = k.karyawan_id and a.tgl_absensi = %(h)s
          left join hrm.jadwal_shift js on js.karyawan_id = k.karyawan_id and js.tanggal = %(h)s and js.status_jadwal = 'TERJADWAL'
          left join hrm.shift s on s.shift_id = js.shift_id
         where k.atasan_id = %(k)s and k.status_kerja in ('AKTIF', 'PROBATION')
         order by k.nama_lengkap""", {"k": p.karyawan_id, "h": hari})
    tim = [dict(t) for t in tim]
    for t in tim:
        if t["cuti_sampai"]:
            t["ket"], t["pil"] = f'{t["cuti_jenis"]} s.d. {t["cuti_sampai"].day} {BULAN3[t["cuti_sampai"].month - 1]}', ("leave", "Cuti")
        elif t["jam_masuk"]:
            jm = t["jam_masuk"].astimezone(WIB)
            telat = f' · {t["menit_terlambat"]} menit' if t["menit_terlambat"] else ""
            t["ket"] = f"Masuk {jm.hour:02d}.{jm.minute:02d}{telat}"
            t["pil"] = ("warn", "Terlambat") if t["status_absensi"] == "TERLAMBAT" else ("ok", "Hadir")
        elif t["shift_mulai"] and hari == sekarang.date() and t["shift_mulai"] > sekarang.time():
            t["ket"], t["pil"] = f'Shift mulai {t["shift_mulai"].hour:02d}.{t["shift_mulai"].minute:02d}', ("", "Belum mulai")
        elif t["shift_mulai"] is None:
            t["ket"], t["pil"] = "Tidak ada jadwal hari ini", ("", "Libur")
        else:
            t["ket"], t["pil"] = "Belum ada absen masuk", ("bad", "Belum absen")

    hari5 = [hari + timedelta(days=i) for i in range(5)]
    ids = [t["karyawan_id"] for t in tim] or [""]
    jadwal = db.semua("""select js.karyawan_id, js.tanggal, s.nama_shift, s.jam_mulai, s.jam_selesai, js.lokasi_tugas
                           from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                          where js.karyawan_id = any(%s) and js.tanggal between %s and %s and js.status_jadwal = 'TERJADWAL'""",
                      (ids, hari5[0], hari5[-1]))
    cuti = db.semua("""select c.karyawan_id, c.tgl_mulai, c.tgl_akhir, jc.nama_jenis, c.status_pengajuan
                         from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                        where c.karyawan_id = any(%s) and c.status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1', 'DISETUJUI')
                          and c.tgl_mulai <= %s and c.tgl_akhir >= %s""", (ids, hari5[-1], hari5[0]))
    grid = {t["karyawan_id"]: [[] for _ in hari5] for t in tim}
    for j in jadwal:
        i = (j["tanggal"] - hari).days
        jm, js_ = j["jam_mulai"], j["jam_selesai"]
        grid[j["karyawan_id"]][i].append({"kelas": _kelas_shift(jm), "judul": label_shift(j["nama_shift"]),
                                          "ket": j["lokasi_tugas"] or f"{jm.hour:02d}.{jm.minute:02d}–{js_.hour:02d}.{js_.minute:02d}"})
    for c in cuti:
        for i, d in enumerate(hari5):
            if c["tgl_mulai"] <= d <= c["tgl_akhir"]:
                disetujui = c["status_pengajuan"] == "DISETUJUI"
                grid[c["karyawan_id"]][i] = [{"kelas": "cuti" if disetujui else "ajuan", "judul": c["nama_jenis"],
                                              "ket": "disetujui" if disetujui else "menunggu keputusan"}]
    lembur = {r["karyawan_id"]: r for r in db.semua("""
        select l.karyawan_id,
               coalesce(sum(l.total_jam) filter (where l.status_pengajuan = 'DISETUJUI'), 0) as jam,
               coalesce(sum(l.total_jam) filter (where l.status_pengajuan = 'DIAJUKAN'), 0) as menunggu
          from hrm.lembur l join hrm.karyawan k using (karyawan_id)
         where k.atasan_id = %s and date_trunc('month', l.tanggal) = date_trunc('month', %s::date)
         group by l.karyawan_id""", (p.karyawan_id, hari))}
    antrean = antrean_atasan(p)
    return {"tim": tim, "antrean": antrean, "hari5": hari5, "grid": grid,
            "hari3": HARI3, "lembur": lembur,
            "lembur_jam": sum(r["jam"] for r in lembur.values()),
            "lembur_menunggu": sum(r["menunggu"] for r in lembur.values()),
            "hadir": sum(1 for t in tim if t["jam_masuk"]),
            "terlambat": sum(1 for t in tim if t["status_absensi"] == "TERLAMBAT"),
            "jumlah_cuti": sum(1 for t in tim if t["cuti_sampai"]),
            "jumlah_cuti_antrean": sum(1 for a in antrean if a["jenis"] == "cuti"),
            "cuti_nama": [t["nama"] for t in tim if t["cuti_sampai"]],
            "cuti_sampai": min((t["cuti_sampai"] for t in tim if t["cuti_sampai"]), default=None)}


def beranda_staf_hr(p, hari):
    ringkas = db.satu("""
        select (select count(*) from hrm.karyawan where status_kerja in ('AKTIF', 'PROBATION')) as aktif,
               (select count(*) from hrm.karyawan where status_kerja = 'ONBOARDING') as onboarding,
               (select count(*) from hrm.departemen) as departemen,
               (select count(*) from hrm.cuti where status_pengajuan = 'DIAJUKAN') as cuti_atasan,
               (select count(*) from hrm.cuti where status_pengajuan = 'DISETUJUI_TAHAP_1') as cuti_tahap2,
               (select count(*) from hrm.lembur where status_pengajuan = 'DIAJUKAN') as lembur,
               (select count(*) from hrm.koreksi_absensi where status_koreksi = 'DIAJUKAN') as koreksi,
               (select count(*) from hrm.onboarding where status_proses = 'BERJALAN') as onboarding_jalan""")
    tindak = db.semua("""
        select x.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, d.nama_departemen as departemen from (
          select 1 as urut, o.karyawan_id, 'Onboarding' as hal, 'Mulai ' as ket, o.tgl_mulai as tanggal,
                 null::int as sisa_hari, '/rekrutmen' as url, 'Lengkapi' as aksi
            from hrm.onboarding o where o.status_proses = 'BERJALAN'
          union all
          select 2, ka.karyawan_id,
                 'Koreksi absen · ' || case ka.jenis_koreksi when 'LUPA_PULANG' then 'lupa pulang'
                                         when 'LUPA_MASUK' then 'lupa masuk' else 'ubah status' end,
                 'Untuk ', ka.tanggal, null, '/absensi', 'Periksa'
            from hrm.koreksi_absensi ka where ka.status_koreksi = 'DIAJUKAN'
          union all
          select 3, kk.karyawan_id, 'Kontrak ' || lower(kk.jenis_kontrak) || ' berakhir', 'Berakhir ',
                 kk.tgl_akhir, kk.tgl_akhir - %(h)s, '/karyawan', 'Tinjau'
            from hrm.kontrak_kerja kk where kk.tgl_akhir between %(h)s and %(batas)s
          union all
          select 4, s.karyawan_id, s.nama_sertifikat, 'Kedaluwarsa ', s.tgl_kedaluwarsa,
                 s.tgl_kedaluwarsa - %(h)s, '/kinerja', 'Ingatkan'
            from hrm.sertifikat s where s.status_sertifikat = 'AKTIF' and s.tgl_kedaluwarsa between %(h)s and %(batas)s
        ) x
        join hrm.karyawan k on k.karyawan_id = x.karyawan_id
        join hrm.jabatan j on j.jabatan_id = k.jabatan_id
        join hrm.departemen d on d.departemen_id = j.departemen_id
        order by x.urut, x.sisa_hari nulls first limit 8""", {"h": hari, "batas": hari + timedelta(days=60)})
    dep = db.semua("""select nama_departemen, jumlah_karyawan_aktif as jumlah from hrm.v_departemen
                       order by jumlah_karyawan_aktif desc, nama_departemen""")
    return {"ringkas": ringkas, "tindak": tindak, "departemen": dep,
            "dep_maks": max([d["jumlah"] for d in dep] + [1]), "hadir": kehadiran(hari), "gagal": event_gagal(),
            "kode_galat": kode_galat}


TAHAP = [("DRAFT", "Draf", "Absensi dan lembur dikumpulkan"), ("CALCULATED", "Dihitung", "Staf Payroll"),
         ("HR_APPROVED", "Disetujui HR", "Manajer HR"), ("FINANCE_APPROVED", "Disetujui Finance", "Manajer Keuangan"),
         ("PAID", "Dibayar", "Kabar payroll.paid dari Finance")]


def tahap_periode(status):
    urut = [t[0] for t in TAHAP]
    selesai = len(TAHAP) - 1 if status == "LOCKED" else -1 if status == "DRAFT" else urut.index(status)
    return [{"judul": j, "ket": ket, "keadaan": "done" if n <= selesai else ("now" if n == selesai + 1 else "")}
            for n, (_, j, ket) in enumerate(TAHAP)]


def periode_aktif():
    return db.satu("""select p.*, k.nama_lengkap as penghitung
                        from hrm.periode_payroll p left join hrm.karyawan k on k.karyawan_id = p.dihitung_oleh_id
                       order by p.status_periode in ('PAID', 'LOCKED'), p.periode_mulai desc limit 1""")


def periode_sebelum(per):
    return db.satu("""select * from hrm.periode_payroll where periode_mulai < %s
                       order by periode_mulai desc limit 1""", (per["periode_mulai"],))


def _ringkas_payroll(periode_id):
    return db.satu("""select count(*) as orang, coalesce(sum(total_pendapatan), 0) as bruto,
                             coalesce(sum(gaji_bersih), 0) as bersih,
                             coalesce(sum(total_beban_perusahaan), 0) as beban,
                             coalesce(sum(total_pendapatan + total_beban_perusahaan), 0) as biaya
                        from hrm.payroll_karyawan where periode_payroll_id = %s""", (periode_id,))


def _komponen(periode_id, jenis):
    return db.semua("""select kg.kode_komponen, kg.nama_komponen, kg.jenis_komponen, sum(dp.nominal) as nominal
                         from hrm.detail_payroll dp
                         join hrm.komponen_gaji kg using (komponen_id)
                         join hrm.payroll_karyawan pk using (payroll_karyawan_id)
                        where pk.periode_payroll_id = %s and kg.jenis_komponen = any(%s)
                        group by kg.komponen_id order by kg.urutan_tampil""", (periode_id, list(jenis)))


def beranda_staf_payroll(p, hari):
    per = periode_aktif()
    if not per:
        return {"periode": None}
    pid = per["periode_payroll_id"]
    masukan = db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, kg.nama_komponen, kg.sumber_komponen, kg.jenis_komponen,
               dp.nominal, dp.keterangan
          from hrm.detail_payroll dp
          join hrm.komponen_gaji kg using (komponen_id)
          join hrm.payroll_karyawan pk using (payroll_karyawan_id)
          join hrm.karyawan k on k.karyawan_id = pk.karyawan_id
         where pk.periode_payroll_id = %s and kg.sumber_komponen in ('FINANCE', 'LEMBUR')
         order by kg.sumber_komponen, k.nama_lengkap limit 10""", (pid,))
    lembur = db.satu("""select coalesce(sum(total_jam), 0) as jam from hrm.lembur
                         where status_pengajuan = 'DISETUJUI' and tanggal between %s and %s""",
                     (per["periode_mulai"], per["periode_akhir"]))["jam"]
    komisi_event = db.satu("""select dibuat_pada from hrm.catatan_event
                               where arah = 'MASUK' and jenis_event = 'commission.finalized' and referensi_id = %s
                               order by dibuat_pada desc limit 1""", (per["kode_periode"],))
    sebelum = periode_sebelum(per)
    riwayat = db.semua("""select p.kode_periode, p.status_periode, p.tgl_bayar_rencana, p.ref_jurnal_finance,
                                 coalesce(sum(pk.total_pendapatan + pk.total_beban_perusahaan), 0) as biaya
                            from hrm.periode_payroll p left join hrm.payroll_karyawan pk using (periode_payroll_id)
                           group by p.periode_payroll_id order by p.periode_mulai desc limit 4""")
    return {"periode": per, "tahap": tahap_periode(per["status_periode"]),
            "ringkas": _ringkas_payroll(pid), "lalu": _ringkas_payroll(sebelum["periode_payroll_id"]) if sebelum else None,
            "sebelum": sebelum, "masukan": masukan, "lembur_jam": lembur,
            "pendapatan": _komponen(pid, ["PENDAPATAN"]), "potongan": _komponen(pid, ["POTONGAN", "BEBAN_PERUSAHAAN"]),
            "komisi_event": komisi_event,
            "komisi_ditarik": any(m["sumber_komponen"] == "FINANCE" for m in masukan),
            "riwayat": riwayat, "pusat_biaya": _pusat_biaya(pid),
            "saya_penghitung": per["dihitung_oleh_id"] == p.karyawan_id}


def _pusat_biaya(periode_id):
    return db.semua("""select r.kode_pusat_biaya, d.nama_departemen, r.jumlah_karyawan, r.total_bruto,
                              r.total_gaji_bersih, r.total_biaya_perusahaan
                         from hrm.ringkasan_biaya r join hrm.departemen d using (departemen_id)
                        where r.periode_payroll_id = %s order by r.kode_pusat_biaya""", (periode_id,))


MODUL = ["CRM", "SCM", "FINANCE"]


def status_integrasi(hari):
    rows = db.semua("""select modul_mitra,
                              count(*) filter (where arah = 'MASUK') as masuk,
                              count(*) filter (where arah = 'KELUAR') as keluar,
                              count(*) filter (where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')) as gagal,
                              count(*) filter (where (dibuat_pada at time zone 'Asia/Jakarta')::date = %s) as hari_ini,
                              max(dibuat_pada) as terakhir,
                              (array_agg(jenis_event order by dibuat_pada desc))[1] as jenis_terakhir
                         from hrm.catatan_event group by modul_mitra""", (hari,))
    per = {r["modul_mitra"]: r for r in rows}
    urutan = MODUL + sorted(set(per) - set(MODUL))
    kosong = {"masuk": 0, "keluar": 0, "gagal": 0, "hari_ini": 0, "terakhir": None, "jenis_terakhir": None}
    return [{"modul": m, **{k: per.get(m, kosong)[k] for k in kosong}} for m in urutan]


def beranda_manajer_hr(p, hari):
    per = periode_aktif()
    keputusan = db.semua("""
        select * from (
          select k.karyawan_id, k.nama_lengkap as nama,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 'Mulai' as ket, c.tgl_mulai as tanggal, null::int as sisa_hari, 'cuti' as jenis
            from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id) join hrm.karyawan k using (karyawan_id)
           where c.status_pengajuan = 'DISETUJUI_TAHAP_1'
          union all
          select k.karyawan_id, k.nama_lengkap, 'Kontrak ' || lower(kk.jenis_kontrak), 'Berakhir', kk.tgl_akhir,
                 kk.tgl_akhir - %s, 'kontrak'
            from hrm.kontrak_kerja kk join hrm.karyawan k using (karyawan_id)
           where kk.tgl_akhir between %s and %s
        ) x order by jenis, tanggal""", (hari, hari, hari + timedelta(days=60)))
    kontrak = [x for x in keputusan if x["jenis"] == "kontrak"]
    sebelum = periode_sebelum(per) if per else None
    return {"periode": per, "ringkas": _ringkas_payroll(per["periode_payroll_id"]) if per else None,
            "lalu": _ringkas_payroll(sebelum["periode_payroll_id"]) if sebelum else None, "sebelum": sebelum,
            "pusat_biaya": _pusat_biaya(per["periode_payroll_id"]) if per else [],
            "keputusan": keputusan, "kontrak": kontrak, "integrasi": status_integrasi(hari),
            "jumlah_keputusan": HITUNG["keputusan_manajer"](p),
            "hadir": kehadiran(hari), "gagal": event_gagal(), "kode_galat": kode_galat,
            "saya_penghitung": bool(per) and per["dihitung_oleh_id"] == p.karyawan_id}


# ---------- Integrasi modul ----------

# Teks tetap milik kode, bukan masukan pengguna: nilai `f` dari URL dicocokkan ke kuncinya dulu.
SARINGAN = {
    "semua": "true",
    "gagal": "arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')",
    "masuk": "arah = 'MASUK'",
    "keluar": "arah = 'KELUAR'",
}


def daftar_event(saring, cari):
    return db.semua(f"""
        select event_id, arah, jenis_event, modul_mitra, referensi_id, status_proses, jumlah_percobaan,
               coba_lagi_pada, pesan_galat, dibuat_pada
          from hrm.catatan_event
         where {SARINGAN[saring]} and (jenis_event ilike %(q)s or modul_mitra ilike %(q)s or referensi_id ilike %(q)s)
         order by dibuat_pada desc limit 50""", {"q": f"%{cari}%"})


def jumlah_saringan():
    kolom = ", ".join(f"count(*) filter (where {kondisi}) as {nama}" for nama, kondisi in SARINGAN.items())
    return db.satu(f"select {kolom} from hrm.catatan_event")


def kirim_ulang_gagal():
    rows = db.semua("""update hrm.catatan_event set status_proses = 'MENUNGGU', coba_lagi_pada = null
                        where arah = 'KELUAR' and status_proses in ('GAGAL', 'DEAD_LETTER')
                       returning event_id""")
    return len(rows)


# ---------- Karyawan ----------

STATUS_KERJA = ["AKTIF", "PROBATION", "ONBOARDING", "SUSPENDED", "RESIGNED", "TERMINATED"]


def daftar_karyawan(cari="", status="", departemen=""):
    return db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, k.email_kantor, j.nama_jabatan as jabatan,
               d.nama_departemen as departemen, a.nama_area as area, k.tgl_masuk, k.status_kerja
          from hrm.karyawan k
          join hrm.jabatan j using (jabatan_id)
          join hrm.departemen d using (departemen_id)
          left join hrm.area_kerja a using (area_id)
         where (k.nama_lengkap ilike %(q)s or k.karyawan_id ilike %(q)s or j.nama_jabatan ilike %(q)s)
           and (%(s)s = '' or k.status_kerja = %(s)s)
           and (%(d)s = '' or d.nama_departemen = %(d)s)
         order by k.karyawan_id""", {"q": f"%{cari}%", "s": status, "d": departemen})


def ringkasan_karyawan(hari):
    r = db.satu("""select count(*) as total,
                          count(*) filter (where status_kerja = 'AKTIF') as aktif,
                          count(*) filter (where status_kerja = 'PROBATION') as probation,
                          count(*) filter (where status_kerja = 'ONBOARDING') as onboarding,
                          count(*) filter (where status_kerja in ('SUSPENDED', 'RESIGNED', 'TERMINATED')) as lain,
                          count(*) filter (where date_trunc('month', tgl_masuk) = date_trunc('month', %s::date)) as baru
                     from hrm.karyawan""", (hari,))
    percobaan = db.semua("""select k.nama_lengkap as nama, kk.tgl_akhir from hrm.kontrak_kerja kk
                              join hrm.karyawan k using (karyawan_id)
                             where kk.jenis_kontrak = 'PROBATION' and coalesce(kk.tgl_akhir, %s) >= %s
                             order by kk.tgl_akhir""", (hari, hari))
    return {**r, "percobaan": percobaan, "departemen": [d["nama_departemen"] for d in db.semua(
        "select nama_departemen from hrm.departemen order by nama_departemen")]}


# ---------- Persetujuan cuti dan lembur (tahap 1: atasan langsung atau delegasinya) ----------

class GagalPutus(Exception):
    """Keputusan ditolak karena aturan bisnis. Pesannya ditampilkan ke pengguna apa adanya."""


_SQL_ANTREAN = """
    select * from (
      select 'cuti' as jenis, c.cuti_id as id, k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan,
             jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
             jc.kode as kode_jenis, jc.mengurangi_saldo, jc.perlu_dokumen, c.dokumen_url,
             c.tgl_mulai as tanggal, c.tgl_akhir as sampai, c.durasi_hari as nilai, c.alasan,
             c.tgl_pengajuan as diajukan, false as darurat, null::text as tiket_id,
             null::timestamptz as jam_mulai, null::timestamptz as jam_selesai, r.atas_nama_id
        from hrm.cuti c
        join hrm.jenis_cuti jc using (jenis_cuti_id)
        join hrm.karyawan k using (karyawan_id)
        join hrm.jabatan j on j.jabatan_id = k.jabatan_id
        cross join lateral hrm.fn_rantai_penyetuju(c.karyawan_id, 'CUTI', c.durasi_hari) r
       where c.status_pengajuan = 'DIAJUKAN' and r.urutan = 1 and r.penyetuju_id = %(me)s
      union all
      select 'lembur', l.lembur_id, k.karyawan_id, k.nama_lengkap, j.nama_jabatan,
             case when l.darurat then 'Lembur darurat ' else 'Lembur ' end
               || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
             'LEMBUR', false, false, null,
             l.tanggal, l.tanggal, l.total_jam, l.alasan, l.jam_mulai, l.darurat, l.tiket_id,
             l.jam_mulai, l.jam_selesai, r.atas_nama_id
        from hrm.lembur l
        join hrm.karyawan k using (karyawan_id)
        join hrm.jabatan j on j.jabatan_id = k.jabatan_id
        cross join lateral hrm.fn_rantai_penyetuju(l.karyawan_id, 'LEMBUR') r
       where l.status_pengajuan = 'DIAJUKAN' and r.urutan = 1 and r.penyetuju_id = %(me)s
    ) x
   where %(f)s = 'semua' or jenis = %(f)s
   order by diajukan"""


def antrean_persetujuan(karyawan_id, saring="semua"):
    return db.semua(_SQL_ANTREAN, {"me": karyawan_id, "f": saring})


def konteks_antrean(antrean):
    """Bahan keputusan per pengajuan: sisa cuti, rantai tahap, dan anggota tim yang cuti di tanggal yang sama."""
    hasil = []
    for a in antrean:
        a = dict(a)
        if a["jenis"] == "cuti":
            a["rantai"] = db.semua("""select urutan, penyetuju_id, nama_penyetuju, jabatan
                                        from hrm.fn_rantai_penyetuju(%s, 'CUTI', %s)""", (a["karyawan_id"], a["nilai"]))
            a["saldo"] = db.satu("""select sc.hak_hari, sc.terpakai_hari, sc.hak_hari - sc.terpakai_hari as sisa
                                      from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                                     where sc.karyawan_id = %s and jc.kode = %s and sc.tahun = %s""",
                                 (a["karyawan_id"], a["kode_jenis"], a["tanggal"].year)) if a["mengurangi_saldo"] else None
            a["bentrok"] = db.semua("""
                select k.nama_lengkap as nama, c.tgl_mulai, c.tgl_akhir, c.status_pengajuan
                  from hrm.cuti c join hrm.karyawan k using (karyawan_id)
                 where k.atasan_id = (select atasan_id from hrm.karyawan where karyawan_id = %(k)s)
                   and c.karyawan_id <> %(k)s
                   and c.status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1', 'DISETUJUI')
                   and c.tgl_mulai <= %(akhir)s and c.tgl_akhir >= %(mulai)s
                 order by c.tgl_mulai""", {"k": a["karyawan_id"], "mulai": a["tanggal"], "akhir": a["sampai"]})
            a["lembur_bulan"] = None
        else:
            a["rantai"], a["saldo"], a["bentrok"] = [], None, []
            a["lembur_bulan"] = db.satu("""
                select coalesce(sum(total_jam), 0) as jam from hrm.lembur
                 where karyawan_id = %s and status_pengajuan = 'DISETUJUI'
                   and date_trunc('month', tanggal) = date_trunc('month', %s::date)""",
                                        (a["karyawan_id"], a["tanggal"]))["jam"]
        hasil.append(a)
    return hasil


def riwayat_keputusan(karyawan_id, batas=8):
    return db.semua("""
        select * from (
          select 'cuti' as jenis, pc.keputusan, pc.waktu_keputusan, pc.catatan, pc.urutan_tahap,
                 k.karyawan_id, k.nama_lengkap as nama, c.status_pengajuan as status_sekarang,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 c.tgl_mulai as tanggal, c.tgl_akhir as sampai
            from hrm.persetujuan_cuti pc
            join hrm.cuti c using (cuti_id)
            join hrm.jenis_cuti jc using (jenis_cuti_id)
            join hrm.karyawan k on k.karyawan_id = c.karyawan_id
           where pc.penyetuju_id = %(me)s and pc.keputusan <> 'MENUNGGU'
          union all
          select 'lembur', pl.keputusan, pl.waktu_keputusan, pl.catatan, 1,
                 k.karyawan_id, k.nama_lengkap, l.status_pengajuan,
                 'Lembur ' || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam', l.tanggal, l.tanggal
            from hrm.persetujuan_lembur pl
            join hrm.lembur l using (lembur_id)
            join hrm.karyawan k on k.karyawan_id = l.karyawan_id
           where pl.penyetuju_id = %(me)s and pl.keputusan <> 'MENUNGGU'
        ) x order by waktu_keputusan desc nulls last limit %(n)s""", {"me": karyawan_id, "n": batas})


def ringkasan_keputusan(karyawan_id, hari):
    return db.satu("""
        select count(*) filter (where keputusan = 'DISETUJUI') as setuju,
               count(*) filter (where keputusan = 'DITOLAK') as tolak
          from (select keputusan, waktu_keputusan from hrm.persetujuan_cuti where penyetuju_id = %(me)s
                union all
                select keputusan, waktu_keputusan from hrm.persetujuan_lembur where penyetuju_id = %(me)s) x
         where date_trunc('month', waktu_keputusan at time zone 'Asia/Jakarta') = date_trunc('month', %(h)s::date)""",
                  {"me": karyawan_id, "h": hari})


def _tahap_satu(conn, karyawan_id, dokumen, nilai, saya):
    rantai = conn.execute("select * from hrm.fn_rantai_penyetuju(%s, %s, %s)", (karyawan_id, dokumen, nilai)).fetchall()
    if not rantai or rantai[0]["penyetuju_id"] != saya:
        raise GagalPutus("Anda bukan penyetuju pengajuan ini.")
    return rantai


def _simpan_cuti(conn, cuti_id, tahap, t, keputusan, catatan):
    conn.execute("""insert into hrm.persetujuan_cuti (cuti_id, urutan_tahap, penyetuju_id, atas_nama_id, keputusan,
                                                     waktu_keputusan, catatan)
                    values (%s, %s, %s, %s, %s, now(), %s)
                    on conflict (cuti_id, urutan_tahap) do update
                       set penyetuju_id = excluded.penyetuju_id, atas_nama_id = excluded.atas_nama_id,
                           keputusan = excluded.keputusan, waktu_keputusan = now(), catatan = excluded.catatan""",
                 (cuti_id, tahap, t["penyetuju_id"], t["atas_nama_id"], keputusan, catatan))


def _hari(n):
    return f"{float(n):g}".replace(".", ",")


def putuskan_cuti(saya, cuti_id, setuju, catatan=""):
    """Tahap 1. Cuti sampai 3 hari langsung DISETUJUI dan memotong saldo; lebih dari 3 hari
    menjadi DISETUJUI_TAHAP_1 dan dibuatkan baris tahap 2 untuk Manajer HR (matriks approval)."""
    catatan = (catatan or "").strip()
    if not setuju and not catatan:
        raise GagalPutus("Tulis alasan penolakan supaya karyawan tahu apa yang perlu diperbaiki.")
    with db.transaksi() as conn:
        c = conn.execute("""select c.*, jc.mengurangi_saldo, jc.nama_jenis, k.nama_lengkap as nama
                              from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                              join hrm.karyawan k using (karyawan_id)
                             where c.cuti_id = %s for update of c""", (cuti_id,)).fetchone()
        if not c:
            raise GagalPutus("Pengajuan cuti tidak ditemukan.")
        if c["status_pengajuan"] != "DIAJUKAN":
            raise GagalPutus("Pengajuan ini sudah diputuskan sebelumnya.")
        rantai = _tahap_satu(conn, c["karyawan_id"], "CUTI", c["durasi_hari"], saya)
        t1 = rantai[0]
        nama = c["nama"].split(" ")[0]

        if not setuju:
            _simpan_cuti(conn, cuti_id, 1, t1, "DITOLAK", catatan)
            conn.execute("update hrm.cuti set status_pengajuan = 'DITOLAK' where cuti_id = %s", (cuti_id,))
            return f"Cuti {nama} ditolak"

        saldo = _cek_saldo(conn, c, nama)
        _simpan_cuti(conn, cuti_id, 1, t1, "DISETUJUI", catatan or None)

        if len(rantai) > 1:
            t2 = rantai[1]
            conn.execute("""insert into hrm.persetujuan_cuti (cuti_id, urutan_tahap, penyetuju_id, atas_nama_id, keputusan, batas_waktu)
                            values (%s, 2, %s, %s, 'MENUNGGU', now() + make_interval(days => %s))
                            on conflict (cuti_id, urutan_tahap) do update
                               set penyetuju_id = excluded.penyetuju_id, atas_nama_id = excluded.atas_nama_id,
                                   keputusan = 'MENUNGGU', batas_waktu = excluded.batas_waktu""",
                         (cuti_id, t2["penyetuju_id"], t2["atas_nama_id"], t2["batas_waktu_hari"] or 2))
            conn.execute("update hrm.cuti set status_pengajuan = 'DISETUJUI_TAHAP_1' where cuti_id = %s", (cuti_id,))
            return f"Cuti {nama} disetujui tahap 1, lanjut ke {t2['nama_penyetuju']}"

        conn.execute("update hrm.cuti set status_pengajuan = 'DISETUJUI' where cuti_id = %s", (cuti_id,))
        if saldo:
            conn.execute("update hrm.saldo_cuti set terpakai_hari = terpakai_hari + %s where saldo_id = %s",
                         (c["durasi_hari"], saldo["saldo_id"]))
        return f"Cuti {nama} disetujui"


def putuskan_lembur(saya, lembur_id, setuju, catatan=""):
    catatan = (catatan or "").strip()
    if not setuju and not catatan:
        raise GagalPutus("Tulis alasan penolakan supaya karyawan tahu apa yang perlu diperbaiki.")
    with db.transaksi() as conn:
        lb = conn.execute("""select l.*, k.nama_lengkap as nama from hrm.lembur l join hrm.karyawan k using (karyawan_id)
                              where l.lembur_id = %s for update of l""", (lembur_id,)).fetchone()
        if not lb:
            raise GagalPutus("Pengajuan lembur tidak ditemukan.")
        if lb["status_pengajuan"] != "DIAJUKAN":
            raise GagalPutus("Pengajuan ini sudah diputuskan sebelumnya.")
        t1 = _tahap_satu(conn, lb["karyawan_id"], "LEMBUR", None, saya)[0]
        keputusan = "DISETUJUI" if setuju else "DITOLAK"
        conn.execute("""insert into hrm.persetujuan_lembur (lembur_id, penyetuju_id, atas_nama_id, keputusan, waktu_keputusan, catatan)
                        values (%s, %s, %s, %s, now(), %s)
                        on conflict (lembur_id) do update
                           set penyetuju_id = excluded.penyetuju_id, atas_nama_id = excluded.atas_nama_id,
                               keputusan = excluded.keputusan, waktu_keputusan = now(), catatan = excluded.catatan""",
                     (lembur_id, t1["penyetuju_id"], t1["atas_nama_id"], keputusan, catatan or None))
        conn.execute("update hrm.lembur set status_pengajuan = %s where lembur_id = %s", (keputusan, lembur_id))
        return f"Lembur {lb['nama'].split(' ')[0]} {'disetujui' if setuju else 'ditolak'}"


# ---------- Menunggu saya (Manajer HR): cuti tahap 2 dan persetujuan payroll tahap HR ----------

def antrean_tahap2(karyawan_id):
    return db.semua("""
        select c.cuti_id as id, 'cuti' as jenis, k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan,
               jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
               jc.kode as kode_jenis, jc.mengurangi_saldo, jc.perlu_dokumen, c.dokumen_url,
               c.tgl_mulai as tanggal, c.tgl_akhir as sampai, c.durasi_hari as nilai, c.alasan,
               c.tgl_pengajuan as diajukan, t2.batas_waktu, t2.atas_nama_id,
               p1.nama_lengkap as penyetuju1, t1.waktu_keputusan as waktu1, t1.catatan as catatan1
          from hrm.persetujuan_cuti t2
          join hrm.cuti c using (cuti_id)
          join hrm.jenis_cuti jc using (jenis_cuti_id)
          join hrm.karyawan k on k.karyawan_id = c.karyawan_id
          join hrm.jabatan j on j.jabatan_id = k.jabatan_id
          left join hrm.persetujuan_cuti t1 on t1.cuti_id = c.cuti_id and t1.urutan_tahap = 1
          left join hrm.karyawan p1 on p1.karyawan_id = t1.penyetuju_id
         where t2.urutan_tahap = 2 and t2.keputusan = 'MENUNGGU' and t2.penyetuju_id = %s
           and c.status_pengajuan = 'DISETUJUI_TAHAP_1'
         order by t2.batas_waktu nulls last, c.tgl_pengajuan""", (karyawan_id,))


def payroll_menunggu():
    hasil = []
    for p in db.semua("""select p.*, kh.nama_lengkap as penghitung, kb.nama_lengkap as pembuat
                           from hrm.periode_payroll p
                           left join hrm.karyawan kh on kh.karyawan_id = p.dihitung_oleh_id
                           left join hrm.karyawan kb on kb.karyawan_id = p.dibuat_oleh_id
                          where p.status_periode = 'CALCULATED' order by p.periode_mulai"""):
        p = dict(p)
        sebelum = periode_sebelum(p)
        p.update(ringkas=_ringkas_payroll(p["periode_payroll_id"]), pusat_biaya=_pusat_biaya(p["periode_payroll_id"]),
                 sebelum=sebelum, lalu=_ringkas_payroll(sebelum["periode_payroll_id"]) if sebelum else None)
        hasil.append(p)
    return hasil


def riwayat_manajer(karyawan_id, batas=8):
    return db.semua("""
        select * from (
          select 'cuti' as jenis, pc.keputusan, pc.waktu_keputusan, pc.catatan, k.karyawan_id, k.nama_lengkap as nama,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul
            from hrm.persetujuan_cuti pc
            join hrm.cuti c using (cuti_id)
            join hrm.jenis_cuti jc using (jenis_cuti_id)
            join hrm.karyawan k on k.karyawan_id = c.karyawan_id
           where pc.penyetuju_id = %(me)s and pc.urutan_tahap = 2 and pc.keputusan <> 'MENUNGGU'
          union all
          select 'payroll', pp.keputusan, pp.waktu_keputusan, pp.catatan, null, null, 'Payroll ' || p.kode_periode
            from hrm.persetujuan_payroll pp join hrm.periode_payroll p using (periode_payroll_id)
           where pp.penyetuju_id = %(me)s and pp.tahap = 'HR'
        ) x order by waktu_keputusan desc nulls last limit %(n)s""", {"me": karyawan_id, "n": batas})


def kontrak_berakhir(hari, hari_ke_depan=60):
    return db.semua("""select k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan, kk.jenis_kontrak,
                              kk.tgl_akhir, kk.tgl_akhir - %s as sisa_hari
                         from hrm.kontrak_kerja kk join hrm.karyawan k using (karyawan_id)
                         join hrm.jabatan j on j.jabatan_id = k.jabatan_id
                        where kk.tgl_akhir between %s and %s order by kk.tgl_akhir""",
                    (hari, hari, hari + timedelta(days=hari_ke_depan)))


def _cek_saldo(conn, c, nama):
    """Kunci baris saldo dan pastikan cukup. Mengembalikan baris saldo, atau None kalau jenis cuti tidak memotong saldo."""
    if not c["mengurangi_saldo"]:
        return None
    saldo = conn.execute("""select saldo_id, hak_hari - terpakai_hari as sisa from hrm.saldo_cuti
                             where karyawan_id = %s and jenis_cuti_id = %s and tahun = %s for update""",
                         (c["karyawan_id"], c["jenis_cuti_id"], c["tgl_mulai"].year)).fetchone()
    if not saldo:
        raise GagalPutus(f"Saldo {c['nama_jenis'].lower()} {nama} tahun {c['tgl_mulai'].year} belum diatur Staf HR.")
    if saldo["sisa"] < c["durasi_hari"]:
        raise GagalPutus(f"Sisa {c['nama_jenis'].lower()} {nama} tinggal {_hari(saldo['sisa'])} hari, "
                         f"kurang untuk {_hari(c['durasi_hari'])} hari.")
    return saldo


def putuskan_cuti_tahap2(saya, cuti_id, setuju, catatan=""):
    catatan = (catatan or "").strip()
    if not setuju and not catatan:
        raise GagalPutus("Tulis alasan penolakan supaya karyawan dan atasannya tahu alasannya.")
    with db.transaksi() as conn:
        c = conn.execute("""select c.*, jc.mengurangi_saldo, jc.nama_jenis, k.nama_lengkap as nama
                              from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                              join hrm.karyawan k using (karyawan_id)
                             where c.cuti_id = %s for update of c""", (cuti_id,)).fetchone()
        if not c:
            raise GagalPutus("Pengajuan cuti tidak ditemukan.")
        t2 = conn.execute("""select * from hrm.persetujuan_cuti where cuti_id = %s and urutan_tahap = 2 for update""",
                          (cuti_id,)).fetchone()
        if c["status_pengajuan"] != "DISETUJUI_TAHAP_1" or not t2 or t2["keputusan"] != "MENUNGGU":
            raise GagalPutus("Pengajuan ini sudah diputuskan sebelumnya.")
        if t2["penyetuju_id"] != saya:
            raise GagalPutus("Anda bukan penyetuju tahap 2 pengajuan ini.")
        nama = c["nama"].split(" ")[0]
        if not setuju:
            conn.execute("""update hrm.persetujuan_cuti set keputusan = 'DITOLAK', waktu_keputusan = now(), catatan = %s
                             where persetujuan_cuti_id = %s""", (catatan, t2["persetujuan_cuti_id"]))
            conn.execute("update hrm.cuti set status_pengajuan = 'DITOLAK' where cuti_id = %s", (cuti_id,))
            return f"Cuti {nama} ditolak di tahap 2"
        saldo = _cek_saldo(conn, c, nama)
        conn.execute("""update hrm.persetujuan_cuti set keputusan = 'DISETUJUI', waktu_keputusan = now(), catatan = %s
                         where persetujuan_cuti_id = %s""", (catatan or None, t2["persetujuan_cuti_id"]))
        conn.execute("update hrm.cuti set status_pengajuan = 'DISETUJUI' where cuti_id = %s", (cuti_id,))
        if saldo:
            conn.execute("update hrm.saldo_cuti set terpakai_hari = terpakai_hari + %s where saldo_id = %s",
                         (c["durasi_hari"], saldo["saldo_id"]))
        return f"Cuti {nama} disetujui dan saldo dipotong {_hari(c['durasi_hari'])} hari"


def putuskan_payroll(saya, periode_id, setuju, catatan=""):
    """Persetujuan HR. Trigger database memindahkan status (HR_APPROVED atau kembali ke DRAFT),
    menjaga pemisahan tugas, dan menulis event payroll.approved ke outbox untuk Finance."""
    catatan = (catatan or "").strip()
    if not setuju and not catatan:
        raise GagalPutus("Tulis apa yang perlu diperbaiki Staf Payroll sebelum periode dihitung ulang.")
    with db.transaksi() as conn:
        p = conn.execute("select * from hrm.periode_payroll where periode_payroll_id = %s for update",
                         (periode_id,)).fetchone()
        if not p:
            raise GagalPutus("Periode payroll tidak ditemukan.")
        if p["status_periode"] != "CALCULATED":
            raise GagalPutus(f"Payroll {p['kode_periode']} sudah diputuskan sebelumnya.")
        if saya in (p["dibuat_oleh_id"], p["dihitung_oleh_id"]):
            raise GagalPutus(f"Anda ikut membuat atau menghitung {p['kode_periode']}, jadi persetujuannya harus oleh Manajer HR lain.")
        if setuju and not conn.execute("select 1 from hrm.ringkasan_biaya where periode_payroll_id = %s limit 1",
                                       (periode_id,)).fetchone():
            raise GagalPutus("Ringkasan per pusat biaya belum disusun Staf Payroll, jadi belum bisa dikirim ke Finance.")
        try:
            conn.execute("""insert into hrm.persetujuan_payroll (periode_payroll_id, tahap, penyetuju_id, keputusan, catatan)
                            values (%s, 'HR', %s, %s, %s)""",
                         (periode_id, saya, "DISETUJUI" if setuju else "DITOLAK", catatan or None))
        except psycopg.errors.CheckViolation as e:
            raise GagalPutus(e.diag.message_primary) from e
    if setuju:
        return f"Payroll {p['kode_periode']} disetujui dan dikirim ke Finance"
    return f"Payroll {p['kode_periode']} dikembalikan ke Draf"
