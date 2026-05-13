"""Pull notes/feedback from the Productboard API and write each page to disk as JSON.

Usage:
    export PRODUCTBOARD_API_KEY=...
    python pull_productboard_notes.py [--out-dir notes] [--page-limit 100]

Docs: https://developer.productboard.com/reference/getnotes
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

API_BASE = "https://api.productboard.com"
API_VERSION = "1"


def fetch_notes(api_key: str, out_dir: Path, page_limit: int) -> int:
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {api_key}",
            "X-Version": API_VERSION,
            "Accept": "application/json",
        }
    )

    out_dir.mkdir(parents=True, exist_ok=True)

    url = f"{API_BASE}/notes"
    params = {"pageLimit": page_limit}
    page = 0
    total = 0

    while True:
        resp = session.get(url, params=params, timeout=30)

        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", "5"))
            print(f"Rate limited; sleeping {retry_after}s", file=sys.stderr)
            time.sleep(retry_after)
            continue

        resp.raise_for_status()
        payload = resp.json()

        page_path = out_dir / f"notes_page_{page:04d}.json"
        page_path.write_text(json.dumps(payload, indent=2))

        count = len(payload.get("data", []))
        total += count
        print(f"wrote {page_path} ({count} notes)")

        next_link = payload.get("links", {}).get("next") or payload.get("pageCursor")
        if not next_link:
            break

        if isinstance(next_link, str) and next_link.startswith("http"):
            url = next_link
            params = None
        else:
            url = f"{API_BASE}/notes"
            params = {"pageLimit": page_limit, "pageCursor": next_link}

        page += 1

    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default="notes", type=Path)
    parser.add_argument("--page-limit", default=100, type=int)
    args = parser.parse_args()

    api_key = os.environ.get("PRODUCTBOARD_API_KEY")
    if not api_key:
        print("PRODUCTBOARD_API_KEY env var is required", file=sys.stderr)
        return 1

    total = fetch_notes(api_key, args.out_dir, args.page_limit)
    print(f"done: {total} notes across pages in {args.out_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
