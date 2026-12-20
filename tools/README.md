# Rebuilding the region table

Only needed when Kemendagri publishes a new region-code decree.

1. Download the decree's Lampiran PDF from <https://peraturan.bpk.go.id/> into a folder of its own.
2. Extract the text. On macOS (PDFKit, nothing to install):

   ```bash
   swift tools/pdftext.swift path/to/lampiran.pdf 1 99999 > lampiran.txt
   ```

   Other tools (e.g. `pdftotext`) lay the text out differently. The script only needs the section C headings and the kecamatan codes, so they usually work too. Check the output.
3. Build the CSVs. The script stops and lists problems if the counts or codes don't check out:

   ```bash
   python3 tools/extract_regions.py lampiran.txt /tmp/regions
   ```

4. Update the expected totals in `extract_regions.py` and `tests/test_regions.py` to match the new decree's recap.
5. Copy the CSVs into `src/sekolah_match/data/` and update `data/SOURCE.md` (decree number, file hash, date).
6. Run the tests.
