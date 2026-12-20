# Golden cases: for ports to other languages

[`cases.json`](cases.json) lists inputs and the exact answers this library gives. A port to JavaScript, Go, PHP or any other language passes when it gives the same answers. That way a school typed on your website matches the same NPSN as in your Python data pipeline.

The Python code in [`src/sekolah_match`](../src/sekolah_match) is the reference. When the file and your port disagree, read the Python code.

## What a port needs

- `golden/cases.json`, these cases.
- `src/sekolah_match/data/kab_kota.csv` and `provinsi.csv`, the official region list. Copy them as they are.
- The word lists at the top of `normalize.py` (aliases, phrases, level words) and the nicknames in `regions.py`.

## The file

Every section is a list of cases. Fields that are missing mean "not given".

| Section | Call | Compare with |
|---|---|---|
| `normalize` | `normalize_school_name(input)` | `expected` (string) |
| `display_name` | `to_display_name(input)` | `expected` (string) |
| `within_one_edit` | `within_one_edit(a, b)` | `expected` (true/false) |
| `permits_typo` | `permits_typo(input)` | `expected` (true/false) |
| `has_name_word` | `has_name_word(input)` | `expected` (true/false) |
| `kab_kota` | `find_kab_kota(input, provinsi)` and `resolve_kab_kota(input, provinsi)` | `find`: every matching code, in code order. `resolve`: the one code, or null when unknown or ambiguous |
| `provinsi` | `resolve_provinsi(input)` | `expected`: the code, or null |
| `search_sets` | see below | |

### search_sets

Each set has its own list of `schools`. Build one index per set, adding the schools **in the order listed**. A field that is missing (`kab_kota`, `provinsi`, …) is an empty string.

`search` cases call `search(query, kab_kota, provinsi, limit)`. `limit` is 20 when not given, and `kab_kota` may be a string or a list. Compare with:

- `expected`: the results in order, each as `[npsn, rank]`.
- `error: true`: the filter names an unknown place. Your port must refuse it (throw, or return an error), not return an empty list.

`best_match` cases call `best_match(query, kab_kota, provinsi)`. `expected` is the NPSN, or null when the answer is not clear.

**Ranks:**

| Rank | Meaning |
|---|---|
| 3 | Same name after normalizing |
| 2 | Every query word is a whole word of the name or its kab/kota |
| 1 | The same, but the last query word is only the start of a word (someone still typing) |
| 0 | One word is one typo away. Only tried when nothing else matches |

**Order:** rank, highest first. Ties go by the normalized name, compared character by character (Unicode code points), and then by the order the schools were added. "sma kristen kenari 2 surabaya" comes before "sma kristen kenari 3".

## Things that are easy to get wrong

- **Unicode.** Python's `lower()`, `isalpha()` and its regular expressions treat "é" as a letter. In JavaScript use the `u` flag and `\p{L}`; in Go use `unicode.IsLetter`. "SMA Santo André" must normalize to `sma santo andré`.
- **Vague queries.** "SMAN 1" and "MA Negeri 2" return nothing, even when a school fits: without a place, they fit hundreds of schools. With a `kab_kota` or `provinsi` filter, the same query is allowed.
- **Numbers are never prefixes.** "SMAN 3" must not find "SMA Negeri 31".
- **Typos only as a fallback.** "SMAN 1 Bandung" finds BANDUNG only, never also its typo neighbour BANDING.
- **City words.** "Kota", "Kab", "Kep." and words like "Mas" in "Gunung Mas" are handled specially. See `place_words` in `matcher.py`.

## A minimal test loop

```js
// JavaScript example: load the file and check one section.
import cases from "./cases.json" with { type: "json" };
import { normalizeSchoolName } from "./your-port.js";

for (const { input, expected } of cases.normalize) {
  const got = normalizeSchoolName(input);
  if (got !== expected) console.error(`normalize(${JSON.stringify(input)}): got ${got}, want ${expected}`);
}
```

Do the same for every section. The Python version of this loop is [`tests/test_golden.py`](../tests/test_golden.py).

## Updating

The file's `version` says which release it matches. When a new release changes an answer, `cases.json` changes in that commit, so its diff is the list of behaviour changes your port has to follow.

To change the cases (Python side):

```bash
python3 tools/make_golden.py          # rewrite cases.json from the current code
git diff golden/cases.json            # check every changed answer is intended
python3 tools/make_golden.py --check  # exit 1 if the file is out of date
```

All school names in the file are made up. City and province names are real places.
