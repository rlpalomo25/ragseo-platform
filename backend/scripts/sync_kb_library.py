"""Refresh Docs 114-KB / 114-KBH from Karen's KB Master Library sheet.

Live sheet (needs a Google credential that can read the sheet):
    python scripts/sync_kb_library.py --sheet-id 1Iay1jOUb1X4XbqnogrgyhJ3zMv-lPnJvdhs6o8HAYhc \
        --credentials /app/secrets/google-oauth-client.json

From an .xlsx export (File > Download > Microsoft Excel):
    python scripts/sync_kb_library.py --xlsx MasterShield_KB_Master_Library.xlsx

Writes into backend/doctrine (default). Commit the two files, rebuild, then
reingest doctrine (POST /api/ingest/reingest) so the agents pick them up.
"""

import argparse
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.kb_library import (
    fetch_sheet_values,
    load_xlsx_values,
    parse_rows,
    render_docs,
)

DEFAULT_SHEET_ID = "1Iay1jOUb1X4XbqnogrgyhJ3zMv-lPnJvdhs6o8HAYhc"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "doctrine"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--xlsx", help="Path to an .xlsx export of the sheet")
    source.add_argument("--sheet-id", nargs="?", const=DEFAULT_SHEET_ID, help="Google Sheet id (live)")
    parser.add_argument(
        "--credentials",
        default=os.environ.get("KB_SHEET_CREDENTIALS_FILE") or os.environ.get("GSC_CREDENTIALS_FILE", ""),
        help="Google service-account or OAuth client JSON (live mode)",
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Doctrine folder to write into")
    args = parser.parse_args()

    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    if args.xlsx:
        values = load_xlsx_values(args.xlsx)
        note = f"Snapshot from an .xlsx export ({Path(args.xlsx).name}), converted {stamp}."
    else:
        if not args.credentials:
            parser.error("--credentials (or KB_SHEET_CREDENTIALS_FILE) is required for --sheet-id")
        values = fetch_sheet_values(args.sheet_id, args.credentials)
        note = f"Pulled live from sheet {args.sheet_id} at {stamp}."

    rows = parse_rows(values)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in render_docs(rows, note).items():
        (out / name).write_text(text, encoding="utf-8")
        print(f"wrote {out / name} ({len(text):,} chars)")
    publishable = sum(1 for r in rows if r.publishable)
    print(f"{len(rows)} rows: {publishable} publishable, {len(rows) - publishable} held")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
