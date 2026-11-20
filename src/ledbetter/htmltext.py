"""Minimal HTML-to-Markdown conversion for Confluence/Wiki exports.

Only structure the prose extractor uses is preserved: headings, list items,
paragraph breaks, and bold labels. Scripts/styles are dropped.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

SKIP = {"script", "style", "head", "nav", "footer"}


class _ToMarkdown(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.bold = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in ("p", "div", "tr", "br"):
            self.parts.append("\n")
        elif tag in ("strong", "b"):
            self.bold += 1
            self.parts.append("**")
        elif tag == "code":
            self.parts.append("`")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth:
            return
        if tag in ("strong", "b") and self.bold:
            self.bold -= 1
            self.parts.append("**")
        elif tag == "code":
            self.parts.append("`")
        elif tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def html_to_markdown(html: str) -> str:
    parser = _ToMarkdown()
    parser.feed(html)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def looks_like_html(text: str) -> bool:
    head = text[:2000].lstrip().lower()
    return head.startswith("<!doctype html") or "<html" in head or "<body" in head
