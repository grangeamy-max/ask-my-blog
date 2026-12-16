
# Ask My Blog - Part 4, Step 4
# Search the blog by MEANING using AI Vector Search.

# 1. The database turns the question into an embedding (same model as the chunks)
# 2. VECTOR_DISTANCE finds the chunks whose embeddings are closest to it

# Run from the root of the repo using the following command: python search.py "How do I run an integration every weekday morning?"
# Or Run with no question, to run a set of demo questions: python search.py

import sys
from db import get_connection
from genai_settings import embed_params

TOP_K = 5  # how many chunks to return

DEMO_QUESTIONS = [
    "How do I run an integration every weekday morning?",
    "What's the difference between an implicit and an explicit cursor?",
    "What changed in the Oracle Integration release 26.07?",
    "How did you become an Oracle ACE?",
]

# Step 1: turn the question into an embedding
EMBED_QUESTION = "select dbms_vector.utl_to_embedding(:question, json(:params)) from dual"

# Step 2: find the closest chunks. COSINE distance compares the *direction* of two embeddings: 0 = identical meaning, bigger = less related.
SEARCH = """
select p.title,
       p.link,
       c.chunk_id,
       vector_distance(c.embedding, :question_vector, cosine) as distance,
       substr(c.chunk_text, 1, 160)                           as preview
from   post_chunks c
join   posts p on p.id = c.post_id
where  c.embedding is not null
order  by distance
fetch first :top_k rows only
"""

def search(cursor, question):

    cursor.execute(EMBED_QUESTION, question=question, params=embed_params())
    (question_vector,) = cursor.fetchone()

    cursor.execute(SEARCH, question_vector=question_vector, top_k=TOP_K)

    return cursor.fetchall()

def show(question, results):
    print(f'\nQ: "{question}"\n')

    for rank, (title, link, chunk_id, distance, preview) in enumerate(results, 1):

        similarity = (1 - distance) * 100
        preview = " ".join(preview.split())  # flatten new lines for display
        print(f"  {rank}. {title}  (chunk {chunk_id}, {similarity:.0f}% similar)")
        print(f"     {preview}...")
        print(f"     {link}\n")

def main():
    questions = [" ".join(sys.argv[1:])] if len(sys.argv) > 1 else DEMO_QUESTIONS

    with get_connection() as connection:
        with connection.cursor() as cursor:
            for question in questions:
                show(question, search(cursor, question))


if __name__ == "__main__":
    main()