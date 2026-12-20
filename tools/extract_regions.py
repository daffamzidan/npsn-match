"""Extract provinsi + kab/kota (code, name) from a Kemendagri region-code decree.

Usage: python3 tools/extract_regions.py lampiran.txt OUT_DIR
See tools/README.md. Built for Kepmendagri 300.2.2-2138/2025.
"""
import csv, re, sys
from collections import Counter

text = open(sys.argv[1], encoding="utf-8").read().splitlines()
out_dir = sys.argv[2]
header = re.compile(r"^C\.([a-z]{1,2})\.(\d{1,3})\)\s+(.+?)\s+Provinsi\s+(.+?)\s*$")
kec_code = re.compile(r"(?<![\d.])(\d{2})\.(\d{2})\.(\d{2})(?![\d])")
rows, seen = [], set()
for i, line in enumerate(text):
    m = header.match(line.strip())
    if not m or m.group(0) in seen:
        continue
    seen.add(m.group(0))
    name, prov = m.group(3).strip(), m.group(4).strip()
    # Two headings abbreviate "Kabupaten" (see data/SOURCE.md).
    name = re.sub(r"^Kab\.? ", "Kabupaten ", name)
    code = None
    for nxt in text[i + 1 : i + 400]:
        k = kec_code.search(nxt)
        if k:
            code = f"{k.group(1)}.{k.group(2)}"
            break
    rows.append((code, name, prov))

problems = []
if len(rows) != 514: problems.append(f"{len(rows)} kab/kota, want 514")
if any(c is None for c, _, _ in rows): problems.append("missing code")
codes = Counter(c for c, _, _ in rows)
dups = [c for c, n in codes.items() if n > 1]
if dups: problems.append(f"duplicate codes {dups}")
prov_code = {}
for c, _, p in rows:
    prov_code.setdefault(p, set()).add(c[:2])
bad = {p: s for p, s in prov_code.items() if len(s) != 1}
if bad: problems.append(f"province with mixed codes {bad}")
kinds = Counter("kota" if n.startswith("Kota ") else "kabupaten" if n.startswith("Kabupaten ") else "?" for _, n, _ in rows)
if kinds != Counter({"kabupaten": 416, "kota": 98}): problems.append(f"kinds {kinds}")
if len(prov_code) != 38: problems.append(f"{len(prov_code)} provinsi, want 38")
for c, n, p in rows:
    is_kota = n.startswith("Kota ")
    if is_kota != (int(c[3:]) >= 70): problems.append(f"kota/kab code mismatch {c} {n}")
print("problems:", problems or "none")
if problems:
    sys.exit(1)
print(kinds, len(prov_code))

provinces = sorted({(next(iter(s)), p) for p, s in prov_code.items()})
with open(f"{out_dir}/provinsi.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["kode", "nama"]); w.writerows(provinces)
with open(f"{out_dir}/kab_kota.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["kode", "jenis", "nama", "kode_provinsi"])
    for c, n, p in sorted(rows):
        w.writerow([c, "kota" if n.startswith("Kota ") else "kabupaten", n, c[:2]])
