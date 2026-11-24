"""Gambar ERD HRM dari supabase/01_skema.sql -> PDF (satu halaman panjang)."""
import re
import sys
import pymupdf as fitz

SQL, OUT = sys.argv[1], sys.argv[2]

# Parsing
src = open(SQL, encoding="utf8").read()
tables = {}   # name -> dict(cols=[...], uq=[...])
order = []
for m in re.finditer(r"create table hrm\.(\w+) \((.*?)\n\);", src, re.S):
    name, body = m.group(1), m.group(2)
    cols, uqs, pk_comp = [], [], []
    for raw in body.split("\n"):
        line = raw.strip().rstrip(",")
        if not line or line.startswith("--"):
            continue
        low = line.lower()
        if low.startswith("unique ("):
            uqs.append(re.search(r"\((.*?)\)", line).group(1))
            continue
        if low.startswith("primary key ("):
            pk_comp = [c.strip() for c in re.search(r"\((.*?)\)", line).group(1).split(",")]
            continue
        if low.startswith(("check", "constraint", "foreign key")):
            continue
        cname, rest = line.split(None, 1)
        t = rest.lower()
        typ = "?"
        for key, disp in [("double precision", "DOUBLE"), ("timestamptz", "TIMESTAMPTZ"),
                          ("bigint", "BIGINT"), ("smallint", "SMALLINT"), ("integer", "INTEGER"),
                          ("numeric", "NUMERIC"), ("boolean", "BOOLEAN"), ("jsonb", "JSONB"),
                          ("date", "DATE"), ("time", "TIME"), ("text", "TEXT")]:
            if t.startswith(key):
                typ = disp
                break
        nullable = bool(re.search(r"(?<!not )\bnull\b", t.split("check")[0]))
        tags = []
        if "primary key" in t:
            tags.append("PK")
        ref = None
        rm = re.search(r"references hrm\.(\w+)", t)
        if rm:
            ref = rm.group(1)
            tags.append("FK")
        if re.search(r"\bunique\b", t.split("check")[0]):
            tags.append("UQ")
        gen = "generated always as (" in t
        cols.append(dict(name=cname, type=typ, null=nullable, tags=tags, ref=ref, gen=gen))
    for c in cols:
        if c["name"] in pk_comp and "PK" not in c["tags"]:
            c["tags"].insert(0, "PK")
    tables[name] = dict(cols=cols, uq=uqs)
    order.append(name)

for m in re.finditer(r"alter table hrm\.(\w+)\s+add constraint \w+\s+foreign key \((\w+)\) references hrm\.(\w+)", src):
    t, col, ref = m.groups()
    for c in tables[t]["cols"]:
        if c["name"] == col:
            c["tags"].append("FK")
            c["ref"] = ref

# Layout
SECTIONS = [
    ("01  DATA INDUK, AKSES & SIKLUS KARYAWAN", [
        ["departemen", "jabatan", "area_kerja", "pelamar", "seleksi_pelamar"],
        ["karyawan"],
        ["kontrak_kerja", "onboarding", "offboarding", "pengguna"],
        ["pengguna_peran", "peran"]]),
    ("02  ABSENSI & SHIFT", [["shift"], ["jadwal_shift"], ["absensi"], ["koreksi_absensi"]]),
    ("03  CUTI, LEMBUR & PERSETUJUAN", [
        ["jenis_cuti", "saldo_cuti"], ["cuti", "persetujuan_cuti"],
        ["lembur", "persetujuan_lembur"], ["delegasi_persetujuan", "aturan_persetujuan"]]),
    ("04  FITUR PENDUKUNG & AUDIT INTEGRASI", [
        ["sertifikat"], ["penilaian_kinerja"], ["disiplin"], ["catatan_event", "idempotensi_api"]]),
    ("05  PAYROLL HRM  (transfer gaji dilakukan Finance)", [
        ["periode_payroll", "persetujuan_payroll", "ringkasan_biaya"],
        ["payroll_karyawan", "hasil_transfer_gaji"],
        ["detail_payroll", "slip_gaji"],
        ["komponen_gaji"]]),
]
BARU = {"aturan_persetujuan", "idempotensi_api", "hasil_transfer_gaji"}
missing = set(order) - {t for _, cols in SECTIONS for c in cols for t in c}
assert not missing, missing

W = 2400
MARGIN, PAD = 50, 32
TW = 500
GAP = (W - 2 * MARGIN - 2 * PAD - 4 * TW) / 3
HEAD, ROW, FOOT = 30, 21, 19
VGAP = 46
C_BADGE, C_NAME, C_TYPE = 12, 62, 272   # offset x kolom di dalam tabel
C_REF = 398

def table_h(t):
    return HEAD + ROW * len(tables[t]["cols"]) + FOOT * len(tables[t]["uq"]) + 8

boxes = {}      # table -> (rect, section_idx, col_idx)
y = 360         # ruang untuk judul, legenda, panel perubahan
sec_frames = []
for si, (title, columns) in enumerate(SECTIONS):
    top = y
    y0 = top + 58
    bottom = y0
    for ci, col in enumerate(columns):
        x = MARGIN + PAD + ci * (TW + GAP)
        yy = y0
        for t in col:
            h = table_h(t)
            boxes[t] = (fitz.Rect(x, yy, x + TW, yy + h), si, ci)
            yy += h + VGAP
        bottom = max(bottom, yy - VGAP)
    sec_frames.append((title, fitz.Rect(MARGIN, top, W - MARGIN, bottom + 30)))
    y = bottom + 30 + 40

EXT_TOP = y
EXT_H = 300
H = EXT_TOP + EXT_H + 90

# Drawing
doc = fitz.open()
page = doc.new_page(width=W, height=H)
FONTS = {"r": r"C:\Windows\Fonts\segoeui.ttf", "b": r"C:\Windows\Fonts\segoeuib.ttf",
         "i": r"C:\Windows\Fonts\segoeuii.ttf", "sb": r"C:\Windows\Fonts\seguisb.ttf"}
FOBJ = {}
for k, f in FONTS.items():
    page.insert_font(fontname="f" + k, fontfile=f)
    FOBJ[k] = fitz.Font(fontfile=f)

def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

INK, MUTED, LINE = hexc("#1f2a37"), hexc("#6b7280"), hexc("#7a8ca3")
HEAD_BG, HEAD_TX, BORDER = hexc("#e3ecf6"), hexc("#2f4f73"), hexc("#a9bbd0")
SEC_BG, SEC_BD = hexc("#f8fafc"), hexc("#d5dde6")
BADGE = {"PK": hexc("#b45309"), "FK": hexc("#1d4ed8"), "UQ": hexc("#047857")}
ORANGE, ORANGE_BG, NEW_BG = hexc("#b45309"), hexc("#fdebdc"), hexc("#dcfce7")

def text(x, y, s, size=11, font="r", color=INK, align="left"):
    if align != "left":
        w = FOBJ[font].text_length(s, size)
        x = x - w / 2 if align == "center" else x - w
    page.insert_text((x, y), s, fontsize=size, fontname="f" + font, color=color)

def width(s, size, font="r"):
    return FOBJ[font].text_length(s, size)

# judul & legenda
text(MARGIN, 70, "ERD HRMS PT TELKONUSA DIGITAL", 30, "b")
text(MARGIN, 104, "Khusus data internal HRM  ·  revisi 2  ·  PostgreSQL (Supabase), schema hrm", 15, "r", MUTED)
leg = [
    ("PK", "primary key", BADGE["PK"]), ("FK", "foreign key", BADGE["FK"]), ("UQ", "unique", BADGE["UQ"]),
]
lx, ly = MARGIN, 150
text(lx, ly, "LEGENDA", 13, "b", HEAD_TX)
ly += 26
for b, d, c in leg:
    text(lx, ly, b, 12, "b", c)
    text(lx + 34, ly, d, 12)
    lx += 34 + width(d, 12) + 30
lx = MARGIN
legend_lines = [
    "Garis = relasi 1 ke banyak di dalam satu bagian (garis tegak di sisi 1, kaki gagak di sisi banyak).",
    "“→ tabel” = foreign key ke tabel di bagian lain; garisnya tidak digambar supaya tidak ruwet.",
    "UQ (a, b) di bawah tabel = unique gabungan.  NULL = boleh kosong.  Uang = BIGINT rupiah bulat.",
    "Modul CRM, SCM, Finance tidak punya FK ke HRM; hubungannya lewat API / event (kotak oranye di bawah).",
]
for s in legend_lines:
    ly += 22
    text(lx, ly, s, 12, "r", INK)

# panel perubahan
px, pw = 1290, W - MARGIN - 1290
panel = fitz.Rect(px, 130, px + pw, 330)
page.draw_rect(panel, color=SEC_BD, fill=hexc("#fffbeb"), width=1)
text(px + 20, 158, "PERUBAHAN DARI REVISI 1", 13, "b", ORANGE)
changes = [
    "BARU: ATURAN_PERSETUJUAN (matriks approval PO, credit note, payroll, cuti) + delegasi.",
    "PENYALURAN_GAJI → HASIL_TRANSFER_GAJI: Finance yang mentransfer (payroll.paid).",
    "PERSETUJUAN_PAYROLL punya tahap HR / FINANCE; PERIODE_PAYROLL punya kode PAY-yyyy-mm.",
    "KOREKSI_ABSENSI bisa tanpa absensi (lupa absen); AREA_KERJA punya lat, long, radius.",
    "KARYAWAN: NIK, BPJS, nama_bank; DEP-xx / POS-xx; SERTIFIKAT.jenis; LEMBUR.tiket_id.",
    "CATATAN_EVENT jadi inbox + outbox (payload, retry); BARU: IDEMPOTENSI_API.",
    "Unique gabungan, uang BIGINT, garis relasi payroll diperbaiki.",
]
cy = 158
for s in changes:
    cy += 23
    text(px + 20, cy, "•  " + s, 11.5)

# bingkai bagian
for title, r in sec_frames:
    page.draw_rect(r, color=SEC_BD, fill=SEC_BG, width=1, radius=0.012)
    text(r.x0 + PAD, r.y0 + 34, title, 15, "b", HEAD_TX)

# tabel
row_y = {}   # (table, col) -> y tengah baris
for t, (r, si, ci) in boxes.items():
    page.draw_rect(r, color=BORDER, fill=(1, 1, 1), width=1)
    hr = fitz.Rect(r.x0, r.y0, r.x1, r.y0 + HEAD)
    page.draw_rect(hr, color=BORDER, fill=NEW_BG if t in BARU else HEAD_BG, width=1)
    text(r.x0 + TW / 2, r.y0 + 20, t.upper(), 13, "b", HEAD_TX, "center")
    if t in BARU:
        text(r.x1 - 12, r.y0 + 20, "BARU", 10, "b", hexc("#047857"), "right")
    yy = r.y0 + HEAD
    for c in tables[t]["cols"]:
        mid = yy + ROW / 2
        row_y[(t, c["name"])] = mid
        base = yy + 15
        tags = c["tags"]
        bx = r.x0 + C_BADGE
        for tg in tags:
            text(bx, base, tg, 10, "b", BADGE[tg])
            bx += width(tg, 10, "b") + 4
        text(r.x0 + C_NAME, base, c["name"], 11.5, "sb" if "PK" in tags else "r")
        ty = c["type"] + (" NULL" if c["null"] else "")
        text(r.x0 + C_TYPE, base, ty, 10.5, "r", MUTED)
        if c["gen"]:
            text(r.x0 + C_REF, base, "dihitung otomatis", 9.5, "i", MUTED)
        elif c["ref"]:
            tr = boxes[c["ref"]]
            if tr[1] != si:
                text(r.x0 + C_REF, base, "→ " + c["ref"], 9.5, "i", BADGE["FK"])
            elif c["ref"] == t:
                text(r.x0 + C_REF, base, "→ diri sendiri", 9.5, "i", BADGE["FK"])
        yy += ROW
    for u in tables[t]["uq"]:
        text(r.x0 + C_BADGE, yy + 14, "UQ (" + u + ")", 10, "i", BADGE["UQ"])
        yy += FOOT

# garis relasi dalam satu bagian
def crow(p, d, n):
    """kaki gagak di titik p (tepi kotak), d = arah keluar kotak."""
    q = fitz.Point(p.x + d * 14, p.y)
    page.draw_line(q, fitz.Point(p.x, p.y - 7), color=LINE, width=1.1)
    page.draw_line(q, fitz.Point(p.x, p.y + 7), color=LINE, width=1.1)
    page.draw_line(q, p, color=LINE, width=1.1)

def bar(p, d):
    x = p.x + d * 9
    page.draw_line(fitz.Point(x, p.y - 7), fitz.Point(x, p.y + 7), color=LINE, width=1.3)

lane = {}
for t, (r, si, ci) in boxes.items():
    for c in tables[t]["cols"]:
        ref = c["ref"]
        if not ref or ref == t or boxes[ref][1] != si:
            continue
        pr, _, pci = boxes[ref]
        pk = next(x["name"] for x in tables[ref]["cols"] if "PK" in x["tags"])
        y_child, y_par = row_y[(t, c["name"])], row_y[(ref, pk)]
        if pci < ci:
            p0, d0 = fitz.Point(pr.x1, y_par), 1
            p3, d3 = fitz.Point(r.x0, y_child), -1
        elif pci > ci:
            p0, d0 = fitz.Point(pr.x0, y_par), -1
            p3, d3 = fitz.Point(r.x1, y_child), 1
        else:
            p0, d0 = fitz.Point(pr.x0, y_par), -1
            p3, d3 = fitz.Point(r.x0, y_child), -1
        if pci == ci:
            # garis tegak di luar kotak; tiap relasi digeser supaya tidak menumpuk
            k = lane.get((si, ci, ref), None)
            if k is None:
                k = lane[(si, ci, ref)] = sum(1 for key in lane if key[:2] == (si, ci))
            off = 20 + 9 * k
            pts = [p0, fitz.Point(p0.x - off, p0.y), fitz.Point(p0.x - off, p3.y), p3]
            page.draw_polyline(pts, color=LINE, width=1.1)
        else:
            dx = max(40, abs(p3.x - p0.x) / 2)
            c1 = fitz.Point(p0.x + d0 * dx, p0.y)
            c2 = fitz.Point(p3.x + d3 * dx, p3.y)
            page.draw_bezier(p0, c1, c2, p3, color=LINE, width=1.1)
        bar(p0, d0)
        crow(p3, d3, 0)

# batas antarmodul
er = fitz.Rect(MARGIN, EXT_TOP, W - MARGIN, EXT_TOP + EXT_H)
page.draw_rect(er, color=hexc("#e8c9ad"), fill=hexc("#fffaf5"), width=1)
text(W / 2, EXT_TOP + 32, "BATAS ANTARMODUL  ·  bukan tabel, bukan FK  ·  REST /api/v1 + event bertanda tangan HMAC",
     14, "b", ORANGE, "center")
ext = [
    ("CRM (EKSTERNAL)", [
        "Memanggil HRM: GET /employees/available?role=&area=&date=&shift=",
        "   (JADWAL_SHIFT, CUTI, ABSENSI, SERTIFIKAT), GET /attendance",
        "Menyediakan: GET /kpi  →  PENILAIAN_KINERJA.referensi_kpi_external",
        "Event dari CRM: workorder.*, ticket.* (KPI, LEMBUR.tiket_id),",
        "   subscription.terminated (tarik komisi)",
        "Menerima: employee.hired / offboarding / terminated",
    ]),
    ("SCM (EKSTERNAL)", [
        "Memanggil HRM: GET /employees/{id}",
        "GET /employees/{id}/approvers?doc_type=PURCHASE_ORDER&amount=",
        "   →  ATURAN_PERSETUJUAN + DELEGASI_PERSETUJUAN",
        "Menerima: employee.hired (seragam & perkakas),",
        "   employee.offboarding (cek barang yang dipegang)",
        "Inventaris & peralatan tetap milik SCM",
    ]),
    ("FINANCE (EKSTERNAL)", [
        "Menyediakan: GET /commissions, GET /employee-loans",
        "   →  DETAIL_PAYROLL.ref_sumber_external",
        "Menerima: payroll.approved + GET /payroll-runs/{id}/summary  (RINGKASAN_BIAYA)",
        "Memanggil: POST /payroll-runs/{id}/approval  →  PERSETUJUAN_PAYROLL (FINANCE)",
        "Transfer gaji tgl 28, kirim payroll.paid  →  HASIL_TRANSFER_GAJI",
        "Catat jurnal & anggaran; bukan pemilik perhitungan payroll",
    ]),
]
bw = (er.width - 2 * PAD - 2 * 40) / 3
for i, (title, lines) in enumerate(ext):
    bx = er.x0 + PAD + i * (bw + 40)
    br = fitz.Rect(bx, EXT_TOP + 56, bx + bw, EXT_TOP + EXT_H - 24)
    page.draw_rect(br, color=hexc("#d9a77c"), fill=(1, 1, 1), width=1.2, dashes="[6 4] 0")
    hr = fitz.Rect(br.x0, br.y0, br.x1, br.y0 + 30)
    page.draw_rect(hr, color=None, fill=ORANGE_BG)
    text(br.x0 + bw / 2, br.y0 + 21, title, 13, "b", ORANGE, "center")
    ty = br.y0 + 56
    for s in lines:
        text(br.x0 + 18, ty, s, 11.5)
        ty += 26

text(MARGIN, H - 40, "Sumber: Blueprint Integrasi TelkoNusa, Proposal HRM TelkoNusa, PPT TM 13, ERD HRM revisi 1.  "
     "Gambar ini dibuat otomatis dari supabase/01_skema.sql sehingga selalu sama dengan query.", 11, "i", MUTED)

doc.save(OUT, garbage=4, deflate=True)
print("tabel:", len(tables), "ukuran:", W, "x", round(H))
