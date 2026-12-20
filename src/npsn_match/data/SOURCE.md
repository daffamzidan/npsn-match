# Region data source

`provinsi.csv` and `kab_kota.csv` come from:

**Keputusan Menteri Dalam Negeri Nomor 300.2.2-2138 Tahun 2025** tentang Pemberian dan Pemutakhiran Kode, Data Wilayah Administrasi Pemerintahan, dan Pulau. We used its Lampiran, section C (one heading per kab/kota). The codes were taken from the first kecamatan code under each heading.

- File: `Lampiran-Kepmen 300.2.2-2138 Tahun 2025.pdf`, 4,413 pages, from the BPK regulation database: <https://peraturan.bpk.go.id/Details/322942>
- SHA-256: `ac13b5a57358fcec0503429bb06b2d6b4e5572f65fd0162979b87a79863b1de6`
- Extracted: 2026-12-20, with `tools/pdftext.swift` and `tools/extract_regions.py`.

The amending decree, Nomor 300.2.2-2430 Tahun 2025, changes island data between Aceh and Sumatera Utara. It changes no kab/kota name or code.

## Checks

The extraction script stops unless all of these hold:
- 38 provinsi, 514 kab/kota: 416 kabupaten and 98 kota. These are the totals in the decree's own recap (section A).
- Every code is unique, and every kab/kota code starts with its provinsi code.
- Kota codes are 71 and above, kabupaten codes below 71.

## Edits

Names are as written in the decree, with two exceptions. The decree abbreviates two headings, and the extraction script writes them in full:
- 53.02 "Kab Timor Tengah Selatan" became "Kabupaten Timor Tengah Selatan"
- 95.02 "Kab Pegunungan Bintang" became "Kabupaten Pegunungan Bintang"

Spellings like "Fak Fak", "Toli-Toli", "Bau Bau" and "Kep. Siau Tagulandang Biaro" are the decree's. The lookup also accepts "Fakfak", "Tolitoli", "Baubau" and "Kepulauan".

## Copyright

A ministerial decree is a regulation. Under UU 28/2014 tentang Hak Cipta, Pasal 42, regulations are not protected by copyright. That is why this table can be shipped with the code, unlike the school list.

The nicknames in `regions.py` (jakbar, jogja, solo, ...) are this project's own work, under the project's MIT licence.
