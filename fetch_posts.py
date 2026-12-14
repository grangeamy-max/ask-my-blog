# Ask My Blog - Part 2, Step 3
# This script fetches every post from the wordpress.com REST API and saves the raw JSON
# Use the following command from the root of the repository to run: python fetch_posts.py

import json
from pathlib import Path
import requests

# --- Settings -------------------------------------------------------------

SITE = "amysimpsongrange.com"
API_URL = f"https://public-api.wordpress.com/wp/v2/sites/{SITE}/posts"

# Only request the fields that we actually use to keep the download as small as possible
FIELDS = "id,date,modified,link,title,content"

# 100 is the most that wordpress will return at once, so we have to page through the results to get everything
PER_PAGE = 100

OUTPUT_FILE = Path("data/raw_posts.json")


# --- Fetching -------------------------------------------------------------

def fetch_all_posts():
    # Ask wordpress for posts one page at a time until there are no pages left
    posts = []
    page = 1

    while True:

        print(f"Fetching page {page}...")

        response = requests.get(
            API_URL,
            params={"per_page": PER_PAGE, "page": page, "_fields": FIELDS},
            timeout=30,  # timeout in seconds, to avoid hanging forever if the server is slow or down
        )

        # wordpress answers 400 if you ask for a page past the end
        if response.status_code == 400:
            break

        # Any other error (404, 500, ...) should stop the script loudly
        response.raise_for_status()

        batch = response.json()

        if not batch:
            break

        posts.extend(batch)

        print(f"  got {len(batch)} posts (running total: {len(posts)})")

        # Use the total pages header to know when to stop, rather than relying on the 400 error
        total_pages = int(response.headers.get("X-WP-TotalPages", page))

        if page >= total_pages:
            break

        page += 1

    return posts


# --- Main -----------------------------------------------------------------

def main():
    posts = fetch_all_posts()

    OUTPUT_FILE.parent.mkdir(exist_ok=True)

    OUTPUT_FILE.write_text(
        json.dumps(posts, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Saved {len(posts)} posts to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
