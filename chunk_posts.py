# Ask My Blog - Part 4, Step 2
# Split every post into chunks INSIDE the database using VECTOR_CHUNKS

# Safe to re-run:
#  - posts that have changed since they were chunked get re-chunked
#  - posts that have never been chunked get chunked
#  - everything else is left alone (so its embeddings are kept)

# Run from the root of the repo using the following command: python chunk_posts.py

from db import get_connection
from genai_settings import EMBED_DIMENSIONS

# How big each chunk is, and how much neighbouring chunks overlap
# ~200 words is roughly a few paragraphs: big enough to carry an idea but small enough that a match points at the right part of the post.
CHUNK_MAX_WORDS = 200
CHUNK_OVERLAP_WORDS = 20

CREATE_TABLE = f"""
create table if not exists post_chunks (
    post_id       number          not null
                  references posts (id) on delete cascade,
    chunk_id      number          not null,      -- 1, 2, 3... within the post
    chunk_offset  number,                        -- where it starts in the post
    chunk_length  number,                        -- how long it is (characters)
    chunk_text    varchar2(4000)  not null,
    embedding     vector({EMBED_DIMENSIONS}, float32),   -- filled in Step 3
    created_at    timestamp       default systimestamp,
    primary key (post_id, chunk_id)
)
"""

# Posts that have been re-loaded (changed) since they were chunked
DELETE_STALE = """
delete from post_chunks pc
where exists (
    select 1 from posts p
    where p.id = pc.post_id
    and   p.loaded_at > pc.created_at
)
"""

# The star of the show: chunking in plain SQL.
# SPLIT BY RECURSIVELY tries blank lines first, then new lines, then sentences, then spaces - so chunks break at paragraph and section boundaries where it can
INSERT_CHUNKS = f"""
insert into post_chunks (post_id, chunk_id, chunk_offset, chunk_length, chunk_text)
select p.id,
       row_number() over (partition by p.id order by c.chunk_offset),
       c.chunk_offset,
       c.chunk_length,
       c.chunk_text
from   posts p,
       vector_chunks(
           p.content
           by words
           max {CHUNK_MAX_WORDS}
           overlap {CHUNK_OVERLAP_WORDS}
           split by recursively
           language american
           normalize all
       ) c
where  not exists (select 1 from post_chunks pc where pc.post_id = p.id)
"""

SUMMARY = """
select count(*),
       count(distinct post_id),
       round(avg(chunk_length)),
       min(chunk_length),
       max(chunk_length)
from post_chunks
"""

def main():

    with get_connection() as connection:

        with connection.cursor() as cursor:
            cursor.execute(CREATE_TABLE)
            print("Table POST_CHUNKS is ready")

            cursor.execute(DELETE_STALE)
            print(f"Removed {cursor.rowcount} chunks from posts that have changed")

            cursor.execute(INSERT_CHUNKS)
            print(f"Created {cursor.rowcount} new chunks "
                  f"(max {CHUNK_MAX_WORDS} words, {CHUNK_OVERLAP_WORDS}-word overlap)")
            connection.commit()

            cursor.execute(SUMMARY)
            chunks, posts, avg_len, min_len, max_len = cursor.fetchone()

    print(f"\nPOST_CHUNKS now holds {chunks} chunks from {posts} posts")
    print(f"Chunk length (characters): average {avg_len}, "
          f"shortest {min_len}, longest {max_len}")

if __name__ == "__main__":
    main()