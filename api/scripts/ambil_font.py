r"""Unduh Manrope dan JetBrains Mono (subset latin) ke hrm_api/static/font, supaya tampilan tidak
bergantung pada Google Fonts saat demo.

    .venv\Scripts\python scripts\ambil_font.py
"""
import re
import sys
import urllib.request
from pathlib import Path

TUJUAN = Path(__file__).resolve().parent.parent / "hrm_api" / "static" / "font"
URL = ("https://fonts.googleapis.com/css2?family=Manrope:wght@400..800"
       "&family=JetBrains+Mono:wght@500&display=swap")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def ambil(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    TUJUAN.mkdir(parents=True, exist_ok=True)
    css = ambil(URL).decode()
    blok = re.findall(r"/\* latin \*/\s*(@font-face\s*\{[^}]*\})", css)
    if not blok:
        sys.exit("Blok latin tidak ditemukan di CSS Google Fonts")
    hasil = []
    for b in blok:
        keluarga = re.search(r"font-family:\s*'([^']+)'", b).group(1).replace(" ", "")
        berat = re.search(r"font-weight:\s*([\d ]+);", b).group(1).strip().replace(" ", "-")
        url = re.search(r"url\((https://[^)]+\.woff2)\)", b).group(1)
        nama = f"{keluarga}-{berat}.woff2"
        (TUJUAN / nama).write_bytes(ambil(url))
        hasil.append(b.replace(url, nama))
        print("diunduh", nama)
    (TUJUAN / "font.css").write_text("\n".join(hasil) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
