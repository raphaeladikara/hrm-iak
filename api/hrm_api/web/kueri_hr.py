"""Query modul Staf HR dan atasan: kehadiran tim, absensi & shift, cuti & lembur, kinerja, rekrutmen, data karyawan."""
from datetime import datetime, timedelta

from .. import db
from .kueri import WIB, GagalPutus
from .kueri_saya import JENIS_KOREKSI  # noqa: F401  (dipakai template lewat route)

KODE_STATUS = {"HADIR": "H", "TERLAMBAT": "T", "SETENGAH_HARI": "½", "CUTI": "C", "SAKIT": "S", "IZIN": "I", "ALPA": "A", "LIBUR": "L"}


# ---------- Kehadiran tim (atasan) ----------

def rekap_tim(atasan_id, awal, akhir, hari):
    tim = db.semua("""select k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan
                        from hrm.karyawan k join hrm.jabatan j using (jabatan_id)
                       where k.atasan_id = %s and k.status_kerja in ('AKTIF', 'PROBATION', 'ONBOARDING')
                       order by k.nama_lengkap""", (atasan_id,))
    hasil = []
    for t in tim:
        harian = db.semua("""
            select d::date as tanggal, a.status_absensi, a.menit_terlambat, js.jadwal_id is not null as terjadwal,
                   exists (select 1 from hrm.cuti c where c.karyawan_id = %(k)s and c.status_pengajuan = 'DISETUJUI'
                             and d::date between c.tgl_mulai and c.tgl_akhir) as cuti
              from generate_series(%(a)s::date, %(b)s::date, interval '1 day') d
              left join hrm.absensi a on a.karyawan_id = %(k)s and a.tgl_absensi = d::date
              left join hrm.jadwal_shift js on js.karyawan_id = %(k)s and js.tanggal = d::date and js.status_jadwal = 'TERJADWAL'
             order by d""", {"k": t["karyawan_id"], "a": awal, "b": akhir})
        sel = []
        for h in harian:
            if h["status_absensi"]:
                kode, kelas = KODE_STATUS[h["status_absensi"]], h["status_absensi"].lower()
            elif h["cuti"]:
                kode, kelas = "C", "cuti"
            elif h["terjadwal"] and h["tanggal"] < hari:
                kode, kelas = "!", "kosong"
            elif h["tanggal"] > hari:
                kode, kelas = "", "nanti"
            else:
                kode, kelas = "", "libur" if h["tanggal"].weekday() >= 5 else ""
            sel.append({"tanggal": h["tanggal"], "kode": kode, "kelas": kelas, "telat": h["menit_terlambat"]})
        lembur = db.satu("""select coalesce(sum(total_jam) filter (where status_pengajuan = 'DISETUJUI'), 0) as jam
                              from hrm.lembur where karyawan_id = %s and tanggal between %s and %s""",
                         (t["karyawan_id"], awal, akhir))["jam"]
        hasil.append({**t, "hari": sel, "lembur": lembur,
                      "hadir": sum(1 for s in sel if s["kelas"] == "hadir"),
                      "terlambat": sum(1 for s in sel if s["kelas"] == "terlambat"),
                      "cuti": sum(1 for s in sel if s["kelas"] in ("cuti", "sakit", "izin")),
                      "kosong": sum(1 for s in sel if s["kelas"] in ("kosong", "alpa")),
                      "menit": sum(s["telat"] or 0 for s in sel)})
    return hasil


# ---------- Absensi & shift (Staf HR) ----------

def daftar_shift():
    return db.semua("select * from hrm.shift order by jam_mulai, kode")


def karyawan_aktif():
    return db.semua("""select k.karyawan_id, k.nama_lengkap as nama, j.nama_jabatan as jabatan, j.kelompok_kerja,
                              d.nama_departemen as departemen, k.atasan_id, k.status_kerja
                         from hrm.karyawan k join hrm.jabatan j using (jabatan_id) join hrm.departemen d using (departemen_id)
                        where k.status_kerja in ('AKTIF', 'PROBATION', 'ONBOARDING') order by k.nama_lengkap""")


def jadwal_semua(senin, hari=7, kelompok=None):
    akhir = senin + timedelta(days=hari - 1)
    orang = [o for o in karyawan_aktif() if not kelompok or o["kelompok_kerja"] == kelompok]
    rows = db.semua("""select js.jadwal_id, js.karyawan_id, js.tanggal, js.lokasi_tugas, js.status_jadwal, s.kode, s.nama_shift, s.jam_mulai, s.jam_selesai
                         from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                        where js.tanggal between %s and %s and js.status_jadwal <> 'BATAL'""", (senin, akhir))
    cuti = db.semua("""select c.karyawan_id, c.tgl_mulai, c.tgl_akhir, jc.nama_jenis, c.status_pengajuan
                         from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                        where c.status_pengajuan in ('DISETUJUI', 'DISETUJUI_TAHAP_1', 'DIAJUKAN')
                          and c.tgl_mulai <= %s and c.tgl_akhir >= %s""", (akhir, senin))
    hari_list = [senin + timedelta(days=i) for i in range(hari)]
    grid = {o["karyawan_id"]: [[] for _ in hari_list] for o in orang}
    for r in rows:
        if r["karyawan_id"] in grid:
            grid[r["karyawan_id"]][(r["tanggal"] - senin).days].append(dict(r, jenis="shift"))
    for c in cuti:
        if c["karyawan_id"] not in grid:
            continue
        for i, d in enumerate(hari_list):
            if c["tgl_mulai"] <= d <= c["tgl_akhir"]:
                grid[c["karyawan_id"]][i].append({"jenis": "cuti", "nama_shift": c["nama_jenis"],
                                                  "disetujui": c["status_pengajuan"] == "DISETUJUI"})
    return orang, hari_list, grid


def atur_shift(karyawan_ids, mulai, akhir, shift_kode, lokasi, lewati_akhir_pekan, hari):
    if not karyawan_ids:
        raise GagalPutus("Pilih minimal satu karyawan.")
    if akhir < mulai or (akhir - mulai).days > 31:
        raise GagalPutus("Rentang tanggal tidak valid (paling panjang 31 hari).")
    if mulai < hari:
        raise GagalPutus("Jadwal hanya bisa diatur mulai hari ini.")
    n = 0
    with db.transaksi() as conn:
        if shift_kode == "KOSONG":
            r = conn.execute("""update hrm.jadwal_shift set status_jadwal = 'BATAL'
                                 where karyawan_id = any(%s) and tanggal between %s and %s
                                   and not exists (select 1 from hrm.absensi a where a.jadwal_id = jadwal_shift.jadwal_id)
                                returning jadwal_id""", (karyawan_ids, mulai, akhir)).fetchall()
            return f"{len(r)} jadwal dikosongkan"
        s = conn.execute("select shift_id from hrm.shift where kode = %s", (shift_kode,)).fetchone()
        if not s:
            raise GagalPutus("Pilih shift.")
        d = mulai
        while d <= akhir:
            if not (lewati_akhir_pekan and d.weekday() >= 5):
                for kid in karyawan_ids:
                    conn.execute("""insert into hrm.jadwal_shift (karyawan_id, shift_id, tanggal, lokasi_tugas)
                                    values (%s, %s, %s, %s)
                                    on conflict (karyawan_id, tanggal) do update
                                       set shift_id = excluded.shift_id, lokasi_tugas = excluded.lokasi_tugas,
                                           status_jadwal = 'TERJADWAL'""",
                                 (kid, s["shift_id"], d, (lokasi or "").strip() or None))
                    n += 1
            d += timedelta(days=1)
    return f"{n} jadwal disimpan"


def antrean_koreksi():
    return db.semua("""
        select ka.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, a.jam_masuk, a.jam_pulang, a.status_absensi,
               s.nama_shift, s.jam_mulai as shift_mulai, s.jam_selesai as shift_selesai
          from hrm.koreksi_absensi ka
          join hrm.karyawan k on k.karyawan_id = ka.karyawan_id
          join hrm.jabatan j on j.jabatan_id = k.jabatan_id
          left join hrm.absensi a on a.absensi_id = ka.absensi_id
          left join hrm.jadwal_shift js on js.karyawan_id = ka.karyawan_id and js.tanggal = ka.tanggal
          left join hrm.shift s on s.shift_id = js.shift_id
         where ka.status_koreksi = 'DIAJUKAN' order by ka.tgl_pengajuan""")


def _periode_terkunci(conn, tanggal):
    return conn.execute("""select kode_periode from hrm.periode_payroll where %s between periode_mulai and periode_akhir
                             and status_periode not in ('DRAFT') limit 1""", (tanggal,)).fetchone()


def putuskan_koreksi(saya, koreksi_id, setuju):
    with db.transaksi() as conn:
        ka = conn.execute("select * from hrm.koreksi_absensi where koreksi_id = %s for update", (koreksi_id,)).fetchone()
        if not ka or ka["status_koreksi"] != "DIAJUKAN":
            raise GagalPutus("Koreksi ini sudah diputuskan.")
        if ka["pengaju_id"] == saya:
            raise GagalPutus("Koreksi absen milik sendiri harus diputuskan Staf HR lain.")
        if not setuju:
            conn.execute("update hrm.koreksi_absensi set status_koreksi = 'DITOLAK', penyetuju_id = %s where koreksi_id = %s",
                         (saya, koreksi_id))
            return "Koreksi ditolak"
        terkunci = _periode_terkunci(conn, ka["tanggal"])
        if terkunci:
            raise GagalPutus(f"Payroll {terkunci['kode_periode']} untuk tanggal itu sudah dihitung. Koreksi masuk periode berikutnya lewat Staf Payroll.")
        js = conn.execute("""select js.jadwal_id, s.jam_mulai, s.toleransi_menit from hrm.jadwal_shift js join hrm.shift s using (shift_id)
                              where js.karyawan_id = %s and js.tanggal = %s""", (ka["karyawan_id"], ka["tanggal"])).fetchone()
        ab = conn.execute("select * from hrm.absensi where karyawan_id = %s and tgl_absensi = %s for update",
                          (ka["karyawan_id"], ka["tanggal"])).fetchone()
        masuk = ka["jam_masuk_usulan"] or (ab["jam_masuk"] if ab else None)
        pulang = ka["jam_pulang_usulan"] or (ab["jam_pulang"] if ab else None)
        telat = 0
        if masuk and js and ka["jenis_koreksi"] != "UBAH_STATUS":
            menit = int((masuk - datetime.combine(ka["tanggal"], js["jam_mulai"], WIB)).total_seconds() // 60)
            telat = menit if menit > js["toleransi_menit"] else 0
        status = "TERLAMBAT" if telat else "HADIR"
        if ab:
            conn.execute("""update hrm.absensi set jam_masuk = %s, jam_pulang = %s, status_absensi = %s, menit_terlambat = %s,
                                   metode_absensi = 'KOREKSI' where absensi_id = %s""",
                         (masuk, pulang, status, telat, ab["absensi_id"]))
        else:
            conn.execute("""insert into hrm.absensi (karyawan_id, jadwal_id, tgl_absensi, jam_masuk, jam_pulang, metode_absensi,
                                                     status_absensi, menit_terlambat)
                            values (%s, %s, %s, %s, %s, 'KOREKSI', %s, %s)""",
                         (ka["karyawan_id"], js["jadwal_id"] if js else None, ka["tanggal"], masuk, pulang, status, telat))
        conn.execute("update hrm.koreksi_absensi set status_koreksi = 'DISETUJUI', penyetuju_id = %s where koreksi_id = %s",
                     (saya, koreksi_id))
    return "Koreksi disetujui dan absensi diperbarui"


def rekap_hari(hari):
    return db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, d.nama_departemen as departemen, a.jam_masuk, a.jam_pulang,
               a.status_absensi, a.menit_terlambat, a.metode_absensi, s.nama_shift, s.jam_mulai
          from hrm.karyawan k join hrm.jabatan j using (jabatan_id) join hrm.departemen d using (departemen_id)
          left join hrm.absensi a on a.karyawan_id = k.karyawan_id and a.tgl_absensi = %(h)s
          left join hrm.jadwal_shift js on js.karyawan_id = k.karyawan_id and js.tanggal = %(h)s and js.status_jadwal = 'TERJADWAL'
          left join hrm.shift s on s.shift_id = js.shift_id
         where k.status_kerja in ('AKTIF', 'PROBATION', 'ONBOARDING')
         order by a.jam_masuk nulls last, k.nama_lengkap""", {"h": hari})


# ---------- Cuti & lembur (Staf HR) ----------

def semua_pengajuan(saring, cari):
    kondisi = {"menunggu": "status in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')", "disetujui": "status = 'DISETUJUI'",
               "ditolak": "status in ('DITOLAK', 'DIBATALKAN')", "semua": "true"}[saring]
    return db.semua(f"""
        select * from (
          select 'cuti' as jenis, c.cuti_id as id, k.karyawan_id, k.nama_lengkap as nama, d.nama_departemen as departemen,
                 jc.nama_jenis || ' ' || replace(trim_scale(c.durasi_hari)::text, '.', ',') || ' hari' as judul,
                 c.tgl_mulai as tanggal, c.tgl_akhir as sampai, c.alasan, c.status_pengajuan as status, c.tgl_pengajuan as waktu,
                 (select p.nama_lengkap from hrm.persetujuan_cuti pc join hrm.karyawan p on p.karyawan_id = pc.penyetuju_id
                   where pc.cuti_id = c.cuti_id and pc.keputusan = 'MENUNGGU' limit 1) as menunggu_di,
                 (select r.nama_penyetuju from hrm.fn_rantai_penyetuju(c.karyawan_id, 'CUTI', c.durasi_hari) r where r.urutan = 1) as atasan
            from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
            join hrm.karyawan k using (karyawan_id) join hrm.jabatan j on j.jabatan_id = k.jabatan_id
            join hrm.departemen d on d.departemen_id = j.departemen_id
          union all
          select 'lembur', l.lembur_id, k.karyawan_id, k.nama_lengkap, d.nama_departemen,
                 case when l.darurat then 'Lembur darurat ' else 'Lembur ' end || replace(trim_scale(l.total_jam)::text, '.', ',') || ' jam',
                 l.tanggal, l.tanggal, l.alasan, l.status_pengajuan, l.jam_mulai, null,
                 (select r.nama_penyetuju from hrm.fn_rantai_penyetuju(l.karyawan_id, 'LEMBUR') r where r.urutan = 1)
            from hrm.lembur l join hrm.karyawan k using (karyawan_id) join hrm.jabatan j on j.jabatan_id = k.jabatan_id
            join hrm.departemen d on d.departemen_id = j.departemen_id
        ) x where {kondisi} and (nama ilike %(q)s or judul ilike %(q)s) order by waktu desc limit 100""", {"q": f"%{cari}%"})


def jumlah_pengajuan():
    return db.satu("""select count(*) filter (where status in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')) as menunggu,
                             count(*) filter (where status = 'DISETUJUI') as disetujui,
                             count(*) filter (where status in ('DITOLAK', 'DIBATALKAN')) as ditolak, count(*) as semua
                        from (select status_pengajuan as status from hrm.cuti union all
                              select status_pengajuan from hrm.lembur) x""")


def saldo_semua(tahun):
    return db.semua("""
        select k.karyawan_id, k.nama_lengkap as nama, k.status_kerja, d.nama_departemen as departemen,
               sc.hak_hari, sc.terpakai_hari, sc.hak_hari - sc.terpakai_hari as sisa,
               coalesce((select sum(c.durasi_hari) from hrm.cuti c join hrm.jenis_cuti jc using (jenis_cuti_id)
                          where c.karyawan_id = k.karyawan_id and jc.kode = 'TAHUNAN'
                            and c.status_pengajuan in ('DIAJUKAN', 'DISETUJUI_TAHAP_1')
                            and extract(year from c.tgl_mulai) = %(t)s), 0) as tertahan
          from hrm.karyawan k join hrm.jabatan j using (jabatan_id) join hrm.departemen d using (departemen_id)
          left join hrm.saldo_cuti sc on sc.karyawan_id = k.karyawan_id and sc.tahun = %(t)s
               and sc.jenis_cuti_id = (select jenis_cuti_id from hrm.jenis_cuti where kode = 'TAHUNAN')
         where k.status_kerja in ('AKTIF', 'PROBATION', 'ONBOARDING')
         order by sc.saldo_id is not null, k.nama_lengkap""", {"t": tahun})


def atur_saldo(karyawan_id, tahun, hak):
    if hak < 0 or hak > 40:
        raise GagalPutus("Hak cuti antara 0 dan 40 hari.")
    with db.transaksi() as conn:
        lama = conn.execute("""select sc.terpakai_hari from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                                where sc.karyawan_id = %s and sc.tahun = %s and jc.kode = 'TAHUNAN'""",
                            (karyawan_id, tahun)).fetchone()
        if lama and lama["terpakai_hari"] > hak:
            raise GagalPutus(f"Sudah terpakai {float(lama['terpakai_hari']):g} hari, hak tidak boleh lebih kecil.")
        conn.execute("""insert into hrm.saldo_cuti (karyawan_id, jenis_cuti_id, tahun, hak_hari)
                        select %s, jenis_cuti_id, %s, %s from hrm.jenis_cuti where kode = 'TAHUNAN'
                        on conflict (karyawan_id, jenis_cuti_id, tahun) do update set hak_hari = excluded.hak_hari""",
                     (karyawan_id, tahun, hak))
    return "Saldo cuti disimpan"


def isi_saldo_awal(tahun):
    """Hak 12 hari untuk karyawan aktif yang belum punya saldo, proporsional untuk yang masuk di tahun berjalan."""
    r = db.semua("""
        insert into hrm.saldo_cuti (karyawan_id, jenis_cuti_id, tahun, hak_hari)
        select k.karyawan_id, jc.jenis_cuti_id, %(t)s,
               case when extract(year from k.tgl_masuk) = %(t)s
                    then floor(12 * (13 - extract(month from k.tgl_masuk)) / 12.0) else 12 end
          from hrm.karyawan k cross join hrm.jenis_cuti jc
         where jc.kode = 'TAHUNAN' and k.status_kerja in ('AKTIF', 'PROBATION', 'ONBOARDING')
           and extract(year from k.tgl_masuk) <= %(t)s
        on conflict (karyawan_id, jenis_cuti_id, tahun) do nothing returning saldo_id""", {"t": tahun})
    return f"Saldo {tahun} dibuat untuk {len(r)} karyawan"


# ---------- Kinerja, sertifikat, disiplin ----------

def penilaian(tahun, kuartal):
    return db.semua("""
        select pk.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, p.nama_lengkap as penilai
          from hrm.penilaian_kinerja pk join hrm.karyawan k using (karyawan_id)
          join hrm.jabatan j on j.jabatan_id = k.jabatan_id join hrm.karyawan p on p.karyawan_id = pk.penilai_id
         where pk.tahun = %s and pk.kuartal = %s order by pk.skor_akhir desc""", (tahun, kuartal))


def kehadiran_kuartal(karyawan_id, tahun, kuartal):
    awal = datetime(tahun, 3 * kuartal - 2, 1).date()
    akhir = (datetime(tahun + (kuartal == 4), (3 * kuartal) % 12 + 1, 1) - timedelta(days=1)).date()
    r = db.satu("""select count(*) filter (where js.jadwal_id is not null) as jadwal,
                          count(*) filter (where a.status_absensi = 'HADIR') as tepat,
                          count(*) filter (where a.status_absensi in ('TERLAMBAT', 'SETENGAH_HARI')) as telat
                     from generate_series(%s::date, %s::date, interval '1 day') d
                     left join hrm.jadwal_shift js on js.karyawan_id = %s and js.tanggal = d::date and js.status_jadwal = 'TERJADWAL'
                     left join hrm.absensi a on a.karyawan_id = %s and a.tgl_absensi = d::date""",
                (awal, akhir, karyawan_id, karyawan_id))
    if not r["jadwal"]:
        return None
    return round(min(100, (r["tepat"] + 0.5 * r["telat"]) / r["jadwal"] * 100), 2)


def simpan_penilaian(penilai, karyawan_id, tahun, kuartal, kpi, perilaku, kehadiran, sumber, referensi):
    if karyawan_id == penilai:
        raise GagalPutus("Penilaian kinerja diri sendiri harus diisi orang lain.")
    for nilai in (kpi, perilaku, kehadiran):
        if not 0 <= nilai <= 100:
            raise GagalPutus("Nilai harus antara 0 dan 100.")
    if sumber not in ("CRM", "SCM", "INTERNAL"):
        raise GagalPutus("Pilih sumber KPI.")
    db.satu("""insert into hrm.penilaian_kinerja (karyawan_id, penilai_id, tahun, kuartal, nilai_kpi, nilai_perilaku,
                                                  nilai_kehadiran, sumber_kpi, referensi_kpi_external)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (karyawan_id, tahun, kuartal) do update
                  set penilai_id = excluded.penilai_id, nilai_kpi = excluded.nilai_kpi, nilai_perilaku = excluded.nilai_perilaku,
                      nilai_kehadiran = excluded.nilai_kehadiran, sumber_kpi = excluded.sumber_kpi,
                      referensi_kpi_external = excluded.referensi_kpi_external
               returning penilaian_id""",
            (karyawan_id, penilai, tahun, kuartal, kpi, perilaku, kehadiran, sumber, (referensi or "").strip() or None))
    return "Penilaian disimpan"


def sertifikat_semua(hari):
    return db.semua("""select s.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, s.tgl_kedaluwarsa - %s as sisa_hari
                         from hrm.sertifikat s join hrm.karyawan k using (karyawan_id) join hrm.jabatan j on j.jabatan_id = k.jabatan_id
                        order by s.status_sertifikat, s.tgl_kedaluwarsa nulls last""", (hari,))


def simpan_sertifikat(karyawan_id, jenis, nama, nomor, terbit, kedaluwarsa):
    if jenis not in ("K3_KETINGGIAN", "FIBER_OPTIK", "LISTRIK", "LAINNYA"):
        raise GagalPutus("Pilih jenis sertifikat.")
    if kedaluwarsa and kedaluwarsa <= terbit:
        raise GagalPutus("Tanggal kedaluwarsa harus setelah tanggal terbit.")
    if db.satu("select 1 from hrm.sertifikat where nomor_sertifikat = %s", (nomor.strip(),)):
        raise GagalPutus("Nomor sertifikat sudah terdaftar.")
    db.satu("""insert into hrm.sertifikat (karyawan_id, jenis_sertifikat, nama_sertifikat, nomor_sertifikat, tgl_terbit, tgl_kedaluwarsa)
               values (%s, %s, %s, %s, %s, %s) returning sertifikat_id""",
            (karyawan_id, jenis, nama.strip(), nomor.strip(), terbit, kedaluwarsa))
    return "Sertifikat disimpan"


def cabut_sertifikat(sertifikat_id):
    if not db.satu("""update hrm.sertifikat set status_sertifikat = 'DICABUT' where sertifikat_id = %s
                       and status_sertifikat = 'AKTIF' returning sertifikat_id""", (sertifikat_id,)):
        raise GagalPutus("Sertifikat sudah dicabut.")
    return "Sertifikat dicabut"


def disiplin_semua():
    return db.semua("""select ds.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, p.nama_lengkap as penetap
                         from hrm.disiplin ds join hrm.karyawan k using (karyawan_id)
                         join hrm.jabatan j on j.jabatan_id = k.jabatan_id join hrm.karyawan p on p.karyawan_id = ds.penetap_id
                        order by ds.status_sanksi, ds.tgl_mulai desc""")


def simpan_disiplin(penetap, karyawan_id, jenis, alasan, mulai, akhir):
    if karyawan_id == penetap:
        raise GagalPutus("Sanksi untuk diri sendiri harus ditetapkan orang lain.")
    if jenis not in ("TEGURAN_LISAN", "SP1", "SP2", "SP3", "SKORSING"):
        raise GagalPutus("Pilih jenis sanksi.")
    if not (alasan or "").strip():
        raise GagalPutus("Tulis alasan sanksi.")
    if akhir and akhir < mulai:
        raise GagalPutus("Tanggal akhir tidak boleh sebelum tanggal mulai.")
    if jenis == "SKORSING" and not akhir:
        raise GagalPutus("Skorsing wajib punya tanggal akhir.")
    db.satu("""insert into hrm.disiplin (karyawan_id, penetap_id, jenis_sanksi, alasan, tgl_mulai, tgl_akhir)
               values (%s, %s, %s, %s, %s, %s) returning disiplin_id""",
            (karyawan_id, penetap, jenis, alasan.strip()[:300], mulai, akhir))
    return "Sanksi dicatat" + (". Selama skorsing karyawan tidak muncul di daftar teknisi tersedia untuk CRM." if jenis == "SKORSING" else "")


def ubah_disiplin(disiplin_id, status):
    if status not in ("SELESAI", "DICABUT"):
        raise GagalPutus("Status tidak dikenal.")
    if not db.satu("""update hrm.disiplin set status_sanksi = %s where disiplin_id = %s and status_sanksi = 'AKTIF'
                       returning disiplin_id""", (status, disiplin_id)):
        raise GagalPutus("Sanksi sudah tidak aktif.")
    return "Sanksi " + ("diselesaikan" if status == "SELESAI" else "dicabut")


# ---------- Rekrutmen dan onboarding ----------

TAHAP_SELEKSI = ["BERKAS", "TES", "WAWANCARA", "PENAWARAN"]


def daftar_pelamar():
    return db.semua("""
        select p.*, j.nama_jabatan as jabatan, d.nama_departemen as departemen, d.kode_pusat_biaya,
               (select s.tahap_seleksi || ':' || s.hasil_seleksi from hrm.seleksi_pelamar s where s.pelamar_id = p.pelamar_id
                 order by array_position(array['BERKAS','TES','WAWANCARA','PENAWARAN'], s.tahap_seleksi) desc limit 1) as tahap_terakhir,
               (select k.karyawan_id from hrm.karyawan k where k.pelamar_id = p.pelamar_id) as karyawan_id
          from hrm.pelamar p join hrm.jabatan j using (jabatan_id) join hrm.departemen d using (departemen_id)
         order by p.tgl_melamar desc""")


def seleksi_pelamar(pelamar_id):
    return db.semua("select * from hrm.seleksi_pelamar where pelamar_id = %s order by tgl_seleksi", (pelamar_id,))


def tambah_pelamar(jabatan_id, nama, email, telepon, hari):
    if not nama.strip() or "@" not in email:
        raise GagalPutus("Isi nama dan email pelamar yang valid.")
    db.satu("""insert into hrm.pelamar (jabatan_id, nama_lengkap, email, no_telepon, tgl_melamar)
               values (%s, %s, %s, %s, %s) returning pelamar_id""",
            (jabatan_id, nama.strip(), email.strip().lower(), (telepon or "").strip() or None, hari))
    return f"Pelamar {nama.strip()} ditambahkan"


def catat_seleksi(pelamar_id, tahap, hasil, catatan, hari):
    if tahap not in TAHAP_SELEKSI or hasil not in ("LULUS", "TIDAK_LULUS", "MENUNGGU"):
        raise GagalPutus("Pilih tahap dan hasil seleksi.")
    with db.transaksi() as conn:
        p = conn.execute("select * from hrm.pelamar where pelamar_id = %s for update", (pelamar_id,)).fetchone()
        if not p or p["status_lamaran"] in ("DITERIMA", "DITOLAK", "MUNDUR"):
            raise GagalPutus("Lamaran ini sudah selesai.")
        conn.execute("""insert into hrm.seleksi_pelamar (pelamar_id, tahap_seleksi, tgl_seleksi, hasil_seleksi, catatan)
                        values (%s, %s, %s, %s, %s)
                        on conflict (pelamar_id, tahap_seleksi) do update
                           set hasil_seleksi = excluded.hasil_seleksi, catatan = excluded.catatan, tgl_seleksi = excluded.tgl_seleksi""",
                     (pelamar_id, tahap, hari, hasil, (catatan or "").strip() or None))
        status = ("DITOLAK" if hasil == "TIDAK_LULUS" else
                  "DITAWARI" if tahap == "PENAWARAN" and hasil == "LULUS" else "SELEKSI")
        conn.execute("update hrm.pelamar set status_lamaran = %s where pelamar_id = %s", (status, pelamar_id))
    return f"Tahap {tahap.lower()} dicatat"


def mundur(pelamar_id):
    if not db.satu("""update hrm.pelamar set status_lamaran = 'MUNDUR' where pelamar_id = %s
                       and status_lamaran in ('BARU', 'SELEKSI', 'DITAWARI') returning pelamar_id""", (pelamar_id,)):
        raise GagalPutus("Lamaran ini sudah selesai.")
    return "Pelamar dicatat mundur"


def id_karyawan_berikut(conn):
    r = conn.execute("select max(substr(karyawan_id, 5)::int) as n from hrm.karyawan").fetchone()
    return f"EMP-{(r['n'] or 0) + 1:04d}"


def terima_pelamar(pelamar_id, tgl_masuk, gaji, area_id, atasan_id, ptkp, saya):
    """Pelamar yang lolos penawaran menjadi karyawan ONBOARDING. Trigger database menulis employee.hired."""
    if gaji <= 0:
        raise GagalPutus("Isi gaji pokok.")
    with db.transaksi() as conn:
        p = conn.execute("select * from hrm.pelamar where pelamar_id = %s for update", (pelamar_id,)).fetchone()
        if not p or p["status_lamaran"] != "DITAWARI":
            raise GagalPutus("Hanya pelamar yang sudah lolos tahap penawaran yang bisa diterima.")
        kid = id_karyawan_berikut(conn)
        email = conn.execute("select 1 from hrm.karyawan where email_kantor = %s", (p["email"],)).fetchone()
        conn.execute("""insert into hrm.karyawan (karyawan_id, nama_lengkap, jabatan_id, area_id, atasan_id, pelamar_id,
                                                  email_kantor, no_telepon, tgl_masuk, status_kerja, gaji_pokok, status_ptkp)
                        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'ONBOARDING', %s, %s)""",
                     (kid, p["nama_lengkap"], p["jabatan_id"], area_id, atasan_id or None, pelamar_id,
                      None if email else p["email"], p["no_telepon"], tgl_masuk, gaji, ptkp))
        conn.execute("update hrm.pelamar set status_lamaran = 'DITERIMA' where pelamar_id = %s", (pelamar_id,))
        conn.execute("insert into hrm.onboarding (karyawan_id, tgl_mulai) values (%s, %s)", (kid, tgl_masuk))
        conn.execute("""insert into hrm.kontrak_kerja (karyawan_id, jenis_kontrak, tgl_mulai, tgl_akhir, disetujui_oleh_id)
                        values (%s, 'PROBATION', %s, %s, %s)""",
                     (kid, tgl_masuk, tgl_masuk + timedelta(days=89), saya if saya != kid else None))
    return kid


def daftar_onboarding():
    return db.semua("""select o.*, k.nama_lengkap as nama, j.nama_jabatan as jabatan, k.status_kerja,
                              (select count(*) from hrm.pengguna u where u.karyawan_id = k.karyawan_id) as punya_akun,
                              (select count(*) from hrm.jadwal_shift js where js.karyawan_id = k.karyawan_id) as punya_jadwal,
                              (select count(*) from hrm.saldo_cuti sc where sc.karyawan_id = k.karyawan_id) as punya_saldo,
                              k.nomor_rekening is not null as punya_rekening
                         from hrm.onboarding o join hrm.karyawan k using (karyawan_id) join hrm.jabatan j using (jabatan_id)
                        order by o.status_proses, o.tgl_mulai desc""")


def selesai_onboarding(karyawan_id, hari):
    with db.transaksi() as conn:
        o = conn.execute("""update hrm.onboarding set status_proses = 'SELESAI', tgl_selesai = %s
                             where karyawan_id = %s and status_proses = 'BERJALAN' returning onboarding_id""",
                         (hari, karyawan_id)).fetchone()
        if not o:
            raise GagalPutus("Onboarding ini sudah selesai.")
        conn.execute("update hrm.karyawan set status_kerja = 'PROBATION' where karyawan_id = %s and status_kerja = 'ONBOARDING'",
                     (karyawan_id,))
    return "Onboarding selesai, karyawan masuk masa percobaan"


# ---------- Data karyawan ----------

def profil(karyawan_id, hari):
    k = db.satu("""select k.*, j.nama_jabatan as jabatan, j.kelompok_kerja, d.nama_departemen as departemen, d.kode_pusat_biaya,
                          a.nama_area as area, a.kode as area_kode, at.nama_lengkap as atasan
                     from hrm.karyawan k join hrm.jabatan j using (jabatan_id) join hrm.departemen d using (departemen_id)
                     left join hrm.area_kerja a using (area_id) left join hrm.karyawan at on at.karyawan_id = k.atasan_id
                    where k.karyawan_id = %s""", (karyawan_id,))
    if not k:
        return None
    return {
        "k": k,
        "kontrak": db.semua("""select kk.*, p.nama_lengkap as penyetuju from hrm.kontrak_kerja kk
                                 left join hrm.karyawan p on p.karyawan_id = kk.disetujui_oleh_id
                                where kk.karyawan_id = %s order by kk.tgl_mulai desc""", (karyawan_id,)),
        "sertifikat": db.semua("""select *, tgl_kedaluwarsa - %s as sisa_hari from hrm.sertifikat where karyawan_id = %s
                                   order by tgl_kedaluwarsa""", (hari, karyawan_id)),
        "offboarding": db.satu("""select * from hrm.offboarding where karyawan_id = %s and status_proses <> 'DIBATALKAN'
                                   order by tgl_pengajuan desc limit 1""", (karyawan_id,)),
        "disiplin": db.semua("select * from hrm.disiplin where karyawan_id = %s order by tgl_mulai desc", (karyawan_id,)),
        "bawahan": db.semua("""select karyawan_id, nama_lengkap as nama from hrm.karyawan where atasan_id = %s
                                and status_kerja in ('AKTIF','PROBATION','ONBOARDING') order by nama_lengkap""", (karyawan_id,)),
        "saldo": db.satu("""select sc.hak_hari, sc.terpakai_hari from hrm.saldo_cuti sc join hrm.jenis_cuti jc using (jenis_cuti_id)
                             where sc.karyawan_id = %s and sc.tahun = %s and jc.kode = 'TAHUNAN'""", (karyawan_id, hari.year)),
        "event": db.semua("""select jenis_event, status_proses, dibuat_pada from hrm.catatan_event
                              where referensi_id = %s order by dibuat_pada desc limit 5""", (karyawan_id,)),
    }


def pilihan_form():
    return {"jabatan": db.semua("""select j.jabatan_id, j.nama_jabatan, d.nama_departemen from hrm.jabatan j
                                     join hrm.departemen d using (departemen_id) order by d.nama_departemen, j.nama_jabatan"""),
            "area": db.semua("select area_id, kode, nama_area from hrm.area_kerja order by kode"),
            "atasan": karyawan_aktif()}


def ubah_karyawan(karyawan_id, jabatan_id, area_id, atasan_id, gaji, ptkp, bank, rekening, email):
    if atasan_id == karyawan_id:
        raise GagalPutus("Atasan tidak boleh diri sendiri.")
    if gaji <= 0:
        raise GagalPutus("Gaji pokok harus lebih dari nol.")
    if atasan_id:
        # Cegah lingkaran atasan: calon atasan tidak boleh bawahan (langsung atau tidak) karyawan ini.
        lingkar = db.satu("""with recursive b as (select karyawan_id from hrm.karyawan where atasan_id = %s
                                                  union select k.karyawan_id from hrm.karyawan k join b on k.atasan_id = b.karyawan_id)
                             select 1 from b where karyawan_id = %s""", (karyawan_id, atasan_id))
        if lingkar:
            raise GagalPutus("Calon atasan adalah bawahan karyawan ini.")
    db.satu("""update hrm.karyawan set jabatan_id = %s, area_id = %s, atasan_id = %s, gaji_pokok = %s, status_ptkp = %s,
                      nama_bank = %s, nomor_rekening = %s, email_kantor = %s
                where karyawan_id = %s returning karyawan_id""",
            (jabatan_id, area_id or None, atasan_id or None, gaji, ptkp or None, (bank or "").strip() or None,
             (rekening or "").strip() or None, (email or "").strip().lower() or None, karyawan_id))
    return "Data karyawan disimpan. Gaji baru berlaku untuk periode payroll yang belum dihitung."


def tambah_kontrak(karyawan_id, jenis, mulai, akhir, saya):
    if jenis not in ("PROBATION", "PKWT", "PKWTT"):
        raise GagalPutus("Pilih jenis kontrak.")
    if jenis != "PKWTT" and not akhir:
        raise GagalPutus("Kontrak probation dan PKWT wajib punya tanggal akhir.")
    if akhir and akhir < mulai:
        raise GagalPutus("Tanggal akhir tidak boleh sebelum tanggal mulai.")
    if karyawan_id == saya:
        raise GagalPutus("Kontrak sendiri harus disetujui orang lain.")
    with db.transaksi() as conn:
        conn.execute("""update hrm.kontrak_kerja set tgl_akhir = %s - 1
                         where karyawan_id = %s and (tgl_akhir is null or tgl_akhir >= %s) and tgl_mulai < %s""",
                     (mulai, karyawan_id, mulai, mulai))
        conn.execute("""insert into hrm.kontrak_kerja (karyawan_id, jenis_kontrak, tgl_mulai, tgl_akhir, disetujui_oleh_id)
                        values (%s, %s, %s, %s, %s)""", (karyawan_id, jenis, mulai, akhir, saya))
        if jenis in ("PKWT", "PKWTT"):
            conn.execute("update hrm.karyawan set status_kerja = 'AKTIF' where karyawan_id = %s and status_kerja = 'PROBATION'",
                         (karyawan_id,))
    return f"Kontrak {jenis} dicatat"


def ajukan_offboarding(karyawan_id, jenis, efektif, alasan, hari):
    if jenis not in ("RESIGN", "PHK", "KONTRAK_HABIS"):
        raise GagalPutus("Pilih jenis keluar.")
    if efektif < hari:
        raise GagalPutus("Tanggal efektif tidak boleh sudah lewat.")
    if jenis == "RESIGN" and (efektif - hari).days < 30:
        raise GagalPutus("Resign diajukan minimal 30 hari sebelum tanggal efektif (blueprint).")
    if not (alasan or "").strip():
        raise GagalPutus("Tulis alasan keluar.")
    with db.transaksi() as conn:
        masuk = conn.execute("select tgl_masuk from hrm.karyawan where karyawan_id = %s", (karyawan_id,)).fetchone()
        if masuk and efektif < masuk["tgl_masuk"]:
            raise GagalPutus("Tanggal efektif tidak boleh sebelum tanggal mulai kerja.")
        if conn.execute("""select 1 from hrm.offboarding where karyawan_id = %s and status_proses in ('DIAJUKAN', 'DIPROSES')""",
                        (karyawan_id,)).fetchone():
            raise GagalPutus("Offboarding karyawan ini sudah berjalan.")
        conn.execute("""insert into hrm.offboarding (karyawan_id, jenis_keluar, tgl_pengajuan, tgl_efektif, alasan, status_proses)
                        values (%s, %s, %s, %s, %s, 'DIPROSES')""", (karyawan_id, jenis, hari, efektif, alasan.strip()[:300]))
    return "Offboarding dicatat. Event employee.offboarding dikirim ke CRM, SCM, dan Finance."


def selesai_offboarding(karyawan_id, hari):
    with db.transaksi() as conn:
        o = conn.execute("""select * from hrm.offboarding where karyawan_id = %s and status_proses in ('DIAJUKAN', 'DIPROSES')
                             for update""", (karyawan_id,)).fetchone()
        if not o:
            raise GagalPutus("Tidak ada offboarding yang berjalan.")
        if o["tgl_efektif"] > hari:
            raise GagalPutus(f"Offboarding baru bisa diselesaikan pada tanggal efektif {o['tgl_efektif']:%d-%m-%Y}.")
        conn.execute("update hrm.offboarding set status_proses = 'SELESAI' where offboarding_id = %s", (o["offboarding_id"],))
        conn.execute("""update hrm.karyawan set status_kerja = %s, tgl_keluar = %s where karyawan_id = %s""",
                     ("RESIGNED" if o["jenis_keluar"] == "RESIGN" else "TERMINATED", o["tgl_efektif"], karyawan_id))
        conn.execute("update hrm.pengguna set is_aktif = false where karyawan_id = %s", (karyawan_id,))
    return "Karyawan dinonaktifkan. Event employee.terminated dikirim dan akses dashboard ditutup."


def batal_offboarding(karyawan_id):
    if not db.satu("""update hrm.offboarding set status_proses = 'DIBATALKAN' where karyawan_id = %s
                       and status_proses in ('DIAJUKAN', 'DIPROSES') returning offboarding_id""", (karyawan_id,)):
        raise GagalPutus("Tidak ada offboarding yang berjalan.")
    return "Offboarding dibatalkan"
