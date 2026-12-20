# Recipes

Three common jobs, each with a runnable example in [`examples/`](../examples). The examples use only the standard library and the made-up test schools, so you can run them straight from a clone:

| Job | Example | Run it |
|---|---|---|
| 1. Clean a column of typed school names you already have | [`clean_column.py`](../examples/clean_column.py) | `python3 examples/clean_column.py tests/data/contoh-sekolah.csv examples/data/old-signups.csv --city-column kota` |
| 2. A search endpoint for autocomplete | [`server.py`](../examples/server.py) | `python3 examples/server.py tests/data/contoh-sekolah.csv` |
| 3. A sign-up form: provinsi → kab/kota → school | [`signup.html`](../examples/signup.html), served by `server.py` | open http://127.0.0.1:8000/ |

For your real data, swap `tests/data/contoh-sekolah.csv` for your copy of the school list (see [DATA-SOURCES.md](DATA-SOURCES.md)).

## 1. Clean a column you already have

**The problem.** Your users table has a free-text `sekolah` column: "SMAN 1 Contoh", "sma n. 1 contoh", "SMA Negeri 1 Contoh". One school is spelled five ways, so you can't count students per school or link them to anything.

**Step 1: export** the id, the typed name and, if you asked for it, the city:

```sql
-- PostgreSQL; any database that writes CSV works.
\copy (SELECT id, sekolah, kota FROM users WHERE sekolah <> '') TO 'export.csv' CSV HEADER
```

**Step 2: map** every row:

```bash
python3 examples/clean_column.py sekolah.csv export.csv --text-column sekolah --city-column kota --out mapped.csv
```

Every row comes out with a `status`:

| status | What it means | What to do |
|---|---|---|
| `matched` | Exactly one school fits. `npsn` is filled. | Write it back automatically. |
| `review` | Several schools fit, or the only match is in a different city. `kandidat` lists up to 3. | A person picks one. |
| `not_found` | Nothing fits. Often not a school name at all, or a school missing from your list. | A person checks, or leave it. |

On the example file:

```
15 rows: 10 matched, 4 review, 1 not_found
```

Rows go to `review` instead of guessing in cases like these:

- "sman 3" with city "malang": Kota Malang and Kabupaten Malang both have an SMA Negeri 3.
- "sma kenari kediri" with city "Surabaya": the school exists, but in Kediri. Maybe the student moved, or typed where they live.

The city helps most when the typed name is short. "SMAN 3" alone could be any of hundreds of schools; with "kota malang" it is one.

**Step 3: write back** the matched rows only:

```sql
-- Your export's columns first, then the six the script adds.
CREATE TEMP TABLE school_map (
    id bigint, sekolah text, kota text,
    status text, npsn text, nama_resmi text, kab_kota_kode text, kandidat text, catatan text
);
\copy school_map FROM 'mapped.csv' CSV HEADER
UPDATE users u SET npsn = m.npsn FROM school_map m WHERE u.id = m.id AND m.status = 'matched';
```

Keep the typed text in its own column. It's what a person needs to review a row later.

For a quick check without a city column, the command line does the same mapping:

```bash
python3 -m sekolah_match sekolah.csv --map < names.txt > mapped.csv
```

## 2. A search endpoint for autocomplete

**The problem.** You want a "type your school" box that suggests real schools as the user types, so you store an NPSN instead of free text.

`examples/server.py` serves:

```
GET /api/sekolah?q=smak kenari 3&kab_kota=35.78&provinsi=jatim&limit=10
→ {"results": [{"npsn": "99990005", "nama": "SMA Kristen Kenari 3",
                "kab_kota": "Kota Surabaya", "kab_kota_kode": "35.78", "provinsi": "Jawa Timur"}]}
```

- `q` shorter than 2 characters returns an empty list without searching.
- `kab_kota` and `provinsi` are optional. They take a code, a name or a nickname. An unknown value returns 400 with a message.
- `limit` is capped at 50.

The rules that matter in any framework:

1. **Build the index once, at startup.** For the full national list that takes 2–3 seconds and about 230 MB (see [Performance](../README.md#performance)). Never build it per request.
2. **Searching is safe from many threads at once.** The index doesn't change after it's built.
3. **Each process has its own copy.** With 4 web workers, that's 4 × 230 MB for the full list. If memory is tight, use fewer workers, or run search as one small separate service.
4. **New schools appear after a rebuild.** Restart the app, or rebuild the index on a schedule and swap it in. Assigning a new index to a variable is safe; requests already running keep the old one.
5. **Wait for a pause in typing** (about 150 ms) before calling the endpoint, and ignore answers to older keystrokes. `signup.html` shows both.

### In Django

```python
# schools/search.py
from functools import lru_cache

from sekolah_match import School, SchoolIndex


@lru_cache(maxsize=1)
def school_index() -> SchoolIndex:
    """Built on first use, then shared by every request in this process."""
    from .models import Sekolah  # your model holding the official list

    rows = Sekolah.objects.values_list("npsn", "nama", "kab_kota", "provinsi").iterator()
    return SchoolIndex(School(npsn=n, nama=m, kab_kota=k, provinsi=p) for n, m, k, p in rows)
```

```python
# schools/views.py
from django.http import JsonResponse

from .search import school_index


def search_schools(request):
    query = request.GET.get("q", "").strip()
    if len(query) < 2:
        return JsonResponse({"results": []})
    try:
        matches = school_index().search(query, limit=10, kab_kota=request.GET.get("kab_kota") or None)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    return JsonResponse(
        {"results": [{"npsn": m.school.npsn, "nama": m.school.display_name} for m in matches]}
    )
```

To pick up new schools without a restart, call `school_index.cache_clear()` after you import a new list.

### In FastAPI

```python
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from sekolah_match import SchoolIndex, load_csv

index: Optional[SchoolIndex] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global index
    index = SchoolIndex(load_csv("sekolah.csv"))  # once, at startup
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/api/sekolah")
def search_schools(q: str = "", kab_kota: Optional[str] = None, limit: int = 10):
    # A plain def, not async def: FastAPI runs it in a thread, so a slow
    # search never blocks the event loop.
    if len(q.strip()) < 2:
        return {"results": []}
    try:
        matches = index.search(q, limit=min(limit, 50), kab_kota=kab_kota)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"results": [{"npsn": m.school.npsn, "nama": m.school.display_name} for m in matches]}
```

These two snippets show the shape; adapt names to your app. The tested, runnable version is `examples/server.py`.

## 3. A sign-up form: provinsi → kab/kota → school

**The problem.** A single "school" text box gets you "SMAN 3" with no city. That could be hundreds of schools, so you can't tell which one the student means.

**The fix.** Ask for the place first. Inside one kab/kota, "SMAN 3" is one school, so short answers work and suggestions are better.

```bash
python3 examples/server.py tests/data/contoh-sekolah.csv
# open http://127.0.0.1:8000/  → Jawa Timur → Kota Malang → type "sman 3"
```

What the form does:

1. **Provinsi** dropdown from `GET /api/provinsi` (38 entries, official names).
2. **Kabupaten / kota** dropdown from `GET /api/kab-kota?provinsi=35`. "Kota Malang" and "Kabupaten Malang" are separate options, so the city is never ambiguous.
3. **Nama sekolah** suggests schools from `GET /api/sekolah?q=…&kab_kota=35.73`. Picking one stores its NPSN, and typing again clears the pick.
4. **"Sekolah saya tidak ada di daftar"** lets a student whose school is missing type it in. That record is saved with `npsn: null` and `perlu_dicek: true`, plus the kab/kota, so recipe 1 can map it later.

The backend receives:

```json
{"npsn": "99990011", "kab_kota_kode": "35.73"}
```

The demo shows this record on screen and sends nothing anywhere. In your app, save the NPSN, not the typed text. A school's name can change while its NPSN stays the same.

The region lists never change while the app runs, so the example lets browsers cache them for a day. They only change when Kemendagri issues a new decree (see [`tools/`](../tools/README.md)).

The page is plain HTML and JavaScript with no build step. Keyboard support: arrow keys move through suggestions, Enter picks, Escape closes the list.
