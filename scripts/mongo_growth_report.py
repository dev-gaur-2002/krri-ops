"""Growth funnel from MongoDB, for the Monday review and the plan's "Today" column.

Read-only. Signups in the last --days (default 30), then how many of them played,
cleared a challenge, came back in their second week and came through a share link;
weekly active players; visitors and signups per share-link campaign.
Site visitors aren't in Mongo: read those from Vercel Analytics or Mixpanel.

    python scripts/mongo_growth_report.py [--days 30]
"""
import argparse
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

OPS = Path(__file__).resolve().parent.parent
PASS = 0.7  # DEFAULT_CONFIG.qualityGate in Backend-core/src/scoring/engine.ts
DAY = timedelta(days=1)


def pct(n: int, d: int) -> str:
    return f"{n} ({n / d:.0%})" if d else str(n)


def main() -> None:
    p = argparse.ArgumentParser(description="Print the growth funnel from MongoDB.")
    p.add_argument("--days", type=int, default=30, help="signup window in days (default 30)")
    days = p.parse_args().days

    load_dotenv(OPS / ".env")
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        sys.exit("MONGODB_URI must be set — copy .env.example to .env and fill it in.")

    now = datetime.now(timezone.utc)
    since = now - days * DAY
    with MongoClient(uri, tz_aware=True) as client:
        db = client.get_default_database("test")  # Mongoose's default, as in the backend
        users = list(db.users.find({"createdAt": {"$gte": since}}, {"createdAt": 1, "acquisition": 1}))
        # ponytail: the window's submissions held in memory; aggregate in Mongo past ~100k rows.
        subs: dict[str, list] = {}
        for s in db.submissions.find({"userId": {"$in": [u["_id"] for u in users]}}, {"userId": 1, "quality": 1, "createdAt": 1}):
            subs.setdefault(s["userId"], []).append(s)
        weekly = len(db.submissions.distinct("userId", {"createdAt": {"$gte": now - 7 * DAY}}))
        total_users = db.users.estimated_document_count()
        campaigns = list(db.share_links.aggregate([
            {"$group": {"_id": "$campaign", "links": {"$sum": 1}, "visitors": {"$sum": "$visitors"}, "signups": {"$sum": "$signups"}}},
            {"$sort": {"signups": -1, "visitors": -1}},
        ]))

    def played_within(u, start, end) -> bool:
        return any(u["createdAt"] + start <= s["createdAt"] < u["createdAt"] + end for s in subs.get(u["_id"], []))

    n = len(users)
    played = sum(1 for u in users if u["_id"] in subs)
    day1 = sum(1 for u in users if played_within(u, 0 * DAY, DAY))
    cleared = sum(1 for u in users if any((s.get("quality") or 0) >= PASS for s in subs.get(u["_id"], [])))
    cohort = [u for u in users if u["createdAt"] <= now - 14 * DAY]  # only those whose week 2 is over
    back = sum(1 for u in cohort if played_within(u, 7 * DAY, 14 * DAY))
    shared = Counter((u.get("acquisition") or {}).get("campaign") for u in users if (u.get("acquisition") or {}).get("share"))

    print(f"Signups, last {days} days (since {since:%Y-%m-%d}): {n}   (all time: {total_users})")
    print(f"  played within 24 hours:  {pct(day1, n)}")
    print(f"  played at all:           {pct(played, n)}")
    print(f"  cleared a challenge:     {pct(cleared, n)}")
    print(f"  came back in week 2:     {pct(back, len(cohort))} of {len(cohort)} signed up 14+ days ago")
    print(f"  came via a share link:   {pct(sum(shared.values()), n)}  {dict(shared) or ''}")
    print(f"Weekly active players (submitted in the last 7 days): {weekly}")
    print("\nShare links by campaign, all time: links / visitors / signups")
    for c in campaigns:
        print(f"  {c['_id'] or '(none)':<28} {c['links']:>5} {c['visitors']:>9} {c['signups']:>8}")


if __name__ == "__main__":
    main()
