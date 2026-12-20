"""Recipe 1: map an existing column of typed school names to NPSN.

Export the column from your database (an id, what people typed, and their
city if you asked for it), run this, then load the result back:

    python examples/clean_column.py sekolah.csv export.csv \
        --text-column sekolah --city-column kota --out mapped.csv

Every input row comes out once, with these columns added:

    status        matched  | review | not_found
    npsn          the school, only when status is matched
    nama_resmi    its official name
    kab_kota_kode its official kab/kota code, when known
    kandidat      up to 3 candidates for a person to pick from (review rows)
    catatan       why a row needs review

Only "matched" rows are safe to write back automatically.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

# Lets the example run from a clone without installing; drop it in your project.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sekolah_match import SchoolIndex, find_kab_kota, load_csv  # noqa: E402

ADDED = ["status", "npsn", "nama_resmi", "kab_kota_kode", "kandidat", "catatan"]


def describe(index: SchoolIndex, school) -> str:
    place = index.kab_kota_of(school)
    return f"{school.npsn} {school.display_name} ({place.nama if place else school.kab_kota or '?'})"


def map_row(index: SchoolIndex, text: str, city: str) -> dict:
    """The added columns for one row."""
    text = (text or "").strip()
    if not text:
        return {"status": "not_found", "catatan": "empty"}

    # The city narrows the search. "Malang" is two places; search both.
    places = find_kab_kota(city) if city and city.strip() else []
    note = ""
    if city and city.strip() and not places:
        note = f"kab/kota '{city.strip()}' not recognised; searched everywhere"

    results = index.search(text, limit=3, kab_kota=places or None)
    school = index.best_match(text, kab_kota=places or None)
    if places and not results:
        # People do move, and some type the city they live in, not the school's.
        results = index.search(text, limit=3)
        school = None
        if results:
            note = "found only outside the given kab/kota"

    if school:
        place = index.kab_kota_of(school)
        return {
            "status": "matched",
            "npsn": school.npsn,
            "nama_resmi": school.nama,
            "kab_kota_kode": place.kode if place else "",
            "catatan": note,
        }
    if results:
        return {
            "status": "review",
            "kandidat": " | ".join(describe(index, match.school) for match in results),
            "catatan": note or f"{len(results)}+ schools fit; pick one",
        }
    return {"status": "not_found", "catatan": note}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Map a column of typed school names to NPSN.")
    parser.add_argument("table", help="the official school list, CSV in the standard format")
    parser.add_argument("export", help="your CSV with the typed names")
    parser.add_argument("--text-column", default="sekolah", help="column with what people typed")
    parser.add_argument("--city-column", help="optional column with their kab/kota")
    parser.add_argument("--out", default="-", help="output CSV (default: stdout)")
    args = parser.parse_args(argv)

    index = SchoolIndex(load_csv(args.table))
    counts = Counter()
    with open(args.export, newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        missing = [c for c in (args.text_column, args.city_column) if c and c not in (reader.fieldnames or [])]
        if missing:
            print(f"column not found: {', '.join(missing)}; have {reader.fieldnames}", file=sys.stderr)
            return 2
        out = sys.stdout if args.out == "-" else open(args.out, "w", newline="", encoding="utf-8")
        try:
            writer = csv.DictWriter(out, fieldnames=list(reader.fieldnames) + ADDED)
            writer.writeheader()
            for row in reader:
                added = map_row(index, row[args.text_column], row.get(args.city_column, "") if args.city_column else "")
                counts[added["status"]] += 1
                writer.writerow({**row, **{column: added.get(column, "") for column in ADDED}})
        finally:
            if out is not sys.stdout:
                out.close()

    total = sum(counts.values())
    summary = ", ".join(f"{counts[s]} {s}" for s in ("matched", "review", "not_found"))
    print(f"{total} rows: {summary}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
