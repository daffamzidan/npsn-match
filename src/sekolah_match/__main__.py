"""Command line: search a school table, or map a list of names to NPSN.

    python -m sekolah_match sekolah.csv "sman 1 contoh"
    python -m sekolah_match sekolah.csv --map < names.txt > mapped.csv
"""

from __future__ import annotations

import argparse
import csv
import sys

from .matcher import SchoolIndex
from .table import TableError, read_table


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sekolah_match", description=__doc__.splitlines()[0])
    parser.add_argument("table", help="CSV in the standard format (see README)")
    parser.add_argument("query", nargs="?", help="what a person typed")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--kab-kota", help="only schools in this kab/kota (code or name, e.g. 35.78 or 'Kota Surabaya')")
    parser.add_argument("--provinsi", help="only schools in this provinsi (code, name or alias, e.g. jatim)")
    parser.add_argument(
        "--map",
        action="store_true",
        help="read one name per line from stdin; write input,npsn,nama as CSV (npsn empty when unclear)",
    )
    args = parser.parse_args(argv)

    try:
        table = read_table(args.table)
    except (OSError, TableError) as error:
        print(error, file=sys.stderr)
        return 2
    for problem in table.problems:
        print(f"warning: {problem}", file=sys.stderr)
    index = SchoolIndex(table.schools)

    if args.map:
        writer = csv.writer(sys.stdout)
        writer.writerow(["input", "npsn", "nama"])
        for line in sys.stdin:
            text = line.strip()
            if not text:
                continue
            school = index.best_match(text)
            writer.writerow([text, school.npsn if school else "", school.nama if school else ""])
        return 0

    if not args.query:
        parser.error("give a query, or --map")
    try:
        results = index.search(args.query, limit=args.limit, kab_kota=args.kab_kota, provinsi=args.provinsi)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    if not results:
        print("no match", file=sys.stderr)
        return 1
    for match in results:
        school = match.school
        place = ", ".join(part for part in (school.kab_kota, school.provinsi) if part)
        print(f"{school.npsn}  {school.display_name}  ({place})  rank={match.rank}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
