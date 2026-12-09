# Doctrine sync

`backend/doctrine/` is the single doctrine source for dev and prod (both compose files mount it at `/app/doctrine`).

**Last sync:** Dec 9, 2026, from the "RAGSEO 2.0 - Shared Drive Source Manifest" (Nov 17, 2026, Drive ID `1be8eqqihrrAF5ZQUVkhwgg82x6yDfZ00`).
- 73 manifest docs were pulled by their Drive file ID. Doc 113 came from v9.1 (`1aUwGBe709InS9SOMIm3JbTvm_7n5MMKh`, Nov 25), which is newer than the manifest's ID.
- 43 docs changed, 22 were already identical, and 6 were added: 106, 152, 329, 361, 361-KG and 361-MMGG.
- The MasterShield refresh instructions are saved as `Doc 361-MS_...` because `Doc 361_ Refresh Page (Workflow)` already uses number 361.
- Docs that aren't in the manifest (for example 112, 120, 123 and 124) were left as they were.

To re-sync, replace the file that has the same doc number with the current Drive copy, then commit. The hourly reconcile, or `POST /api/ingest/reingest`, loads changed files into the database. A doc edited in the app (`content_overridden`) is never overwritten by the reconcile.
