# Raw-file hashes in MANIFEST.csv: what was wrong and what to check

For: Salma (Role 1, files and profiling). Branch: `fix-manifest-hashes` (built on `task-5`).

At the defense the instructor re-hashes 2 raw files and compares them with `data/raw/MANIFEST.csv`. Before this fix, that check could fail depending on which computer ran it.

## What was wrong

1. **`cities15000.zip`**: the sha256 in the manifest (`486de804…`) is the hash of `cities15000.txt` *inside* the zip, not of the zip file itself. The raw snapshot we store is the zip, so the hash must be of the zip (`df53bb7a…`).
2. **Line endings changed the hashes (the bigger problem).** Git on Windows (`core.autocrlf=true`) stores LF (`\n`) but writes CRLF (`\r\n`) to disk on checkout. A different byte on disk means a different sha256.
   - The 46 weather JSONs in `data/raw/weather/` were hashed from the Windows (CRLF) copies. They only matched on Windows machines with `autocrlf=true`; on Mac/Linux, or Windows with other settings, all 46 failed.
   - `wikipedia_arab_cities.html` was the opposite: hashed from the LF copy, so it failed on Windows.
   - So the result depended on the machine doing the check.

## What the fix does

- Adds `.gitattributes` so git never rewrites raw files (`data/raw/** -text`, `*.zip binary`, `*.gz binary`).
- Restores `data/raw` from git so files on disk are byte-for-byte what git stores.
- Recomputes the sha256 of every manifest row from those bytes. 47 rows changed (the zip and the 46 weather files). The data did not change, only the hashes.
- Result: 49 of 49 rows match, on any OS, after a fresh clone.

## What you need to check

1. **Pull the branch and refresh your raw files once** (old Windows copies keep CRLF until you do this):
   ```
   git fetch
   git switch fix-manifest-hashes
   git rm -r --cached -q data/raw
   git reset -q HEAD -- data/raw
   git checkout -- data/raw
   ```
   If files still look modified, delete `data/raw/weather/` and run `git checkout -- data/raw`.
2. **Verify every hash yourself** (from the repo root):
   ```python
   import csv, hashlib, pathlib
   bad = 0
   for r in csv.DictReader(open("data/raw/MANIFEST.csv", encoding="utf-8-sig")):
       p = pathlib.Path("data/raw") / r["file"]
       if hashlib.sha256(p.read_bytes()).hexdigest() != r["sha256"].strip():
           bad += 1
           print("MISMATCH", r["file"])
   print("mismatches:", bad)   # expected: 0
   ```
3. **Confirm the zip is the real snapshot**: is `data/raw/cities15000.zip` exactly the file you downloaded from https://download.geonames.org/export/dump/cities15000.zip? If you have a different copy, tell the team before this is merged.
4. **Fill in `retrieved_at_utc` for the first 3 rows** (`cities15000.zip`, `wikipedia_arab_cities.html`, `openmeteo_cairo_2025.json`), currently empty, with the real download time in UTC (`YYYY-MM-DDTHH:MM:SSZ`). For reference: the zip was first committed at 2026-11-21 06:57Z and the file inside it is dated 03:42 (no time zone).
5. **From now on, hash files exactly as git stores them**: hash the file bytes after a checkout with `.gitattributes` in place. Never hash an extracted copy or a file you opened and re-saved.
6. **Recommended:** make `src/profiling.py` (currently empty) recompute and check these hashes, so the pipeline itself proves "raw is sacred" instead of relying on notebooks.
