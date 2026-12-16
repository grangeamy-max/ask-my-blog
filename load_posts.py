# Ask My Blog - Part 3, Step 4
# Create the POSTS table (if it doesn't exist) and load the cleaned posts into it
# Safe to run as many times as you like: new posts are added, changed posts are updated, and unchanged posts are left alone
# Run from the root of the repo (after clean_posts.py) using the following command: python load_posts.py


import json
from datetime import datetime
from pathlib import Path
import oracledb
from db import get_connection

INPUT_FILE = Path("data/posts.jsonl")

CREATE_TABLE = """
create table if not exists posts (
    id            number          primary key,   -- Wordpress's post ID
    title         varchar2(500)   not null,
    link          varchar2(1000)  not null,
    published_at  timestamp,
    modified_at   timestamp,
    word_count    number,
    content       clob,
    loaded_at     timestamp       default systimestamp
)
"""

# MERGE = "insert it if it's new, update it if it's changed"
MERGE_POST = """
merge into posts p
using (
    select :id           as id,
           :title        as title,
           :link         as link,
           :published_at as published_at,
           :modified_at  as modified_at,
           :word_count   as word_count,
           :content      as content
    from dual
) s
on (p.id = s.id)
when matched then update set
    p.title        = s.title,
    p.link         = s.link,
    p.published_at = s.published_at,
    p.modified_at  = s.modified_at,
    p.word_count   = s.word_count,
    p.content      = s.content,
    p.loaded_at    = systimestamp
    where p.modified_at <> s.modified_at    -- only touch posts that changed
when not matched then insert
    (id, title, link, published_at, modified_at, word_count, content)
    values
    (s.id, s.title, s.link, s.published_at, s.modified_at, s.word_count, s.content)
"""

def read_posts():
    # read data/posts.jsonl and shape each post to match the MERGE above
    rows = []

    with INPUT_FILE.open(encoding="utf-8") as f:

        for line in f:

            post = json.loads(line)
            rows.append({
                "id": post["id"],
                "title": post["title"],
                "link": post["link"],
                "published_at": datetime.fromisoformat(post["date"]),
                "modified_at": datetime.fromisoformat(post["modified"]),
                "word_count": post["word_count"],
                "content": post["text"],
            })

    return rows

def main():

    rows = read_posts()
    print(f"Read {len(rows)} posts from {INPUT_FILE}")

    with get_connection() as connection:

        with connection.cursor() as cursor:
            cursor.execute(CREATE_TABLE)
            print("Table POSTS is ready")

            # Tell the driver the content is a CLOB, so long posts aren't truncated
            cursor.setinputsizes(content=oracledb.DB_TYPE_CLOB)

            # executemany sends all the posts in one round trip rather than 69
            cursor.executemany(MERGE_POST, rows)
            changed = cursor.rowcount
            connection.commit()

            cursor.execute("select count(*) from posts")
            (total,) = cursor.fetchone()

    print(f"Inserted or updated {changed} posts")
    print(f"POSTS table now holds {total} posts")

if __name__ == "__main__":
    main()