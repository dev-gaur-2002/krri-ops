"""Fill fields that problems are missing with the defaults from Backend-core's schema.

Problems inserted outside Backend-core's seed.ts can lack fields every seeded problem
has (judgingCriteria, constraints, exampleOutput...). The public problem route reads with
.lean(), which skips schema defaults, so a guest got `undefined` and the problem page
crashed into the error page. Only fields that are absent are set: a null or [] already
there is left alone. Dry run by default. Safe to re-run.

    python scripts/mongo_fill_problem_defaults.py            # prints what it would change
    python scripts/mongo_fill_problem_defaults.py --apply
"""
import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

OPS = Path(__file__).resolve().parent.parent

# Mirrors the defaults in Backend-core/src/db/models/Problem.ts; keep in step with it.
# Left out on purpose: isActive (filling it would switch on problems hidden by leaving it
# out) and createdAt (its default is "now", which would be a made-up date).
DEFAULTS = {
    "tags": [],
    "answerType": None,
    "expectedAnswer": None,
    "caseInsensitive": True,
    "checkerSlug": None,
    "judgingCriteria": [],
    "autoRejectPatterns": [],
    "constraints": [],
    "exampleOutput": None,
    "sortOrder": 0,
}


def main() -> None:
    p = argparse.ArgumentParser(description="Fill missing problem fields with their schema defaults.")
    p.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    apply = p.parse_args().apply

    load_dotenv(OPS / ".env")
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        sys.exit("MONGODB_URI must be set — copy .env.example to .env and fill it in.")

    changed = 0
    with MongoClient(uri) as client:
        problems = client.get_default_database("test").problems  # Mongoose's default, as in the backend
        for doc in problems.find({}, {"slug": 1, **{f: 1 for f in DEFAULTS}}).sort("number", 1):
            missing = {f: v for f, v in DEFAULTS.items() if f not in doc}
            if not missing:
                continue
            changed += 1
            print(f"{doc['slug']}: {', '.join(missing)}")
            if apply:
                # $exists: false on each field, so a value written since the read is kept.
                for f, v in missing.items():
                    problems.update_one({"_id": doc["_id"], f: {"$exists": False}}, {"$set": {f: v}})

    print(f"\n{changed} problem(s) {'filled' if apply else 'to fill'}.")
    if not apply and changed:
        print("Dry run — re-run with --apply to write.")


if __name__ == "__main__":
    main()
