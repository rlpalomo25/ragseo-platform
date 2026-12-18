# Runbook: make one article

This is the v1 path from this week's data to an approved article you can paste into WordPress.
Start with MasterShield.

## Before the first run (dev box)

1. `git pull origin main`
2. Rebuild and restart everything: `docker compose up -d --build`
   (migrations run on their own). This also starts the new `celery-analysis-worker`, which runs analysis
   and full-plan generation. Without it, **Run analysis** and **Generate full plan** stay queued forever.
3. In `.env`, check that `ANTHROPIC_API_KEY` is set. Optional: `LLM_MODEL` (default `claude-sonnet-5-5`). If `.env` pins `LLM_MODEL` or `CHAT_MODEL` to an older model, change it to `claude-sonnet-5-5` or delete the line.
4. Load the refreshed doctrine. As admin, call `POST /api/ingest/reingest`, or wait for the hourly reconcile.
   Doctrine now comes from `backend/doctrine/` in this repo (see `DOCTRINE_SYNC.md`), not from the parent folder.

## Make an article

1. Market data arrives automatically: GSC/GA4 sync daily via Celery beat, SERP reads the
   Drive folder, DataForSEO pulls on demand from its report page. Manual file import was
   removed from the dashboard (2026-12-18); there is no upload step.
2. **Analysis** (`/analysis`): click **Run analysis** and wait for the run to finish (it can take up to an hour;
   a second click while it runs is refused).
3. Open the run. Check **Intel Pack**, **Router Decision** and **Strategic Directives**. If a stage says
   *partial* or *fallback*, the AI call failed. Click **Run analysis** again; do not approve a fallback.
4. **Execution Plans**: pick the MasterShield plan. If it shows a Page Map warning, fix only that
   keyword's Page Map row, then tick the confirmation.
5. Click **Approve skeleton**.
6. Click **Generate full plan**. It runs in the background (a few minutes); you can leave the page.
   If it shows errors, read them, then click **Generate full plan** again.
7. Read the full plan, then click **Approve full plan**.
8. Click **Start writer draft**. This opens the job.
9. Wait for the Writer, then the Auditor. If the Auditor fails the draft, the Writer revises it on its own.
   When the job says **awaiting approval**, read the article and click **Approve**.
10. Click **Export Markdown** and paste the result into WordPress.

## If something fails

| What you see | What to do |
|---|---|
| Stage says *fallback* or *partial* | Anthropic was down or overloaded. Run the analysis again later. |
| "Skeleton is a deterministic fallback placeholder" | Same as above. A fallback skeleton can't become a full plan. |
| Full plan "unavailable" or "rejected" | Click **Generate full plan** again. If it keeps failing, copy the error message and send it to whoever maintains the app. |
| Job **failed** | On the job page, click **Retry**. |
| Import errors on `/exports` | The file isn't a supported export. Re-export it from the source tool. |
