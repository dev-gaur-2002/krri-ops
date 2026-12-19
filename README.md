# krri-ops

One-off ops scripts for Cloudinary, Supabase, Mixpanel and analytics. One script per task in `scripts/`, prefixed by service (`cloudinary_…`, `supabase_…`), each runnable on its own.

## Setup

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # then fill in the credentials
```

## Scripts

| Script | What it does |
| --- | --- |
| `scripts/cloudinary_upload_model_images.py` | Uploads `models/<slug>.<ext>` to Cloudinary as public id `models/<slug>`. Re-runnable. |
| `scripts/mongo_fix_share_links.py` | One-off, before deploying one-link-per-user shares: merges duplicate in-app share links (sums visitors/signups, repoints users) and backfills `campaign: user_share`. Dry run unless `--apply`. |
| `scripts/mongo_number_problems.py` | Gives a `number` to problems inserted without one (previews read "Challenge #undefined"), continuing after the highest in use. Run 2026-12-15: numbered 24–29. Dry run unless `--apply`. |
| `scripts/mongo_fill_problem_defaults.py` | Sets fields a problem is missing to Backend-core's schema defaults (hand-inserted problems lacked `judgingCriteria` etc., which crashed their page for guests). Run 2026-12-19: filled 17. Dry run unless `--apply`. |
| `scripts/mongo_growth_report.py` | Read-only growth funnel for the Monday review: signups in the last `--days` (default 30) and how many played, cleared, came back in week 2 or came via a share link; weekly active players; visitors/signups per campaign. |
| `scripts/mongo_create_campaign_link.py` | Creates a marketing share link (`share_links` row with `campaign`) for a page given by `--url` (pasted from the browser) or `--path` (default: landing page), and prints the URL to post, e.g. for Reddit. Visitors (people, once per browser) and signups are counted on that row. |

```
.venv/bin/python scripts/cloudinary_upload_model_images.py
.venv/bin/python scripts/mongo_create_campaign_link.py reddit-launch-dec [--url https://<site>/problems | --path /problems]
.venv/bin/python scripts/mongo_fix_share_links.py [--apply]
.venv/bin/python scripts/mongo_number_problems.py [--apply]
.venv/bin/python scripts/mongo_fill_problem_defaults.py [--apply]
.venv/bin/python scripts/mongo_growth_report.py [--days 7]
```
