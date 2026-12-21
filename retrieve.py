# Ask My Blog - Part 5, Step 2
# Find the best chunks for a question, in two stages:

#  1. FIND   - vector search in the database: the 20 closest chunks (fast, a bit rough around the edges)
#  2. RERANK - Cohere Rerank on OCI Generative AI reads the question and each of those 20 chunks side by side, and picks the best 5 (slower but sharper)

# Reranking runs from Python because the database's UTL_TO_RERANK can't call OCI Generative AI (see Step 1)
# Run from the root of the repo to compare the two stages side by side using the following command: python retrieve.py "How do I run an integration every weekday morning?"

import sys
import oci
from db import get_connection
from genai_client import COMPARTMENT_OCID, get_genai_client
from genai_settings import RERANK_MODEL, embed_params

CANDIDATES = 20   # how many chunks vector search hands to the reranker
TOP_N = 5         # how many the reranker keeps
MAX_PER_POST = 2  # Part 7: no single post can take more than this many of the TOP_N places

# Part 7: "latest" questions. When the reranker scores several chunks as near-equal
# (within LATEST_MARGIN of the best score), the newest post goes first.
LATEST_WORDS = ("latest", "newest", "most recent", "recent", "current release", "new release")
LATEST_MARGIN = 0.05

EMBED_QUESTION = "select dbms_vector.utl_to_embedding(:question, json(:params)) from dual"

FIND_CANDIDATES = """
select c.post_id,
       c.chunk_id,
       p.title,
       p.link,
       p.published_at,
       c.chunk_text,
       vector_distance(c.embedding, :question_vector, cosine) as distance
from   post_chunks c
join   posts p on p.id = c.post_id
where  c.embedding is not null
order  by distance
fetch first :candidates rows only
"""

def find_candidates(cursor, question, candidates=CANDIDATES):
    # Stage 1: the database's vector search, exactly as in Part 4
    cursor.execute(EMBED_QUESTION, question=question, params=embed_params())
    (question_vector,) = cursor.fetchone()

    cursor.execute(FIND_CANDIDATES, question_vector=question_vector, candidates=candidates)
    results = []
    for rank, (post_id, chunk_id, title, link, published, text, distance) in enumerate(cursor, 1):
        results.append({
            "post_id": post_id,
            "chunk_id": chunk_id,
            "title": title,
            "link": link,
            "published": published,   # Part 7: so the answer knows how old each source is
            "text": str(text),
            "vector_rank": rank,
            "similarity": 1 - distance,
        })
    return results


def rerank(question, candidates, top_n=TOP_N, client=None):
    # Stage 2: Cohere Rerank picks the best few from the candidates
    client = client or get_genai_client()
    api = oci.generative_ai_inference.models

    # Same as the embeddings: the title goes in front, for context
    documents = [f"{c['title']}\n\n{c['text']}" for c in candidates]

    response = client.rerank_text(api.RerankTextDetails(
        input=question,
        documents=documents,
        top_n=top_n,
        compartment_id=COMPARTMENT_OCID,
        serving_mode=api.OnDemandServingMode(model_id=RERANK_MODEL),
    ))

    best = []
    for doc in response.data.document_ranks:
        chunk = dict(candidates[doc.index])
        chunk["rerank_score"] = doc.relevance_score
        best.append(chunk)
    return best


def share_places(ranked, top_n=TOP_N, max_per_post=MAX_PER_POST):
    # Part 7: take the best chunks in reranked order, but at most max_per_post from any one post - so one post can't crowd out all the others
    chosen, per_post = [], {}
    for chunk in ranked:
        if per_post.get(chunk["post_id"], 0) < max_per_post:
            chosen.append(chunk)
            per_post[chunk["post_id"]] = per_post.get(chunk["post_id"], 0) + 1
        if len(chosen) == top_n:
            break
    return chosen


def is_latest_question(question):
    # A simple check: does the question ask for the latest/newest of something?
    q = question.lower()
    return any(word in q for word in LATEST_WORDS)


def newest_first(ranked, margin=LATEST_MARGIN):
    # Among the chunks the reranker scored as near-equal to the best one,put the most recently published first. Everything else keeps its order
    best = ranked[0]["rerank_score"]
    close = [c for c in ranked if c["rerank_score"] >= best - margin]
    rest = [c for c in ranked if c["rerank_score"] < best - margin]
    close.sort(key=lambda c: (c["published"], c["rerank_score"]), reverse=True)
    return close + rest


def select_chunks(question, candidates):
    # Rerank ALL the candidates, put the newest first for 'latest' questions, then share the top places between posts
    ranked = rerank(question, candidates, top_n=len(candidates))
    if is_latest_question(question):
        ranked = newest_first(ranked)
    return share_places(ranked)


def retrieve(cursor, question):
    # Find, then select. This is what the answering script uses
    return select_chunks(question, find_candidates(cursor, question))

def preview(text, length=110):
    return " ".join(text.split())[:length] + "..."

def main():
    question = " ".join(sys.argv[1:]) or "How do I run an integration every weekday morning?"

    with get_connection() as connection:
        with connection.cursor() as cursor:
            candidates = find_candidates(cursor, question)

    best = select_chunks(question, candidates)

    print(f'\nQ: "{question}"\n')
    print(f"BEFORE - vector search, top {TOP_N} of {len(candidates)}:\n")
    for c in candidates[:TOP_N]:
        print(f"  {c['vector_rank']:>2}. {c['title']}  (chunk {c['chunk_id']}, "
              f"{c['similarity'] * 100:.0f}% similar)")
        print(f"      {preview(c['text'])}")

    print(f"\nAFTER - reranked by {RERANK_MODEL}:\n")
    for rank, c in enumerate(best, 1):
        print(f"  {rank}. {c['title']}  (chunk {c['chunk_id']}, score {c['rerank_score']:.2f}, "
              f"was #{c['vector_rank']})")
        print(f"      {preview(c['text'])}")
    print()

if __name__ == "__main__":
    main()