# Doctrine sync

`backend/doctrine/` is the single doctrine source for dev and prod (both compose files mount it at `/app/doctrine`).

**Last sync:** Dec 9, 2026, from the "RAGSEO 2.0 - Shared Drive Source Manifest" (Nov 17, 2026, Drive ID `1be8eqqihrrAF5ZQUVkhwgg82x6yDfZ00`).
- 73 manifest docs were pulled by their Drive file ID. Doc 113 came from v9.1 (`1aUwGBe709InS9SOMIm3JbTvm_7n5MMKh`, Nov 25), which is newer than the manifest's ID.
- 43 docs changed, 22 were already identical, and 6 were added: 106, 152, 329, 361, 361-KG and 361-MMGG.
- The MasterShield refresh instructions are saved as `Doc 361-MS_...` because `Doc 361_ Refresh Page (Workflow)` already uses number 361.
- Docs that aren't in the manifest (for example 112, 120, 123 and 124) were left as they were.

To re-sync, replace the file that has the same doc number with the current Drive copy, then commit. The hourly reconcile, or `POST /api/ingest/reingest`, loads changed files into the database. A doc edited in the app (`content_overridden`) is never overwritten by the reconcile.

## KB Master Library (fact source of truth, Dec 9, 2026)

Karen's Google Sheet `MasterShield_KB_Master_Library` (id `1Iay1jOUb1X4XbqnogrgyhJ3zMv-lPnJvdhs6o8HAYhc`) is the source of truth for MasterShield facts. Its **Master Consolidated** tab is converted into two docs here:

- `Doc 114-KB_ ... (Publishable Facts).md`: rows with visibility "Internal + Dealer" and an approved Review Status. The Writer may use only these, and the Auditor checks against them.
- `Doc 114-KBH_ ... (Not Cleared for Publication).md`: every other row (Internal Only, needs review, retired). Only the Auditor loads it, to flag those claims.

Doc 114 is still loaded for its usage rules (trademarks, attribution, locks). For Klean Gutter and MMGG it is still the fact source, because the KB covers MasterShield only.

To refresh after Karen edits the sheet:

```
# live (needs a Google credential with read access to the sheet)
python backend/scripts/sync_kb_library.py --sheet-id --credentials secrets/<google-client>.json
# or from File > Download > .xlsx
python backend/scripts/sync_kb_library.py --xlsx MasterShield_KB_Master_Library.xlsx
```

Commit the two files, rebuild, then run `POST /api/ingest/reingest`.

## Doc 210 (restored Dec 9, 2026)

`Doc 210_ Revenue Intelligence & Prioritization Engine.md` was restored from the Drive "Old System Archive" (file `1Pp0GRz4kqnDCu9fl0Op2sjslETxWJR86`, v4.0, last edited Dec 3, 2026). The Analyst and Intel Pack load it again. One embedded base64 chart image was removed: it took up 349k of the file's 355k characters and has no text value for the agents.
