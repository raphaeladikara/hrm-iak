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
