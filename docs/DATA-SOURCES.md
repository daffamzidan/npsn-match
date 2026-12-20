# Getting the school data

`sekolah-match` ships no school list. Build your own table from the official public sources below. Last checked: December 2026.

## Where the data is

### 1. Data Referensi Pendidikan (Kemendikdasmen): start here

<https://referensi.data.kemendikdasmen.go.id/>

The ministry's reference data. Every school, including madrasah, has its NPSN, official name, level, status, address and region.

- Browse: **Data Pendidikan** → *Pendidikan Dasar (DIKDAS)* or *Pendidikan Menengah (DIKMEN)* → provinsi → kab/kota → kecamatan → the list of schools.
- The search box takes a school name, an NPSN or a region.
- DIKMEN covers SMA, SMK, MA and MAK. DIKDAS covers SD, MI, SMP and MTs.

### 2. Sekolah Kita (Kemendikdasmen)

<https://sekolah.data.kemendikdasmen.go.id/>

The ministry's public school-profile site, with one page per school. Useful to check a single school.

### 3. EMIS (Kemenag), for madrasah

<https://emis.kemenag.go.id/>

Madrasah (MI, MTs, MA) are run under the Ministry of Religious Affairs. Data Referensi lists them too. EMIS is Kemenag's own source if you need to check one.

### 4. Kab/kota names: already included

The official provinsi and kab/kota list, from Kemendagri decree 300.2.2-2138/2025, ships with the library. You don't need to fetch it. `read_table` checks your `kab_kota` column against it. See `src/sekolah_match/data/SOURCE.md`.

## Turning it into the table

1. Make a CSV with the columns `npsn, nama, bentuk, status, kecamatan, kab_kota, provinsi`. Only `npsn` and `nama` are required.
2. Copy `nama` exactly as the source writes it, ALL CAPS included. Normalizing is the library's job, and `display_name` gives a readable copy.
3. Fill `kab_kota` whenever you can. Many official names leave the city out, and without `kab_kota` a query like "kenari 3 surabaya" cannot find "SMAS KRISTEN KENARI 3". Any common spelling works ("Kab. Malang", "KABUPATEN MALANG"). Write "Kota" or "Kabupaten" where a name is both, like Malang or Bandung.
4. Load it and fix whatever it reports:

   ```python
   from sekolah_match import read_table
   table = read_table("sekolah.csv")
   for problem in table.problems:
       print(problem)
   ```

You only need the levels your users attend. A platform for high-school students can start with DIKMEN (SMA, SMK, MA) and add SMP and MTs later.

## Rules for using the data

We are not lawyers. These are the rules we follow:

- **Get it yourself, for your own use.** The official compilation carries a copyright notice. Use it in your own product. Don't republish the full list without the publisher's permission. Link to the source instead.
- **Name your source and date** in your product, for example "Data sekolah: Kemendikdasmen, diambil Desember 2026".
- **Go easy on government servers.** If you automate anything, send one request at a time, wait a few seconds between them, run it outside office hours, and stop if you get errors.
- **Take school data only.** Leave out teacher, student and staff data, even where a page shows counts.
- **Keep it current.** Schools open, close, merge and get renamed. Refresh your table every semester.
