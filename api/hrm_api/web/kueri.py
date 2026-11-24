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
