"""Speed and memory at full scale, on made-up schools.

Indonesia has roughly 280k schools and madrasah. This builds 300k fake ones
with realistic name shapes (SD NEGERI 12 <DESA>, SMAS KRISTEN <NAMA> 2,
MTS AL <KATA>, ...) spread over the real 514 kab/kota, then measures:
index build time, memory, and search latency for common kinds of query.

    python3 tools/benchmark.py            # 300,000 schools
    python3 tools/benchmark.py 50000      # smaller

No real school names are used. Village-like words are random syllables.
"""

from __future__ import annotations

import gc
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sekolah_match import School, SchoolIndex, kab_kota_list  # noqa: E402

SYLLABLES = (
    "ka ki ku ke ko ba bi bu be bo ma mi mu me mo sa si su se so ta ti tu te to "
    "na ni nu ne no ra ri ru re ro la li lu le lo ja ji ju ga gi gu pa pi pu "
    "da di du wa wi ng an ang ung ing ar ur er"
).split()
FOUNDATIONS = [
    "MUHAMMADIYAH", "ISLAM", "KRISTEN", "KATOLIK", "PGRI", "AL", "NURUL", "DARUL",
    "BINA", "TUNAS", "HARAPAN", "PELITA", "TERPADU", "PLUS", "INSAN", "CENDEKIA",
]
# Rough shares of school types (Dapodik + Kemenag, 2020s).
MIX = [
    ("SD NEGERI {n} {desa}", 0.40),
    ("SDN {n} {desa}", 0.08),
    ("SD {f} {desa}", 0.05),
    ("SDS {f} {word} {n}", 0.02),
    ("SMP NEGERI {n} {kab}", 0.08),
    ("SMPS {f} {word}", 0.05),
    ("SMA NEGERI {n} {kab}", 0.03),
    ("SMAS {f} {word} {n}", 0.02),
    ("SMK NEGERI {n} {kab}", 0.02),
    ("SMKS {f} {word}", 0.03),
    ("MIS {f} {word} {desa}", 0.08),
    ("MTSS {f} {word}", 0.06),
    ("MTSN {n} {kab}", 0.01),
    ("MAS {f} {word}", 0.03),
    ("SLB {f} {desa}", 0.01),
    ("PKBM {word} {desa}", 0.03),
]


def fake_word(rng: random.Random, syllables: int) -> str:
    return "".join(rng.choice(SYLLABLES) for _ in range(syllables)).upper()


def make_schools(count: int, seed: int = 2026) -> list:
    rng = random.Random(seed)
    places = kab_kota_list()
    desa = [fake_word(rng, rng.choice((2, 3, 3, 4))) for _ in range(80_000)]
    words = [fake_word(rng, rng.choice((2, 3))) for _ in range(5_000)]
    templates = [t for t, _ in MIX]
    weights = [w for _, w in MIX]
    schools = []
    for i in range(count):
        place = rng.choice(places)
        template = rng.choices(templates, weights)[0]
        name = template.format(
            n=rng.choice(range(1, 40)) if rng.random() < 0.9 else rng.choice(range(40, 400)),
            desa=rng.choice(desa),
            kab=place.short_name.upper(),
            f=rng.choice(FOUNDATIONS),
            word=rng.choice(words),
        )
        schools.append(
            School(
                npsn=f"{10_000_000 + i}",
                nama=name,
                kab_kota=place.nama,
                provinsi=place.provinsi.nama,
            )
        )
    return schools


def timed(index: SchoolIndex, queries: list, **kwargs) -> dict:
    times, hits = [], 0
    for query in queries:
        start = time.perf_counter()
        results = index.search(query, **kwargs)
        times.append((time.perf_counter() - start) * 1000)
        hits += bool(results)
    times.sort()
    return {
        "n": len(times),
        "p50": statistics.median(times),
        "p95": times[int(len(times) * 0.95) - 1],
        "max": times[-1],
        "hit": hits / len(times),
    }


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 300_000
    rng = random.Random(7)
    schools = make_schools(count)

    # Time without tracemalloc: tracing slows allocation down several times.
    gc.collect()
    start = time.perf_counter()
    index = SchoolIndex(schools)
    build = time.perf_counter() - start
    start = time.perf_counter()
    index.search("sd negeri 1 kaxxkixx")  # the first typo search builds the typo index
    first_typo = time.perf_counter() - start

    # Memory: a second build, traced.
    gc.collect()
    tracemalloc.start()
    traced = SchoolIndex(schools)
    current, _peak = tracemalloc.get_traced_memory()
    traced.search("sd negeri 1 kaxxkixx")
    with_typo, _peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del traced
    gc.collect()

    sample = rng.sample(schools, 500)

    def cut_last_word(name: str) -> str:
        # Someone still typing: the last letter-word is cut short.
        words = name.split()
        if words[-1].isalpha() and len(words[-1]) >= 4:
            return " ".join(words[:-1] + [words[-1][:2]])
        return " ".join(words[:-1] + [words[-1]])


    def typo(word: str) -> str:
        i = rng.randrange(1, len(word) - 1)
        return word[:i] + word[i + 1 :]

    groups = {
        "exact name": [s.nama for s in sample],
        "short form (sdn 12 desa)": [
            s.nama.replace("SD NEGERI", "SDN").replace("SMP NEGERI", "SMPN").lower() for s in sample
        ],
        "typing (last word cut)": [cut_last_word(s.nama) for s in sample],
        "name + city": [f"{s.nama} {index.kab_kota_of(s).short_name}" for s in sample if index.kab_kota_of(s)],
        "one typo": [
            " ".join(typo(w) if len(w) >= 6 and w.isalpha() and i == len(s.nama.split()) - 1 else w
                     for i, w in enumerate(s.nama.split()))
            for s in sample
        ],
        "broad (sd negeri 1 + 2 letters)": [f"sd negeri 1 {rng.choice(SYLLABLES)}" for _ in range(500)],
        "no match": [f"sma {fake_word(rng, 4)} {fake_word(rng, 3)}" for _ in range(500)],
    }

    print(f"schools:        {count:,}")
    print(f"index build:    {build:.1f} s")
    print(f"index memory:   {current / 1e6:.0f} MB (Python objects, tracemalloc)")
    print(f"first typo search: {first_typo:.1f} s (builds the typo index once)")
    print(f"memory with typo index: {with_typo / 1e6:.0f} MB")
    print()
    print(f"{'query kind':34} {'p50 ms':>8} {'p95 ms':>8} {'max ms':>8} {'found':>6}")
    for name, queries in groups.items():
        r = timed(index, queries)
        print(f"{name:34} {r['p50']:8.2f} {r['p95']:8.2f} {r['max']:8.2f} {r['hit']:6.0%}")
    filtered = timed(index, [s.nama for s in sample], kab_kota="Kota Bandung")
    print(f"{'exact name, kab_kota filter':34} {filtered['p50']:8.2f} {filtered['p95']:8.2f} {filtered['max']:8.2f}")


if __name__ == "__main__":
    main()
