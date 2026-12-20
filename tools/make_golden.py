"""Write golden/cases.json: inputs with the answers this Python version gives.

A port to another language (JavaScript, Go, PHP, ...) passes when it gives
the same answers. See golden/README.md for the format.

    python3 tools/make_golden.py          # rewrite the file
    python3 tools/make_golden.py --check  # exit 1 if the file is out of date

Rewrite it only on purpose: when behaviour changes, read the diff of
cases.json and make sure every changed answer is the one you want.
All school names are made up; city names are real places.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import sekolah_match  # noqa: E402
from sekolah_match import SchoolIndex, find_kab_kota, resolve_kab_kota, resolve_provinsi, to_display_name  # noqa: E402
from sekolah_match.normalize import has_name_word, normalize_school_name, permits_typo, within_one_edit  # noqa: E402
from sekolah_match.table import School, load_csv  # noqa: E402

OUT = ROOT / "golden" / "cases.json"

NORMALIZE = [
    "  SMAN1  Contoh ", "SMA N. 1 CONTOH", "SMA Negeri 1 Contoh", "SMPN-11", "MAN 2", "MTsN2 Contoh",
    "SMA S Harapan Contoh", "SMA Swasta Harapan Contoh", "SMAS KRISTEN KENARI 3", "SMAK Kenari 3",
    "SD Kr. KENARI 11", "MTsS Al Hikmah Contoh", "SMAIT Nurul Contoh", "SMA Islam Terpadu Nurul Contoh",
    "Sekolah Menengah Atas Bina Cendekia", "Madrasah Aliyah Negeri 2", "SMA Al-Hikmah", "SMA Santo André",
    "SMU 1 Contoh", "SLTP 2 Contoh", "SMA N Contoh", "Kampung N Contoh", "Kampung S Contoh",
    "SD Negeri 060 Contoh", "SMK_Negeri_2", "sma negeri 1, contoh", "SDIT Al Kenari", "MIN 3 Contoh",
    "Sekolah Dasar Negeri 4", "Sekolah Menengah Pertama Negeri 5 Contoh", "Sekolah Menengah Kejuruan Contoh",
    "", "   ", "!!!", "SMA 1/2 Contoh", "smpn13contoh",
]
DISPLAY = [
    "SMA NEGERI 1 CONTOH", "SMAN 1 KOTA CONTOH", "SMAS KRISTEN 1 BPK KENARI", "MTSS DARUL CONTOH",
    "MTSN 1 CONTOH", "MAS BUNGA AL QUR`AN", "SMA ISLAM AL-HIKMAH 8", "MTSS DAARUL MUBTADI-IN",
    "SMP NEGERI I CONTOH", "SD N CONTOH II", "MIS TGK. CHIEK DI CONTOH", "PKBM HARAPAN SCHOOL OF LIFE",
    "SD GMIM 1 CONTOH", "UPTD  SMP NEGERI 1 TANJUNG CONTOH ", "SMA SANTO ANDRÉ", "MTsN 1 Contoh",
    "SDS Kristen I BPK Kenari", "SMAS",
]
ONE_EDIT = [
    ("bandng", "bandung"), ("bandnug", "bandung"), ("bandungg", "bandung"), ("bandang", "bandung"),
    ("bandung", "bandung"), ("jakarta", "bandung"), ("bndng", "bandung"), ("ab", "ba"), ("abc", "ca"),
    ("", "a"), ("", ""), ("andré", "andre"),
]
TYPO_WORDS = ["bandung", "abcd", "abcde", "negeri", "12345", "kenari", "sma", "contoh1", "andré"]
NAME_WORD = ["sma negeri 1", "sma k 1", "sma negeri 1 contoh", "sd it", "kenari", "smp 2 x", ""]

KAB_KOTA = [
    ("Kota Surabaya", None), ("KOTA SURABAYA", None), ("Surabaya", None), ("KAB. BANDUNG", None),
    ("Kab Bandung", None), ("Kabupaten Bandung", None), ("Bandung", None), ("Kota Adm. Jakarta Pusat", None),
    ("Jakarta Pusat", None), ("Kab. Adm. Kep. Seribu", None), ("Fakfak", None), ("Fak Fak", None),
    ("Kabupaten Tolitoli", None), ("Kota Baubau", None), ("35.78", None), ("99.99", None), ("jakbar", None),
    ("Jogja", None), ("solo", None), ("tangsel", None), ("sitaro", None), ("Malang", None), ("Kota Malang", None),
    ("Malang", "jatim"), ("Surabaya", "Jawa Barat"), ("Surbaya", None), ("Narnia", None), ("", None),
    ("Kabupaten Lima Puluh Kota", None), ("Kab. Kep. Siau Tagulandang Biaro", None), ("Gunung Mas", None),
    ("Bandung Barat", None), ("Kota Bandung", "32"),
]
PROVINSI = [
    "Jawa Barat", "Prov. Jawa Barat", "jabar", "32", "DKI Jakarta", "Prov. D.K.I. Jakarta", "D.I. Yogyakarta",
    "DIY", "NTT", "Papua Barat Daya", "Narnia", "", "jatim", "Propinsi Jawa Timur", "99",
]

# Search: each set is its own index. Ties keep the order schools are listed in.
SAMPLE = [s for s in load_csv(ROOT / "tests" / "data" / "contoh-sekolah.csv")]
SEARCH_SETS = [
    {
        "name": "sample",
        "schools": SAMPLE,
        "search": [
            ("SMAN1 Contoh", {}), ("SMA N. 1 Contoh", {}), ("SMAN 1 Contoh", {}), ("SMAN 11 Contoh", {}),
            ("Contoh SMA Negeri 1 Barat", {}), ("SMA Negeri 1 Contoh Timur", {}), ("SMAN 1 Cont", {}),
            ("Contoh", {}), ("Contoh", {"limit": 3}), ("SMA Kristen Kenari", {}), ("SMAS Kristen Kenari 3", {}),
            ("SMAK Kenari 3", {}), ("SDK Kenari 11", {}), ("SD Kristen Kenari 11", {}),
            ("SMA Bina Cendekia Junior College", {}), ("SMAIT Nurul Contoh", {}), ("SMA Kenari 3 Surabaya", {}),
            ("Kenari Surabaya", {}), ("SMA Kenari 3 Malang", {}), ("Bina Cendekia Jakarta", {}),
            ("SMA Kristen Kenari Surabaya", {}), ("SMAN 3 Malang", {}), ("", {}), ("sm", {}), ("SMAN 1", {}),
            ("SMA Negeri", {}), ("SMAK 3", {}), ("SMAN 1 Contho", {}), ("SMAN 1 Cnotoh", {}), ("SMAN 2 Contho", {}),
            ("SMAN 1 Cntho", {}), ("SMA Kenari 3 Surabya", {}), ("SMA Kenrai 3 Surabya", {}),
            ("Bina Cendekia Jakbar", {}), ("SMPN 7 Contoh Jogja", {}),
            ("SMAN 3", {"kab_kota": "Kota Malang"}), ("SMA Negeri 3 Malang", {"kab_kota": "35.73"}),
            ("SMA Negeri 3 Malang", {"kab_kota": "Kab. Malang"}), ("SMA Negeri 3 Malang", {"kab_kota": "Malang"}),
            ("Contoh", {"kab_kota": ["Kota Bandung", "Kab. Bandung Barat"]}), ("Kenari", {"provinsi": "jatim"}),
            ("Kenari", {"provinsi": "Jawa Barat"}), ("Contoh", {"provinsi": "DIY", "kab_kota": "Kota Yogyakarta"}),
            ("sma", {"kab_kota": "Kota Malang"}), ("Kenari", {"kab_kota": "Atlantis"}),
            ("Kenari", {"provinsi": "Narnia"}),
        ],
        "best_match": [
            ("smak kenari 3", {}), ("SMAN 1 Contoh", {}), ("Kenari", {}), ("SMAN 3 Malang", {}),
            ("SMAN 3", {"kab_kota": "kota malang"}), ("SMAN 3", {}), ("SMAN 1 Contho", {}),
        ],
    },
    {
        "name": "exact_hides_typo",
        "schools": [School("99990101", "SMA NEGERI 1 BANDUNG"), School("99990102", "SMA NEGERI 1 BANDING")],
        "search": [("SMAN 1 Bandung", {}), ("SMAN 1 Bandong", {})],
        "best_match": [],
    },
    {
        "name": "places_and_typing",
        "schools": [
            School("99990201", "SMP NEGERI 2", kab_kota="Kota Magelang"),
            School("99990202", "SMKS HARAPAN MITU", kab_kota="Kota Bandung"),
            School("99990203", "SD NEGERI 37 CONTOH", kab_kota="Kabupaten Gunung Mas"),
            School("99990204", "MAS PGRI CONTOH", kab_kota="Kabupaten Lima Puluh Kota"),
            School("99990205", "SD NEGERI 9 CONTOH", kab_kota="Kabupaten Kep. Siau Tagulandang Biaro"),
            School("99990206", "SMA NEGERI 1 CONTOH", kab_kota="Kota Bandung"),
            School("99990207", "SMA NEGERI 1 CONTOH", kab_kota="Kab. Bandung"),
            School("99990208", "MA NEGERI 2 CONTOH", kab_kota="Kota Bandung"),
        ],
        "search": [
            ("SMKS Harapan Mi", {}), ("SMP Negeri 2 Ma", {}), ("SMP Negeri 2 Mage", {}), ("MA Negeri 2", {}),
            ("SD Negeri 37 Contoh Gunung Mas", {}), ("MAS PGRI Contoh Lima Puluh Kota", {}),
            ("SD Negeri 9 Contoh Kepulauan Siau", {}), ("SD Negeri 9 Contoh Kep Siau", {}),
            ("SMAN 1 Contoh Kota Bandung", {}), ("SMAN 1 Contoh Kab Bandung", {}), ("SMAN 1 Contoh Bandung", {}),
        ],
        "best_match": [("SMAN 1 Contoh Bandung", {}), ("SMAN 1 Contoh Kota Bandung", {})],
    },
]


def school_json(school: School) -> dict:
    return {k: v for k, v in school.__dict__.items() if v}


def filters_json(filters: dict) -> dict:
    return {k: filters[k] for k in ("kab_kota", "provinsi", "limit") if k in filters}


def build() -> dict:
    def kab_kota_case(text, provinsi):
        case = {"input": text}
        if provinsi:
            case["provinsi"] = provinsi
        case["find"] = [k.kode for k in find_kab_kota(text, provinsi)]
        resolved = resolve_kab_kota(text, provinsi)
        case["resolve"] = resolved.kode if resolved else None
        return case

    sets = []
    for spec in SEARCH_SETS:
        index = SchoolIndex(spec["schools"])
        search_cases, best_cases = [], []
        for query, filters in spec["search"]:
            case = {"query": query, **filters_json(filters)}
            try:
                case["expected"] = [[m.school.npsn, m.rank] for m in index.search(query, **filters)]
            except ValueError:
                case["error"] = True
            search_cases.append(case)
        for query, filters in spec["best_match"]:
            school = index.best_match(query, **filters)
            best_cases.append({"query": query, **filters_json(filters), "expected": school.npsn if school else None})
        sets.append(
            {
                "name": spec["name"],
                "schools": [school_json(s) for s in spec["schools"]],
                "search": search_cases,
                "best_match": best_cases,
            }
        )

    return {
        "about": "Golden cases for sekolah-match. A port passes when it gives these answers. See golden/README.md.",
        "version": sekolah_match.__version__,
        "normalize": [{"input": t, "expected": normalize_school_name(t)} for t in NORMALIZE],
        "display_name": [{"input": t, "expected": to_display_name(t)} for t in DISPLAY],
        "within_one_edit": [{"a": a, "b": b, "expected": within_one_edit(a, b)} for a, b in ONE_EDIT],
        "permits_typo": [{"input": t, "expected": permits_typo(t)} for t in TYPO_WORDS],
        "has_name_word": [{"input": t, "expected": has_name_word(t)} for t in NAME_WORD],
        "kab_kota": [kab_kota_case(t, p) for t, p in KAB_KOTA],
        "provinsi": [
            {"input": t, "expected": (resolve_provinsi(t).kode if resolve_provinsi(t) else None)} for t in PROVINSI
        ],
        "search_sets": sets,
    }


def render(data: dict) -> str:
    # One case per line: small diffs when behaviour changes, easy to read.
    lines = ["{"]
    keys = list(data)
    for i, key in enumerate(keys):
        value = data[key]
        end = "," if i < len(keys) - 1 else ""
        if isinstance(value, list) and key != "search_sets":
            lines.append(f"  {json.dumps(key)}: [")
            lines += [f"    {json.dumps(item, ensure_ascii=False)}{',' if j < len(value) - 1 else ''}" for j, item in enumerate(value)]
            lines.append(f"  ]{end}")
        elif key == "search_sets":
            lines.append(f"  {json.dumps(key)}: [")
            for j, s in enumerate(value):
                lines.append("    {")
                lines.append(f"      \"name\": {json.dumps(s['name'])},")
                for part in ("schools", "search", "best_match"):
                    items = s[part]
                    tail = "," if part != "best_match" else ""
                    if not items:
                        lines.append(f"      {json.dumps(part)}: []{tail}")
                        continue
                    lines.append(f"      {json.dumps(part)}: [")
                    lines += [f"        {json.dumps(x, ensure_ascii=False)}{',' if k < len(items) - 1 else ''}" for k, x in enumerate(items)]
                    lines.append(f"      ]{tail}")
                lines.append("    }" + ("," if j < len(value) - 1 else ""))
            lines.append(f"  ]{end}")
        else:
            lines.append(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}{end}")
    lines.append("}")
    text = "\n".join(lines) + "\n"
    assert json.loads(text) == json.loads(json.dumps(data))
    return text


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = render(build())
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("golden/cases.json is out of date: run python3 tools/make_golden.py and review the diff", file=sys.stderr)
            return 1
        print("golden/cases.json is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
