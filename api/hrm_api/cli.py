"""Perintah di luar server API.

    py -m hrm_api.cli kirim-event            worker outbox, kirim event tiap 10 detik
    py -m hrm_api.cli kirim-event --sekali   kirim satu batch lalu berhenti
    py -m hrm_api.cli tarik-finance PAY-2026-12
    py -m hrm_api.cli ekspor-openapi openapi.json
    py -m hrm_api.cli buat-akun EMP-0042 rina --peran KARYAWAN
    py -m hrm_api.cli akun-demo              5 akun demo, password dari DEMO_PASSWORD
"""
import argparse
import json
import sys
import time

from . import db
from .config import muat_config


def main():
    parser = argparse.ArgumentParser(prog="hrm_api.cli")
    sub = parser.add_subparsers(dest="perintah", required=True)
    p = sub.add_parser("kirim-event")
    p.add_argument("--sekali", action="store_true")
    p = sub.add_parser("tarik-finance")
    p.add_argument("kode_periode")
    p = sub.add_parser("ekspor-openapi")
    p.add_argument("file")
    p = sub.add_parser("buat-akun")
    p.add_argument("karyawan_id")
    p.add_argument("username")
    p.add_argument("--peran", default="KARYAWAN", help="pisahkan dengan koma, mis. KARYAWAN,STAF_HR")
    sub.add_parser("akun-demo")
    args = parser.parse_args()

    if args.perintah == "ekspor-openapi":
        # Tidak butuh database; konfigurasi palsu cukup untuk membuat skema OpenAPI.
        from . import create_app
        palsu = {"DATABASE_URL": "", "DB_POOL_MAX": 1, "JWT_SECRET": "x" * 32, "JWT_MENIT": 60}
        with open(args.file, "w", encoding="utf8") as f:
            json.dump(create_app(palsu).openapi(), f, indent=2, ensure_ascii=False)
        print(f"OpenAPI ditulis ke {args.file}")
        return

    cfg = muat_config()
    db.buka_pool(cfg["DATABASE_URL"], cfg["DB_POOL_MAX"])
    try:
        if args.perintah == "kirim-event":
            from .outbox import kirim_batch
            while True:
                print(f"{kirim_batch(cfg)} event terkirim")
                if args.sekali:
                    break
                time.sleep(10)
        elif args.perintah == "tarik-finance":
            from .payroll_finance import tarik_komponen_finance
            print(tarik_komponen_finance(cfg, args.kode_periode))
        elif args.perintah == "buat-akun":
            import getpass
            from .web import kueri
            password = getpass.getpass("Password (minimal 8 karakter): ")
            if len(password) < 8:
                sys.exit("Password minimal 8 karakter")
            peran = [x.strip().upper() for x in args.peran.split(",") if x.strip()]
            kueri.buat_akun(args.karyawan_id, args.username, password, peran)
            print(f"Akun {args.username} dibuat dengan peran {', '.join(peran)}")
        elif args.perintah == "akun-demo":
            from .web import kueri
            password = cfg.get("DEMO_PASSWORD")
            if not password or len(password) < 8:
                sys.exit("Isi DEMO_PASSWORD di .env dulu (minimal 8 karakter)")
            dibuat = kueri.buat_akun_demo(password)
            print("Akun demo dibuat: " + (", ".join(dibuat) if dibuat else "tidak ada, semua sudah ada"))
    finally:
        db.tutup_pool()


if __name__ == "__main__":
    main()
