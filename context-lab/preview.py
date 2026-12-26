"""Offline evaluation of two public Context.dev captures. No network access."""
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser

HISTORY = "https://info.cern.ch/hypertext/WWW/History.html"
PROJECT = "https://info.cern.ch/hypertext/WWW/TheProject.html"
LIMIT = 65536


class FixtureHTML(HTMLParser):
    """Check two simple fixtures against Memos' title and paragraph rules only."""

    def __init__(self):
        super().__init__()
        self.title = ""
        self.paragraphs = []
        self.section = ""

    def handle_starttag(self, tag, attrs):
        if tag in {"meta", "link", "script", "main", "article"}:
            raise ValueError("Fixture needs full native evaluation")
        if tag in {"p", "title"}:
            self.section = tag
            if tag == "p":
                self.paragraphs.append("")

    def handle_data(self, data):
        if self.section == "title":
            self.title += data
        if self.section == "p":
            self.paragraphs[-1] += data

    def handle_endtag(self, tag):
        if tag == self.section:
            self.section = ""


def evaluate(payload, selected_url):
    if selected_url not in (HISTORY, PROJECT):
        raise ValueError("Unknown fixture")
    if not isinstance(payload, dict) or payload.get("url") != selected_url:
        raise ValueError("Unexpected page")
    for field in ("html", "markdown"):
        value = payload.get(field)
        if not isinstance(value, str) or not 0 < len(value.encode()) <= LIMIT:
            raise ValueError("Unexpected content")
    fixture = FixtureHTML()
    fixture.feed(payload["html"])
    fixture.close()
    title = " ".join(fixture.title.split())
    if not title:
        raise ValueError("Expected title missing")
    paragraphs = [" ".join(p.split()) for p in fixture.paragraphs]
    if any(len(p) >= 40 for p in paragraphs):
        return {"title": title, "decision": "keep existing paragraph"}
    # Only accept a short plain-text lead, never Markdown links or remote images.
    lead = re.match(r"\A# [^\n]+\n\n([^\n]+)(?:\n\n|\Z)", payload["markdown"])
    text = lead.group(1).strip() if lead else ""
    if (not 40 <= len(text) <= 300 or any(unicodedata.category(c).startswith("C") for c in text)
            or not all(c.isalnum() or c in " .,:;!?'-" for c in text)):
        return {"title": title, "decision": "keep title only"}
    return {"title": title, "decision": "offer excerpt for review", "excerpt": text}


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError
        result = json.loads(raw)
        if result.get("meta", {}).get("truncated", False):
            raise ValueError
        print(json.dumps(evaluate(result["data"], sys.argv[1]), ensure_ascii=True))
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        sys.exit("Cannot assess this capture. Keep the existing card.")
