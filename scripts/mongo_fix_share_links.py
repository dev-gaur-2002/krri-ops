"""One-off cleanup to run before deploying "one share link per user per post".

Older builds made a new share_links row on every share click and left campaign null,
so the backend's unique index (one 'user_share' link per user per page) can't be built
on that data. This:
  1. merges duplicate in-app links for the same (user, page) into the oldest one:
     visitors and signups are summed onto it, users who signed up through a duplicate
     are pointed at the kept code, and the duplicates are deleted;
  2. sets campaign 'user_share' on in-app links that still have campaign null
     (campaign links always had a name, so every null row is an in-app share),
     and on users.acquisition of people who signed up through one.
Dry run by default. Safe to re-run: clean data is left as it is.

    python scripts/mongo_fix_share_links.py            # prints what it would change
    python scripts/mongo_fix_share_links.py --apply
"""
import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

OPS = Path(__file__).resolve().parent.parent
USER_SHARE = "user_share"  # USER_SHARE_CAMPAIGN in Backend-core/src/db/models/ShareLink.ts


def main() -> None:
    p = argparse.ArgumentParser(description="Merge duplicate in-app share links and backfill campaign.")
    p.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    apply = p.parse_args().apply

    load_dotenv(OPS / ".env")
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        sys.exit("MONGODB_URI must be set — copy .env.example to .env and fill it in.")

    with MongoClient(uri) as client:
        db = client.get_default_database("test")  # Mongoose's default, as in the backend
        in_app = {"campaign": {"$in": [USER_SHARE, None]}}
        groups = list(db.share_links.aggregate([
            {"$match": in_app},
            {"$sort": {"createdAt": 1, "_id": 1}},
            {"$group": {
                "_id": {"path": "$path", "createdBy": "$createdBy"},
                "codes": {"$push": "$_id"},
                "visitors": {"$sum": "$visitors"},
                "signups": {"$sum": "$signups"},
            }},
            {"$match": {"codes.1": {"$exists": True}}},
        ]))
        nulls = db.share_links.count_documents({"campaign": None})

        for g in groups:
            keep, dupes = g["codes"][0], g["codes"][1:]
            who = g["_id"].get("createdBy") or "guests"
            print(f"merge {len(dupes)} into {keep}  {who} {g['_id']['path']}  "
                  f"(visitors {g['visitors']}, signups {g['signups']})")
            if apply:
                db.share_links.update_one(
                    {"_id": keep},
                    {"$set": {"visitors": g["visitors"], "signups": g["signups"], "campaign": USER_SHARE}},
                )
                db.users.update_many({"acquisition.share": {"$in": dupes}}, {"$set": {"acquisition.share": keep}})
                db.share_links.delete_many({"_id": {"$in": dupes}})
        # Signed up through an old null-campaign link, so acquisition.campaign was never set.
        no_campaign = {"acquisition.share": {"$exists": True}, "acquisition.campaign": None}
        codes = db.share_links.distinct("_id", {"_id": {"$in": db.users.distinct("acquisition.share", no_campaign)}, **in_app})
        users_fix = {**no_campaign, "acquisition.share": {"$in": codes}}
        users = db.users.count_documents(users_fix)
        if apply:
            db.share_links.update_many({"campaign": None}, {"$set": {"campaign": USER_SHARE}})
            db.users.update_many(users_fix, {"$set": {"acquisition.campaign": USER_SHARE}})

    print(f"\n{len(groups)} duplicate group(s) {'merged' if apply else 'to merge'}; "
          f"{nulls} row(s) with campaign null and {users} user(s) without acquisition.campaign "
          f"{'fixed' if apply else 'to fix'}.")
    if not apply and (groups or nulls or users):
        print("Dry run — re-run with --apply to write.")


if __name__ == "__main__":
    main()
