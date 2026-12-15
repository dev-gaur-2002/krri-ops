"""One-off: give a number to every problem that has none.

Some problems were inserted outside Backend-core's seed.ts without `number`, so
their link previews read "Challenge #undefined" and their cards show a bare "#".
This numbers them after the highest number in use (active problems or not), in
sortOrder then insertion order.
Dry run by default. Safe to re-run: numbered problems are left as they are.

    python scripts/mongo_number_problems.py            # prints what it would change
    python scripts/mongo_number_problems.py --apply
"""
import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

OPS = Path(__file__).resolve().parent.parent
UNNUMBERED = {"number": {"$not": {"$type": "number"}}}  # missing or null


def main() -> None:
    p = argparse.ArgumentParser(description="Number the problems that have no number.")
    p.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    apply = p.parse_args().apply

    load_dotenv(OPS / ".env")
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        sys.exit("MONGODB_URI must be set — copy .env.example to .env and fill it in.")

    with MongoClient(uri) as client:
        problems = client.get_default_database("test").problems  # Mongoose's default, as in the backend
        top = problems.find_one({"number": {"$type": "number"}}, sort=[("number", -1)])
        n = top["number"] if top else 0
        missing = list(problems.find(UNNUMBERED, {"slug": 1, "isActive": 1}).sort([("sortOrder", 1), ("_id", 1)]))
        print(f"highest number in use: {n}")
        for doc in missing:
            n += 1
            print(f"#{n}  {doc['slug']}{'' if doc.get('isActive') else '  (inactive)'}")
            if apply:
                problems.update_one({"_id": doc["_id"], **UNNUMBERED}, {"$set": {"number": n}})

    print(f"\n{len(missing)} problem(s) {'numbered' if apply else 'to number'}.")
    if not apply and missing:
        print("Dry run — re-run with --apply to write.")


if __name__ == "__main__":
    main()
