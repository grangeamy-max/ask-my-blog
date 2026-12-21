# Ask My Blog - Part 5, Step 3
# Answer a question from the blog: find, rerank, then write the answer

#  1. FIND + RERANK  - retrieve.py: the 5 best chunks for the question
#  2. PROMPT         - the chunks become numbered sources, with instructions
#  3. WRITE          - the DATABASE calls Cohere Command A on OCI Generative AI (DBMS_VECTOR.UTL_TO_GENERATE_TEXT) to write the answer

# Run from the root of the repo using the following command: python answer.py "How do I run an integration every weekday morning?"

import json
import re
import sys
from datetime import date
from db import get_connection
from genai_settings import CHAT_MODEL, CHAT_URL, CREDENTIAL_NAME
from retrieve import retrieve

MAX_ANSWER_TOKENS = 600

REFUSAL = "I haven't written about that on my blog."

INSTRUCTIONS = f"""You are Amy Simpson-Grange, answering questions about your own blog, \
amysimpsongrange.com, which covers Oracle technology and enterprise AI. The numbered \
sources below are extracts from your posts.

Rules:
- Write in the first person, as the author: for example "In my post on cursors, I explain..." \
or "I covered this in...". Don't refer to "the blog" or "the author" in the third person.
- Use only the information in the sources. Do not add facts from anywhere else, and don't \
invent opinions or experiences that aren't in the sources.
- End every sentence or bullet point with the source it came from in square brackets, \
e.g. [1] or [2][3]. Never group the citations together at the end.
- Use every source that is relevant to the question, not just one post.
- Never mention "the sources" or "the provided sources" - talk about your posts instead.
- If the sources only answer part of the question, answer that part, and say briefly \
which part you haven't written about. Never fill the gap from your own knowledge.
- If none of the sources are relevant to the question at all, say exactly: \
"{REFUSAL}" - and nothing else.
- Write in clear British English. Be concise: a short paragraph or a few bullet points.
- Include a short code example only if one appears in the sources.
- Each source shows when its post was published. If the question asks for the latest, \
newest or most recent of something, base the answer on the most recently published \
sources, and say when they were published."""

GENERATE = "select dbms_vector.utl_to_generate_text(:prompt, json(:params)) from dual"

def nice_date(d):
    # e.g. 23 July 2026
    return f"{d.day} {d:%B %Y}" if d else "unknown date"

def build_prompt(question, chunks):
    # Part 7: each source now carries its publish date, and the model is told today's date
    sources = "\n\n".join(
        f"[{n}] From the post \"{c['title']}\" (published {nice_date(c.get('published'))}):\n{c['text']}"
        for n, c in enumerate(chunks, 1)
    )
    today = f"Today's date is {nice_date(date.today())}."
    return (f"{INSTRUCTIONS}\n\n{today}\n\nSOURCES:\n\n{sources}"
            f"\n\nQUESTION: {question}\n\nANSWER:")

def generate(cursor, prompt, model=CHAT_MODEL):
    # The database calls the chat model itself - no text passes through the OCI SDK.
    # Part 8: the model can be swapped, e.g. to compare models in evaluate.py
    params = json.dumps({
        "provider": "ocigenai",
        "credential_name": CREDENTIAL_NAME,
        "url": CHAT_URL,
        "model": model,
        # Part 7: temperature 0 = the same question gets the same answer every time,
        # so a change in the score is down to a change we made, not chance
        "chatRequest": {"maxTokens": MAX_ANSWER_TOKENS, "temperature": 0},
    })
    cursor.execute(GENERATE, prompt=prompt, params=params)
    (answer,) = cursor.fetchone()
    return str(answer.read() if hasattr(answer, "read") else answer or "").strip()


def cited_sources(answer, chunks):
    # The posts the answer actually cited, in order, without repeats
    numbers = [int(n) for n in re.findall(r"\[(\d+)\]", answer)]
    posts = {}
    for n in numbers:
        if 1 <= n <= len(chunks):
            chunk = chunks[n - 1]
            posts.setdefault(chunk["link"], chunk["title"])
    return posts

def ask(cursor, question):
    chunks = retrieve(cursor, question)
    prompt = build_prompt(question, chunks)
    answer = generate(cursor, prompt)
    return answer, chunks, prompt

def main():
    question = " ".join(sys.argv[1:]) or "How do I run an integration every weekday morning?"

    with get_connection() as connection:
        with connection.cursor() as cursor:
            answer, chunks, prompt = ask(cursor, question)

    print(f'\nQ: "{question}"\n')
    print(answer)

    sources = cited_sources(answer, chunks)
    if sources:
        print("\nSources:")
        for link, title in sources.items():
            print(f"  - {title}\n    {link}")

    print(f"\n(Characters sent: {len(prompt):,} | received: {len(answer):,})\n")

if __name__ == "__main__":
    main()