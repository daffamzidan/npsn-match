"""Command line for the provinsi and kab/kota list.

    python -m sekolah_match.wilayah "KAB. BANDUNG"
    python -m sekolah_match.wilayah --list --provinsi DIY
"""

from __future__ import annotations

import argparse
import sys

from .regions import find_kab_kota, kab_kota_list


def main(argv=None) -> int:
    """python -m sekolah_match.wilayah "kab. bandung" [--provinsi jabar]"""
    parser = argparse.ArgumentParser(prog="python -m sekolah_match.wilayah", description="Look up a kab/kota.")
    parser.add_argument("text", nargs="?", help="what someone wrote, e.g. 'KAB. BANDUNG' or 'jakbar'")
    parser.add_argument("--provinsi", help="narrow to one provinsi (code, name or alias)")
    parser.add_argument("--list", action="store_true", help="list every kab/kota (of --provinsi, if given)")
    args = parser.parse_args(argv)
    if args.list:
        for item in kab_kota_list(args.provinsi):
            print(f"{item.kode}  {item.nama}  ({item.provinsi.nama})")
        return 0
    if not args.text:
        parser.error("give a name, or --list")
    found = find_kab_kota(args.text, args.provinsi)
    for item in found:
        print(f"{item.kode}  {item.nama}  ({item.provinsi.nama})")
    if not found:
        print("not found", file=sys.stderr)
    return 0 if len(found) == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
