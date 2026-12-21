# Ask My Blog - Part 7, Step 1
# Score the whole pipeline against a set of questions with known right answers

# For each question in eval_questions.json it checks three things:
#  1. FOUND     - did vector search find the right post in its top 20? At what rank?
#  2. KEPT      - did the reranker keep the right post in its top 5?
#  3. ANSWERED  - did the answer cite the right post (or, for questions the blog can't answer, did it correctly refuse)?

# Every run is saved to data/eval/, so a change can be compared with the run before it

# Run on the server, from the root of the repo:
#    python evaluate.py --titles                 # list every post title (to write questions)
#    python evaluate.py --label baseline         # score the pipeline

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from answer import REFUSAL, build_prompt, cited_sources, generate
from genai_settings import CHAT_MODEL
from db import get_connection
from retrieve import find_candidates, select_chunks

QUESTIONS_FILE = Path("eval_questions.json")

# Part 8: short names for the chat models available on demand in London
MODELS = {
    "command-a": "cohere.command-a-03-2025",
    "llama-3.3": "meta.llama-3.3-70b-instruct",
    "llama-4-scout": "meta.llama-4-scout-17b-16e-instruct",
}
RESULTS_DIR = Path("data/eval")

def matches(expect, title, link):
    # True if this post is the expected one (a word or phrase from its title or link)
    expect = expect.lower()
    return expect in title.lower() or expect in link.lower()

def first_rank(chunks, expect):
    # The position of the first chunk from the expected post, or None
    for rank, c in enumerate(chunks, 1):
        if matches(expect, c["title"], c["link"]):
            return rank
    return None

def score(cursor, item, model=CHAT_MODEL):
    question, expect = item["question"], item.get("expect")
    started = time.time()

    candidates = find_candidates(cursor, question)
    # Exactly the same steps as retrieve(), so we score what the app does
    best = select_chunks(question, candidates)
    prompt = build_prompt(question, best)
    writing_started = time.time()
    answer = generate(cursor, prompt, model=model)
    writing_seconds = time.time() - writing_started
    refused = answer.strip().startswith(REFUSAL)
    cited = cited_sources(answer, best)

    if expect is None:
        # A question the blog can't answer: the right result is a refusal
        result = {"found": None, "kept": None, "correct": refused}
    else:
        found = first_rank(candidates, expect)
        kept = first_rank(best, expect)
        cited_right = any(matches(expect, title, link) for link, title in cited.items())
        result = {"found": found, "kept": kept, "correct": cited_right and not refused}

    return {
        **item,
        **result,
        "refused": refused,
        "answer": answer,
        "cited": list(cited.values()),
        "seconds": round(time.time() - started, 1),
        "model": model,
        "writing_seconds": round(writing_seconds, 1),   # just the chat model's part
        "chars_sent": len(prompt),
        "chars_received": len(answer),
    }

def show(r):
    mark = "PASS" if r["correct"] else "FAIL"
    if r.get("expect") is None:
        detail = "refused" if r["refused"] else "answered (should have refused)"
    else:
        found = f"#{r['found']}" if r["found"] else "not in top 20"
        kept = f"#{r['kept']}" if r["kept"] else "dropped"
        outcome = "refused" if r["refused"] else ("cited it" if r["correct"] else "didn't cite it")
        detail = f"vector {found} | rerank {kept} | {outcome}"
    print(f"  {mark}  {r['question'][:60]:<60}  {detail}")

def list_titles(cursor):
    cursor.execute("select title, link from posts order by published_at desc")
    for title, link in cursor:
        print(f"  {title}\n      {link}")

def main():
    parser = argparse.ArgumentParser(description="Score Ask My Blog")
    parser.add_argument("--label", default="run", help="a name for this run, e.g. baseline")
    parser.add_argument("--titles", action="store_true", help="list every post title and exit")
    parser.add_argument("--model", default="command-a", choices=MODELS,
                        help="which chat model writes the answers (Part 8)")
    args = parser.parse_args()
    model = MODELS[args.model]

    with get_connection() as connection:
        with connection.cursor() as cursor:
            if args.titles:
                list_titles(cursor)
                return

            questions = json.loads(QUESTIONS_FILE.read_text())
            print(f"\nScoring {len(questions)} questions ({args.label}, {model})...\n")
            results = []
            for item in questions:
                r = score(cursor, item, model=model)
                show(r)
                results.append(r)

    answerable = [r for r in results if r.get("expect") is not None]
    unanswerable = [r for r in results if r.get("expect") is None]
    passed = sum(r["correct"] for r in results)

    print(f"\n  Overall:           {passed}/{len(results)} passed")
    if answerable:
        print(f"  Found (top 20):    {sum(bool(r['found']) for r in answerable)}/{len(answerable)}")
        print(f"  Kept (top 5):      {sum(bool(r['kept']) for r in answerable)}/{len(answerable)}")
        print(f"  Answered right:    {sum(r['correct'] for r in answerable)}/{len(answerable)}")
    if unanswerable:
        print(f"  Refused correctly: {sum(r['correct'] for r in unanswerable)}/{len(unanswerable)}")

    # Part 8: speed and size, for comparing models
    writing = [r["writing_seconds"] for r in results]
    print(f"\n  Writing time:      average {sum(writing) / len(writing):.1f}s, "
          f"slowest {max(writing):.1f}s")
    print(f"  Characters:        {sum(r['chars_sent'] for r in results):,} sent, "
          f"{sum(r['chars_received'] for r in results):,} received")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    path = RESULTS_DIR / f"{stamp}-{args.label}.json"
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\n  Full results saved to {path}\n")

if __name__ == "__main__":
    main()