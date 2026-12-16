# Ask My Blog - Part 4, Step 3
# Create an embedding for every chunk, INSIDE the database
# The database calls OCI Generative AI (Cohere Embed 4) itself, via DBMS_VECTOR.UTL_TO_EMBEDDING - Python just runs the UPDATE in batches and reports progress.
# Safe to re-run: only chunks without an embedding are processed, so if it stops part-way (network blip, throttling) just run it again and it carries on
# Run from the root of the repo using the following command: python embed_chunks.py

import time
import oracledb
from db import get_connection
from genai_settings import EMBED_MODEL, embed_params

BATCH_SIZE = 25          # chunks per UPDATE (and per commit)
MIN_CHUNK_LENGTH = 50    # skip near-empty chunks, e.g. the tail of a code block
MAX_RETRIES = 5          # if OCI throttles us, back off and try again

COUNT_PENDING = """
select count(*)
from   post_chunks
where  embedding is null
and    chunk_length >= :min_len
"""

# The post title goes in front of each chunk before embedding. A chunk like
# "### Example 3: The 1st Monday of Every Month" means far more to the model
# when it knows it comes from a post about Oracle Integration iCal schedules.
EMBED_BATCH = """
update post_chunks pc
set    pc.embedding = dbms_vector.utl_to_embedding(
           to_clob((select p.title from posts p where p.id = pc.post_id))
           || chr(10) || chr(10) || pc.chunk_text,
           json(:params)
       )
where  (pc.post_id, pc.chunk_id) in (
           select post_id, chunk_id
           from   post_chunks
           where  embedding is null
           and    chunk_length >= :min_len
           order  by post_id, chunk_id
           fetch first :batch_size rows only
       )
"""

SUMMARY = """
select count(*),
       -- count(embedding) fails with ORA-22849: COUNT doesn't accept a VECTOR
       count(case when embedding is not null then 1 end),
       sum(case when embedding is not null
                then length(c.chunk_text) + length(p.title) + 2 end)
from   post_chunks c
join   posts p on p.id = c.post_id
"""

def main():
    params = embed_params()
    started = time.time()
    done = 0

    with get_connection() as connection:

        with connection.cursor() as cursor:
            cursor.execute(COUNT_PENDING, min_len=MIN_CHUNK_LENGTH)
            (pending,) = cursor.fetchone()
            print(f"{pending} chunks need an embedding ({EMBED_MODEL})\n")

            retries = 0

            while True:
                try:
                    cursor.execute(
                        EMBED_BATCH,
                        params=params,
                        min_len=MIN_CHUNK_LENGTH,
                        batch_size=BATCH_SIZE,
                    )

                except oracledb.DatabaseError as error:
                    # 429 = "too many requests": OCI is asking us to slow down
                    if "429" in str(error) and retries < MAX_RETRIES:
                        retries += 1
                        wait = 2 ** retries
                        print(f"  Throttled by OCI - waiting {wait}s and retrying...")
                        connection.rollback()
                        time.sleep(wait)

                        continue

                    raise

                updated = cursor.rowcount
                connection.commit()
                retries = 0

                if updated == 0:
                    break

                done += updated
                elapsed = time.time() - started
                print(f"  {done:>4} / {pending} embedded   ({elapsed:.0f}s)")

            cursor.execute(SUMMARY)
            total, embedded, characters = cursor.fetchone()

    print(f"\nDone in {time.time() - started:.0f} seconds")
    print(f"{embedded} of {total} chunks now have an embedding")
    print(f"Characters sent to OCI Generative AI: {characters or 0:,}")

if __name__ == "__main__":
    main()