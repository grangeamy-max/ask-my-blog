# Ask My Blog - Part 2, Step 4
# Turn the raw wordpress HTML into clean and structured plain text
# Run from the root of the repository (after fetch_posts.py) using the following command: python clean_posts.py
# To preview one posts cleaned text (which is handy for before/after comparison), use the following command: python clean_posts.py --preview 2309


import html
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

INPUT_FILE = Path("data/raw_posts.json")
OUTPUT_FILE = Path("data/posts.jsonl")

# Tags that never carry useful text for search
JUNK_TAGS = ["img", "script", "style", "iframe", "noscript", "svg"]

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]


# --- Small helpers -------------------------------------------------------

def tidy(text):
    # Squash runs of spaces or newlines (including &nbsp;) into single spaces
    return re.sub(r"\s+", " ", text).strip()

def inline_text(el):
    # All the text inside an element, keeping bold/links/etc. as plain words
    return tidy(el.get_text())


def code_block(pre):
    # Keep code on separate lines. Wordpress puts each line in its own div
    lines = pre.select("div.cm-line")

    if lines:
        code = "\n".join(line.get_text() for line in lines)
    else:
        code = pre.get_text()

    return "```\n" + code.strip("\n") + "\n```"


def list_lines(list_el, depth=0):

    # Turn <ul>/<ol> into '- item' / '1. item' lines, indenting nested lists
    out = []
    ordered = list_el.name == "ol"

    for number, li in enumerate(list_el.find_all("li", recursive=False), start=1):

        # Pull nested lists out first so their text isn't glued onto this item
        nested = [n.extract() for n in li.find_all(["ul", "ol"], recursive=False)]
        marker = f"{number}." if ordered else "-"
        text = inline_text(li)

        if text:
            out.append("  " * depth + f"{marker} {text}")
        for n in nested:
            out.extend(list_lines(n, depth + 1))

    return out

def table_lines(table):

    # One line per row, cells separated by ' | '. Empty rows are skipped
    rows = []

    for tr in table.find_all("tr"):

        cells = [inline_text(cell) for cell in tr.find_all(["th", "td"])]

        if any(cells):
            rows.append(" | ".join(cells))

    return rows

# --- The main converter --------------------------------------------------

def walk(node, blocks):

    # Go through the page in order, turning each block into a piece of text
    for el in node.children:

        if isinstance(el, Comment):

            continue

        if isinstance(el, NavigableString):
            
            text = tidy(str(el))

            if text:
                blocks.append(text)
            continue

        if not isinstance(el, Tag):
            continue

        name = el.name
        
        if name in HEADINGS:
            text = inline_text(el)
            if text:
                blocks.append("#" * int(name[1]) + " " + text)
        elif name == "p":
            text = inline_text(el)
            if text:  # skips wordpress's empty spacer paragraphs
                blocks.append(text)
        elif name in ("ul", "ol"):
            lines = list_lines(el)
            if lines:
                blocks.append("\n".join(lines))
        elif name == "pre":
            blocks.append(code_block(el))
        elif name == "table":
            lines = table_lines(el)
            if lines:
                blocks.append("\n".join(lines))
        elif name == "hr":
            continue
        else:
            # A wrapper (div, figure, section...): look inside it
            walk(el, blocks)

def html_to_text(raw_html):
    soup = BeautifulSoup(raw_html, "html.parser")

    for tag in soup.find_all(JUNK_TAGS):
        tag.decompose()

    # Image figures go; table figures stay (wordpress wraps tables in <figure>)
    for fig in soup.find_all("figure"):

        if not fig.find("table"):
            fig.decompose()

    # A line break inside a paragraph or table cell becomes a space
    for br in soup.find_all("br"):

        br.replace_with(" ")

    blocks = []
    walk(soup, blocks)

    return "\n\n".join(blocks)

# --- Main ----------------------------------------------------------------

def clean_post(post):

    text = html_to_text(post["content"]["rendered"])

    return {
        "id": post["id"],
        "title": html.unescape(post["title"]["rendered"]),
        "link": post["link"],
        "date": post["date"],
        "modified": post["modified"],
        "text": text,
        "word_count": len(text.split()),
    }

def main():
    raw_posts = json.loads(INPUT_FILE.read_text(encoding="utf-8"))

    # Preview mode: print one cleaned post and stop
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":

        wanted = int(sys.argv[2])

        for post in raw_posts:
            if post["id"] == wanted:
                cleaned = clean_post(post)
                print(f"# {cleaned['title']}\n{cleaned['link']}\n")
                print(cleaned["text"])
                return
            
        print(f"No post with id {wanted}")

        return

    cleaned_posts = [clean_post(post) for post in raw_posts]

    # One post per line ("JSON Lines") - easy to read back one post at a time
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:

        for post in cleaned_posts:
            f.write(json.dumps(post, ensure_ascii=False) + "\n")

    # A quick summary so we can sanity-check the result
    html_chars = sum(len(p["content"]["rendered"]) for p in raw_posts)
    text_chars = sum(len(p["text"]) for p in cleaned_posts)
    words = sum(p["word_count"] for p in cleaned_posts)
    shortest = min(cleaned_posts, key=lambda p: p["word_count"])
    longest = max(cleaned_posts, key=lambda p: p["word_count"])

    print(f"Cleaned {len(cleaned_posts)} posts -> {OUTPUT_FILE}")
    print(f"Total words: {words:,}")
    print(f"Size: {html_chars:,} characters of HTML -> {text_chars:,} characters of text "
          f"({100 - round(100 * text_chars / html_chars)}% smaller)")
    print(f"Shortest: {shortest['word_count']:,} words - {shortest['title']}")
    print(f"Longest:  {longest['word_count']:,} words - {longest['title']}")

if __name__ == "__main__":
    main()
