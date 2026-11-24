"""Query layanan mandiri karyawan: absen, koreksi, jadwal, pengajuan cuti dan lembur."""
from datetime import datetime, time, timedelta

from .. import db
from .kueri import WIB, GagalPutus

JENIS_KOREKSI = {"LUPA_MASUK": "Lupa absen masuk", "LUPA_PULANG": "Lupa absen pulang",
                 "LUPA_ABSEN": "Lupa absen masuk dan pulang", "UBAH_STATUS": "Status absen salah"}


def _waktu(hari, jam_teks=None):
    """Gabungkan tanggal kerja dengan jam sekarang (atau jam teks HH:MM) dalam WIB."""
    j = time.fromisoformat(jam_teks) if jam_teks else datetime.now(WIB).time().replace(microsecond=0)
    return datetime.combine(hari, j, WIB)


def jadwal_hari(karyawan_id, hari):
    return db.satu("""select js.jadwal_id, js.lokasi_tugas, s.nama_shift, s.jam_mulai, s.jam_selesai, s.toleransi_menit
                        from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                       where js.karyawan_id = %s and js.tanggal = %s and js.status_jadwal = 'TERJADWAL'""",
                   (karyawan_id, hari))


def absen_masuk(karyawan_id, hari):
    j = jadwal_hari(karyawan_id, hari)
    masuk = _waktu(hari)
    terlambat = 0
    if j:
        mulai = datetime.combine(hari, j["jam_mulai"], WIB)
        menit = int((masuk - mulai).total_seconds() // 60)
        terlambat = menit if menit > j["toleransi_menit"] else 0
    with db.transaksi() as conn:
        if conn.execute("select 1 from hrm.absensi where karyawan_id = %s and tgl_absensi = %s",
                        (karyawan_id, hari)).fetchone():
            raise GagalPutus("Absen masuk hari ini sudah tercatat.")
        if conn.execute("""select 1 from hrm.cuti where karyawan_id = %s and status_pengajuan = 'DISETUJUI'
                             and %s between tgl_mulai and tgl_akhir""", (karyawan_id, hari)).fetchone():
            raise GagalPutus("Hari ini Anda tercatat cuti, jadi tidak perlu absen.")
        conn.execute("""insert into hrm.absensi (karyawan_id, jadwal_id, tgl_absensi, jam_masuk, metode_absensi,
                                                 status_absensi, menit_terlambat)
                        values (%s, %s, %s, %s, 'WEB', %s, %s)""",
                     (karyawan_id, j["jadwal_id"] if j else None, hari, masuk,
                      "TERLAMBAT" if terlambat else "HADIR", terlambat))
    jam = f"{masuk.hour:02d}.{masuk.minute:02d}"
    return f"Absen masuk {jam} tercatat" + (f", terlambat {terlambat} menit" if terlambat else "")


def absen_pulang(karyawan_id, hari):
    pulang = _waktu(hari)
    r = db.satu("""update hrm.absensi set jam_pulang = %s
                    where karyawan_id = %s and tgl_absensi = %s and jam_masuk is not null and jam_pulang is null
                      and jam_masuk <= %s
                   returning jam_pulang""", (pulang, karyawan_id, hari, pulang))
    if not r:
        raise GagalPutus("Belum ada absen masuk hari ini, atau absen pulang sudah tercatat.")
    return f"Absen pulang {pulang.hour:02d}.{pulang.minute:02d} tercatat"


def riwayat_absen(karyawan_id, awal, akhir):
    return db.semua("""
        select d::date as tanggal, a.absensi_id, a.jam_masuk, a.jam_pulang, a.status_absensi, a.menit_terlambat, a.metode_absensi,
               s.nama_shift, s.jam_mulai, s.jam_selesai, js.lokasi_tugas,
               (select ka.status_koreksi from hrm.koreksi_absensi ka where ka.karyawan_id = %(k)s and ka.tanggal = d::date
                 order by ka.tgl_pengajuan desc limit 1) as koreksi
          from generate_series(%(a)s::date, %(b)s::date, interval '1 day') d
          left join hrm.absensi a on a.karyawan_id = %(k)s and a.tgl_absensi = d::date
          left join hrm.jadwal_shift js on js.karyawan_id = %(k)s and js.tanggal = d::date and js.status_jadwal = 'TERJADWAL'
          left join hrm.shift s on s.shift_id = js.shift_id
         order by d desc""", {"k": karyawan_id, "a": awal, "b": akhir})


def rekap_absen(karyawan_id, awal, akhir):
    return db.satu("""select count(*) filter (where status_absensi = 'HADIR') as hadir,
                             count(*) filter (where status_absensi = 'TERLAMBAT') as terlambat,
                             count(*) filter (where status_absensi in ('CUTI','SAKIT','IZIN')) as cuti,
                             count(*) filter (where status_absensi = 'ALPA') as alpa,
                             coalesce(sum(menit_terlambat), 0) as menit_terlambat
                        from hrm.absensi where karyawan_id = %s and tgl_absensi between %s and %s""",
                   (karyawan_id, awal, akhir))


def ajukan_koreksi(karyawan_id, tanggal, jenis, jam_masuk, jam_pulang, alasan, hari):
    if jenis not in JENIS_KOREKSI:
        raise GagalPutus("Pilih jenis koreksi.")
    if tanggal > hari:
        raise GagalPutus("Koreksi hanya untuk tanggal yang sudah lewat atau hari ini.")
    if (hari - tanggal).days > 30:
        raise GagalPutus("Koreksi hanya bisa diajukan paling lama 30 hari setelah tanggalnya.")
    if not (alasan or "").strip():
        raise GagalPutus("Tulis alasan koreksi.")
    if jenis in ("LUPA_MASUK", "LUPA_ABSEN") and not jam_masuk:
        raise GagalPutus("Isi jam masuk yang benar.")
    if jenis in ("LUPA_PULANG", "LUPA_ABSEN") and not jam_pulang:
        raise GagalPutus("Isi jam pulang yang benar.")
    with db.transaksi() as conn:
        if conn.execute("""select 1 from hrm.koreksi_absensi where karyawan_id = %s and tanggal = %s
                             and status_koreksi = 'DIAJUKAN'""", (karyawan_id, tanggal)).fetchone():
            raise GagalPutus("Koreksi untuk tanggal itu masih menunggu Staf HR.")
        ab = conn.execute("select absensi_id from hrm.absensi where karyawan_id = %s and tgl_absensi = %s",
                          (karyawan_id, tanggal)).fetchone()
        conn.execute("""insert into hrm.koreksi_absensi (karyawan_id, tanggal, absensi_id, pengaju_id, jenis_koreksi,
                                                         jam_masuk_usulan, jam_pulang_usulan, alasan)
                        values (%s, %s, %s, %s, %s, %s, %s, %s)""",
                     (karyawan_id, tanggal, ab["absensi_id"] if ab else None, karyawan_id, jenis,
                      _waktu(tanggal, jam_masuk) if jam_masuk else None,
                      _waktu(tanggal, jam_pulang) if jam_pulang else None, alasan.strip()[:300]))
    return "Koreksi diajukan, menunggu Staf HR"


def koreksi_saya(karyawan_id):
    return db.semua("""select ka.*, p.nama_lengkap as penyetuju from hrm.koreksi_absensi ka
                         left join hrm.karyawan p on p.karyawan_id = ka.penyetuju_id
                        where ka.karyawan_id = %s order by ka.tgl_pengajuan desc limit 10""", (karyawan_id,))


def jadwal_rentang(karyawan_id, awal, akhir):
    return db.semua("""
        select d::date as tanggal, js.status_jadwal, js.lokasi_tugas, s.kode, s.nama_shift, s.jam_mulai, s.jam_selesai,
               (select jc.nama_jenis from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                 where c.karyawan_id = %(k)s and c.status_pengajuan in ('DISETUJUI', 'DISETUJUI_TAHAP_1', 'DIAJUKAN')
                   and d::date between c.tgl_mulai and c.tgl_akhir limit 1) as cuti,
               (select c.status_pengajuan from hrm.cuti c
                 where c.karyawan_id = %(k)s and c.status_pengajuan in ('DISETUJUI', 'DISETUJUI_TAHAP_1', 'DIAJUKAN')
                   and d::date between c.tgl_mulai and c.tgl_akhir limit 1) as status_cuti
          from generate_series(%(a)s::date, %(b)s::date, interval '1 day') d
          left join hrm.jadwal_shift js on js.karyawan_id = %(k)s and js.tanggal = d::date
          left join hrm.shift s on s.shift_id = js.shift_id
         order by d""", {"k": karyawan_id, "a": awal, "b": akhir})


# ---------- Pengajuan cuti dan lembur ----------

def jenis_cuti():
    return db.semua("select * from hrm.jenis_cuti order by jenis_cuti_id")


def saldo_saya(karyawan_id, tahun):
    return db.semua("""select jc.kode, jc.nama_jenis, sc.hak_hari, sc.terpakai_hari, sc.hak_hari - sc.terpakai_hari as sisa,
                              coalesce((select sum(c.durasi_hari) from hrm.cuti c where c.karyawan_id = %(k)s
                                          and c.jenis_cuti_id = jc.jenis_cuti_id and c.status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')
                                          and extract(year from c.tgl_mulai) = %(t)s), 0) as tertahan
                         from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                        where sc.karyawan_id = %(k)s and sc.tahun = %(t)s order by jc.jenis_cuti_id""",
                   {"k": karyawan_id, "t": tahun})


def hari_kerja_antara(mulai, akhir):
    n, d = 0, mulai
    while d <= akhir:
        n += d.weekday() < 5
        d += timedelta(days=1)
    return n


def ajukan_cuti(karyawan_id, kode_jenis, mulai, akhir, alasan, hari):
    jc = db.satu("select * from hrm.jenis_cuti where kode = %s", (kode_jenis,))
    if not jc:
        raise GagalPutus("Pilih jenis cuti.")
    if akhir < mulai:
        raise GagalPutus("Tanggal selesai tidak boleh sebelum tanggal mulai.")
    if kode_jenis != "SAKIT" and mulai < hari:
        raise GagalPutus("Cuti tidak bisa diajukan untuk tanggal yang sudah lewat. Untuk sakit, pilih jenis Sakit.")
    if mulai.year != akhir.year:
        raise GagalPutus("Pisahkan cuti yang melewati pergantian tahun menjadi dua pengajuan.")
    durasi = hari_kerja_antara(mulai, akhir)
    if durasi == 0:
        raise GagalPutus("Rentang itu hanya berisi akhir pekan.")
    if jc["hak_hari_default"] and not jc["mengurangi_saldo"] and durasi > jc["hak_hari_default"]:
        raise GagalPutus(f"{jc['nama_jenis']} paling lama {jc['hak_hari_default']:g} hari kerja.")
    with db.transaksi() as conn:
        if conn.execute("""select 1 from hrm.cuti where karyawan_id = %s and status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1', 'DISETUJUI')
                             and tgl_mulai <= %s and tgl_akhir >= %s""", (karyawan_id, akhir, mulai)).fetchone():
            raise GagalPutus("Sudah ada pengajuan cuti di tanggal itu.")
        if jc["mengurangi_saldo"]:
            s = conn.execute("""select sc.hak_hari - sc.terpakai_hari
                                       - coalesce((select sum(c.durasi_hari) from hrm.cuti c where c.karyawan_id = sc.karyawan_id
                                                     and c.jenis_cuti_id = sc.jenis_cuti_id
                                                     and c.status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')
                                                     and extract(year from c.tgl_mulai) = sc.tahun), 0) as sisa
                                  from hrm.saldo_cuti sc where sc.karyawan_id = %s and sc.jenis_cuti_id = %s and sc.tahun = %s""",
                             (karyawan_id, jc["jenis_cuti_id"], mulai.year)).fetchone()
            if not s:
                raise GagalPutus(f"Saldo {jc['nama_jenis'].lower()} {mulai.year} belum diatur Staf HR.")
            if s["sisa"] < durasi:
                raise GagalPutus(f"Sisa {jc['nama_jenis'].lower()} tinggal {float(s['sisa']):g} hari setelah pengajuan lain, kurang untuk {durasi} hari.")
        conn.execute("""insert into hrm.cuti (karyawan_id, jenis_cuti_id, tgl_mulai, tgl_akhir, durasi_hari, alasan)
                        values (%s, %s, %s, %s, %s, %s)""",
                     (karyawan_id, jc["jenis_cuti_id"], mulai, akhir, durasi, (alasan or "").strip()[:300] or None))
    tahap = " Lebih dari 3 hari, jadi juga perlu persetujuan Manajer HR." if durasi > 3 else ""
    return f"{jc['nama_jenis']} {durasi} hari diajukan ke atasan.{tahap}"


def ajukan_lembur(karyawan_id, tanggal, jam_mulai, jam_selesai, alasan, darurat, tiket, hari):
    mulai = _waktu(tanggal, jam_mulai)
    selesai = _waktu(tanggal, jam_selesai)
    if selesai <= mulai:
        selesai += timedelta(days=1)  # lembur melewati tengah malam
    jam = round((selesai - mulai).total_seconds() / 3600, 2)
    if jam > 4:
        raise GagalPutus("Lembur paling lama 4 jam per hari.")
    if not (alasan or "").strip():
        raise GagalPutus("Tulis pekerjaan yang dikerjakan saat lembur.")
    tiket = (tiket or "").strip().upper() or None
    if darurat and not (tiket and tiket.startswith("TKT-")):
        raise GagalPutus("Lembur darurat wajib mencantumkan nomor tiket P1, contoh TKT-20261124-0001.")
    if not darurat and tanggal < hari:
        raise GagalPutus("Lembur biasa diajukan sebelum dikerjakan. Yang sudah lewat hanya untuk lembur darurat P1.")
    if darurat and (hari - tanggal).days > 1:
        raise GagalPutus("Lembur darurat diajukan paling lambat 1 hari kerja sesudahnya.")
    libur = tanggal.weekday() >= 5
    db.satu("""insert into hrm.lembur (karyawan_id, tanggal, jam_mulai, jam_selesai, total_jam, jenis_hari, alasan, darurat, tiket_id)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning lembur_id""",
            (karyawan_id, tanggal, mulai, selesai, jam, "LIBUR" if libur else "KERJA", alasan.strip()[:300], darurat, tiket))
    return f"Lembur {jam:g} jam diajukan ke atasan".replace(".", ",")


def pengajuan_saya(karyawan_id):
    return db.semua("""
        select * from (
          select 'cuti' as jenis, c.cuti_id as id, jc.nama_jenis as nama_jenis,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 c.tgl_mulai as tanggal, c.tgl_akhir as sampai, c.alasan, c.status_pengajuan as status, c.tgl_pengajuan as waktu,
                 (select pc.catatan from hrm.persetujuan_cuti pc where pc.cuti_id = c.cuti_id and pc.keputusan = 'DITOLAK' limit 1) as catatan_tolak
            from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id) where c.karyawan_id = %(k)s
          union all
          select 'lembur', l.lembur_id, 'Lembur',
                 case when l.darurat then 'Lembur darurat ' else 'Lembur ' end || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
                 l.tanggal, l.tanggal, l.alasan, l.status_pengajuan, l.jam_mulai,
                 (select pl.catatan from hrm.persetujuan_lembur pl where pl.lembur_id = l.lembur_id and pl.keputusan = 'DITOLAK')
            from hrm.lembur l where l.karyawan_id = %(k)s
        ) x order by waktu desc""", {"k": karyawan_id})


def batalkan(karyawan_id, jenis, nomor):
    tabel, kunci = ("cuti", "cuti_id") if jenis == "cuti" else ("lembur", "lembur_id")
    r = db.satu(f"""update hrm.{tabel} set status_pengajuan = 'DIBATALKAN'
                     where {kunci} = %s and karyawan_id = %s and status_pengajuan = 'DIAJUKAN' returning {kunci}""",
                (nomor, karyawan_id))
    if not r:
        raise GagalPutus("Hanya pengajuan yang belum diputuskan atasan yang bisa dibatalkan.")
    return "Pengajuan dibatalkan"
