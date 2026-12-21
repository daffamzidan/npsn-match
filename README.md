# npsn-match

Match the many ways people write an Indonesian school name to one school and its **NPSN**.

```
"SMAN 1 Contoh", "SMA N. 1 Contoh", "sma negeri 1 contoh"  ->  99990001  SMA Negeri 1 Contoh
"smak kenari 3 surabaya"                                   ->  99990005  SMA Kristen Kenari 3 (Kota Surabaya)
"SMAN 1 Contho"  (typo)                                    ->  99990001  SMA Negeri 1 Contoh
```

Any platform that asks students for their school ends up with duplicates: one school typed five different ways. This library fixes that at the source. It matches what people type to the official school list, so every student points at the same NPSN.

- Pure Python, no dependencies, Python 3.9+.
- **Includes the official provinsi and kab/kota list**: 38 provinsi and 514 kab/kota with Kemendagri codes. Use it to clean city spellings, fill dropdowns, and narrow searches to one place.
- **Ships no school data.** You load your own copy of the public school list (see [Getting the data](#getting-the-data)).
- All examples and tests use made-up schools.

## Quick start

```python
from npsn_match import SchoolIndex, load_csv

index = SchoolIndex(load_csv("sekolah.csv"))

for match in index.search("smak kenari 3 surabaya"):
    print(match.school.npsn, match.school.display_name, match.rank)

school = index.best_match("SMAN 1 Contoh")   # one clear answer, or None

# Only schools in one place: code, name, or nickname
index.search("sman 3", kab_kota="Kota Malang")
index.search("kenari", provinsi="jatim")
```

From the command line:

```bash
python -m npsn_match sekolah.csv "sman 1 contoh"
```

Map a whole column of free-text names to NPSN (one name per line in, CSV out; NPSN is left empty when the answer is not clear):

```bash
python -m npsn_match sekolah.csv --map < names.txt > mapped.csv
```

Install with `pip install npsn-match`, or copy `src/npsn_match` into your project. It has no dependencies.

## Recipes

Step-by-step guides with runnable examples, in [docs/recipes.md](https://github.com/daffamzidan/npsn-match/blob/main/docs/recipes.md):

1. **Clean a column you already have.** Map old free-text school names to NPSN. Clear rows are written back; unclear rows go to a person with up to 3 candidates.
2. **A search endpoint for autocomplete.** JSON API with kab/kota and provinsi filters, plus Django and FastAPI versions.
3. **A sign-up form.** Provinsi → kab/kota → school, storing the NPSN instead of typed text.

```bash
python3 examples/server.py tests/data/contoh-sekolah.csv   # then open http://127.0.0.1:8000/
```

## Provinsi and kab/kota

The official list from the Kemendagri region-code decree ships with the library. It needs no setup and no school data.

```python
from npsn_match import find_kab_kota, kab_kota_list, provinces, resolve_kab_kota, resolve_provinsi

resolve_kab_kota("KAB. BANDUNG")             # KabKota(kode='32.04', nama='Kabupaten Bandung', ...)
resolve_kab_kota("Kota Adm. Jakarta Pusat")  # 31.71
resolve_kab_kota("jakbar")                   # 31.73 Kota Administrasi Jakarta Barat
resolve_kab_kota("Surbaya")                  # 35.78 Kota Surabaya (one typo forgiven)
resolve_kab_kota("Malang")                   # None: it could be Kota or Kabupaten Malang
find_kab_kota("Malang")                      # [Kabupaten Malang, Kota Malang]

resolve_provinsi("Prov. D.K.I. Jakarta")     # 31
resolve_provinsi("jatim")                    # 35 Jawa Timur

provinces()                                  # 38 provinsi, for the first dropdown
kab_kota_list("Jawa Timur")                  # its kab/kota, for the second
```

What this is for:
- **Clean your data.** Map "Kab Malang", "KAB. MALANG" and "Kabupaten Malang" to one code (35.07). `read_table` warns about kab_kota values it can't place, and suggests the fix when it's one typo away.
- **Build sign-up forms.** Provinsi → Kab/Kota → Sekolah dropdowns.
- **Narrow a search.** `index.search(query, kab_kota=..., provinsi=...)`.

From the command line:

```bash
python -m npsn_match.wilayah "KAB. BANDUNG"
python -m npsn_match.wilayah --list --provinsi DIY
python -m npsn_match sekolah.csv "sman 3" --kab-kota "Kota Malang"
```

The source, checks and the two edits we made are in [`src/npsn_match/data/SOURCE.md`](https://github.com/daffamzidan/npsn-match/blob/main/src/npsn_match/data/SOURCE.md). [`tools/`](https://github.com/daffamzidan/npsn-match/blob/main/tools/README.md) rebuilds the table when a new decree comes out.

## The school table

A CSV with one row per school:

| Column | Required | Example |
|---|---|---|
| `npsn` | yes | `99990005` |
| `nama` | yes | `SMAS KRISTEN KENARI 3` (keep the official spelling) |
| `bentuk` | | `SMA` |
| `status` | | `Swasta` |
| `kecamatan` | | `Kecamatan Contoh` |
| `kab_kota` | | `Kota Surabaya` |
| `provinsi` | | `Jawa Timur` |

Fill `kab_kota` if you can. Most official names leave the city out ("SMAS KRISTEN KENARI 3"), and `kab_kota` is what lets "kenari 3 surabaya" still find it.

Your columns can have other names. Map them:

```python
load_csv("data.csv", columns={"nama": "nama_sekolah", "kab_kota": "kabupaten"})
```

Comma, semicolon (Excel in Indonesian) and tab separated files all work. `load_csv` stops on unusable rows and names the line. `read_table` collects the problems so you can fix them in one go. A repeated NPSN keeps the first row and warns.

See [`tests/data/contoh-sekolah.csv`](https://github.com/daffamzidan/npsn-match/blob/main/tests/data/contoh-sekolah.csv) for a small made-up example.

## How it works

**1. Normalize.** The query and every school name go through the same steps:

| Step | Before | After |
|---|---|---|
| lowercase, split letters from digits, drop punctuation | `SMAN1 Contoh.` | `sman 1 contoh` |
| expand short forms | `sman`, `smpn`, `mtsn`, `sdn` | `sma negeri`, `smp negeri`, ... |
| `N` / `S` after a level | `sma n 1` | `sma negeri 1` |
| drop "swasta", and the S in SMAS/SMPS/MTsS | `smas kenari` | `sma kenari` |
| long forms | `sekolah menengah atas` | `sma` |
| brand forms | `smak`, `smait` | `sma k`, `sma it` |
| old names | `smu`, `sltp` | `sma`, `smp` |

**2. Match.** Every query word must be found, in any order:
- as a word of the school name. "k" also accepts "kristen", "katolik" and "kr";
- or as a word of the school's kab/kota, so "surabaya" finds a school in "Kota Surabaya";
- or, for the last word only, as the start of a name or city word. "band" finds "bandung" while someone is still typing. This includes words that look like a level: "smp negeri 2 ma" is someone typing "Magelang".

Numbers must match exactly, so "SMAN 1" never finds "SMAN 11". Common city nicknames work too: "jakbar" means Jakarta Barat, "jogja" means Yogyakarta and "solo" means Surakarta.

**3. Rank.**

| Rank | Meaning |
|---|---|
| 3 | the same name after normalizing |
| 2 | every word found whole |
| 1 | the last word was a prefix |
| 0 | found with one typo (see below) |

**4. Typos, only as a fallback.** When nothing matches, one word of 5+ letters may be one edit away. An edit is a missing, extra or wrong letter, or two neighbouring letters swapped: "Contho" finds "Contoh". Numbers and levels never get typo tolerance, so a typo can't turn SMA 1 into SMA 2. The lookup indexes every word under its one-letter deletions, so it doesn't scan the whole list.

**Vague queries return nothing.** "SMAN 1" alone fits thousands of schools, so a query needs at least one word beyond level, status and number. With a `kab_kota` or `provinsi` filter, "SMAN 1" is fine: it means one or two schools in that place.

## Performance

Measured on 300,000 made-up schools (about the size of Indonesia's full school list), on an Apple M2 laptop with Python 3.12:

| | |
|---|---|
| Build the index | 2.6 s, once at startup |
| Memory | about 230 MB |
| Exact or short-form name ("sdn 12 ...") | 0.04 ms typical, under 3 ms worst |
| Name + city | 0.03 ms typical |
| One typo | 0.1 ms typical (the first typo search builds a typo index: 0.2 s, once) |
| Still typing (last word cut short) | 4.5 ms typical, 10 ms for 95% |
| Very broad ("sd negeri 1 ka") | 9 ms typical, 25 ms for 95% |
| With a `kab_kota` filter | 1 ms typical |

Search starts from the rarest words of the query, then checks the rest school by school. Common words like "sd" and "negeri" never slow it down. Build the index once when your app starts and reuse it for every request.

Run it yourself:

```bash
python3 tools/benchmark.py            # 300,000 schools
python3 tools/benchmark.py 50000      # quicker
```

## Getting the data

This repository ships no school list. The official list is published by the government, and you should get it from the source. That way you have the latest version and use it under the publisher's terms.

[`docs/DATA-SOURCES.md`](https://github.com/daffamzidan/npsn-match/blob/main/docs/DATA-SOURCES.md) lists the official public sources and how to turn them into the table above.

## Use it responsibly

- School data is public. Student data is not. Keep what students typed on your own servers, and never publish who goes to which school.
- Don't republish the official school list unless the publisher allows it. Link to the source instead.
- Be gentle with government websites. Don't hammer them with automated requests.

## Limits

- At most one typo per query, and only in words of 5+ letters.
- A city word in the query is matched against your own `kab_kota` column. Schools with an empty `kab_kota` can only be found by the words in their name.
- The region list is as of Kemendagri decree 300.2.2-2138/2025. New kab/kota need a table update (see `tools/`).
- `best_match` returns `None` when two schools fit equally well, e.g. "SMAN 3 Malang" in both Kota and Kabupaten Malang. Let a person choose in that case.

## Porting to another language

[`golden/cases.json`](https://github.com/daffamzidan/npsn-match/blob/main/golden/cases.json) holds about 200 inputs with the exact answers this library gives: normalizing, display names, kab/kota lookups and search results with their order. A port to JavaScript, Go or PHP passes when it gives the same answers, so a name typed in your web form matches the same NPSN as in your Python pipeline. See [golden/README.md](https://github.com/daffamzidan/npsn-match/blob/main/golden/README.md).

## Run the tests

```bash
python -m unittest discover -s tests -t .
```

## License

[MIT](https://github.com/daffamzidan/npsn-match/blob/main/LICENSE).
