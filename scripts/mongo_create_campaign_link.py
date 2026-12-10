"""Create a marketing share link (e.g. a Reddit post) and print the URL to post.

Writes a `share_links` row with `campaign` set: the same row a user's share makes, so
the site counts its visitors and signups for you (see Backend-core/src/db/models/ShareLink.ts).
Use one campaign name per post; several links may share a campaign. Give the page as a
full URL (paste it from the browser) or as a path on SITE_URL; the default is the landing page.

    python scripts/mongo_create_campaign_link.py reddit-launch-dec
    python scripts/mongo_create_campaign_link.py reddit-launch-dec --url https://krri.example/problem/two-sum
    python scripts/mongo_create_campaign_link.py reddit-launch-dec --path /problems

Read results in the DB:
    db.share_links.find({ campaign: 'reddit-launch-dec' })              # visitors, signups
    db.users.find({ 'acquisition.campaign': 'reddit-launch-dec' })      # who signed up
"""
import argparse
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from dotenv import load_dotenv
from pymongo import MongoClient

OPS = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser(description="Create a campaign share link.")
    p.add_argument("campaign", help="campaign name, e.g. reddit-launch-dec")
    page_arg = p.add_mutually_exclusive_group()
    page_arg.add_argument("--url", help="full URL of the page to share, e.g. https://krri.example/problems")
    page_arg.add_argument("--path", help="path of the page on SITE_URL, e.g. /problems (default /)")
    args = p.parse_args()

    campaign = args.campaign.strip()
    if not campaign:
        sys.exit("campaign must be non-empty")
    if campaign == "user_share":  # USER_SHARE_CAMPAIGN in ShareLink.ts: reserved for in-app shares
        sys.exit("'user_share' is reserved for links users share in the app — pick another name")

    load_dotenv(OPS / ".env")
    uri, site = os.environ.get("MONGODB_URI"), os.environ.get("SITE_URL")
    if not uri or not site:
        sys.exit("MONGODB_URI and SITE_URL must be set — copy .env.example to .env and fill them in.")

    if args.url:
        page = urlsplit(args.url.strip())
        if page.scheme not in ("http", "https") or not page.netloc:
            sys.exit("--url must be a full http(s) URL, e.g. https://krri.example/problems")
        # A URL copied from the wrong tab (localhost, a preview deploy) would be counted
        # in no database this script writes to.
        if page.netloc != urlsplit(site).netloc:
            sys.exit(f"--url is on {page.netloc}, but SITE_URL is {site}: share a page of that site")
    else:
        path = args.path or "/"
        if not path.startswith("/"):
            sys.exit("--path must start with /")
        page = urlsplit(urljoin(site, path))

    # Drop a ?s= already on the page (e.g. a pasted share link): this link gets its own code.
    query = [(k, v) for k, v in parse_qsl(page.query, keep_blank_values=True) if k != "s"]
    page_path = page.path or "/"
    code = secrets.token_hex(5)  # 10 hex chars: SHARE_CODE in ShareLink.ts

    with MongoClient(uri) as client:
        # "test" is Mongoose's default when the URI names no database — same DB the backend uses.
        client.get_default_database("test").share_links.insert_one({
            "_id": code,
            "path": urlunsplit(("", "", page_path, urlencode(query), "")),  # what the link opens
            "createdBy": None,
            "campaign": campaign,
            "visitors": 0,
            "signups": 0,
            "createdAt": datetime.now(timezone.utc),
        })

    print(urlunsplit((page.scheme, page.netloc, page_path, urlencode([*query, ("s", code)]), page.fragment)))


if __name__ == "__main__":
    main()
