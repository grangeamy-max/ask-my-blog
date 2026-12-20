# Ask My Blog - Part 6, Step 2
# A small web app in front of the Part 5 code

#  GET  /      -> the web page (static/index.html)
#  POST /ask   -> {"question": "..."}  ->  {"answer": "...", "sources": [...]}

# The answering itself is exactly the Part 5 pipeline: answer.ask() finds and reranks the chunks, and the database writes the answer with Cohere Command A

# Run locally from the root of the repo using the folloeing command: uvicorn app:app --reload
# then open http://127.0.0.1:8000

import time
from collections import deque
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from answer import ask, cited_sources
from db import get_connection

MAX_QUESTION_LENGTH = 500      # characters
MAX_QUESTIONS_PER_HOUR = 30    # a simple cost guardrail, even for a one-person demo

PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI(title="Ask My Blog")
recent_questions = deque()     # timestamps of recent questions, for the rate limit

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=MAX_QUESTION_LENGTH)

def check_rate_limit():
    # Allow at most MAX_QUESTIONS_PER_HOUR questions in any rolling hour
    now = time.time()
    while recent_questions and now - recent_questions[0] > 3600:
        recent_questions.popleft()
    if len(recent_questions) >= MAX_QUESTIONS_PER_HOUR:
        raise HTTPException(status_code=429, detail="Too many questions - try again later.")
    recent_questions.append(now)

@app.get("/")
def home():
    return FileResponse(PAGE)

# A plain "def" (not "async def"): the database and OCI calls are blocking,
# so FastAPI runs this in a worker thread and the app stays responsive.
@app.post("/ask")
def ask_question(body: Question):
    check_rate_limit()
    question = body.question.strip()

    started = time.time()
    with get_connection() as connection:
        with connection.cursor() as cursor:
            answer, chunks, _prompt = ask(cursor, question)

    sources = [{"title": title, "link": link}
               for link, title in cited_sources(answer, chunks).items()]

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "seconds": round(time.time() - started, 1),
    }


@app.get("/health")
def health():
    # A quick 'is it up?' check
    return {"status": "ok"}