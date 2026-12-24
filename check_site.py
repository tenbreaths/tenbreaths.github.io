#!/usr/bin/env python3
"""Lightweight quality check for Ten Breaths Studio static HTML files."""
import os
import re
import sys
from html.parser import HTMLParser

EXCLUDED_WORDS = [
    r"\bunhurried\b",
    r"\bsanctuary\b",
    r"\bhaven\b",
    r"\bbirthright\b",
    r"\beye pillow(s)?\b",
    r"\bC7\b",
]
OXFORD_COMMA_RE = re.compile(r",\s+(?:and|or)\s+", re.IGNORECASE)

class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.imgs = []
        self.text_chunks = []
        self.in_ignore = False

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        if tag in ("script", "style"):
            self.in_ignore = True
        if tag == "a" and "href" in attr_dict:
            self.links.append(attr_dict["href"])
        if tag == "img":
            self.imgs.append(attr_dict)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.in_ignore = False

    def handle_data(self, data):
        if not self.in_ignore:
            self.text_chunks.append(data)

def main():
    html_files = sorted(f for f in os.listdir(".") if f.endswith(".html"))
    errors = []
    warnings = []

    for fname in html_files:
        with open(fname, "r", encoding="utf-8") as fh:
            content = fh.read()
        parser = SiteParser()
        parser.feed(content)

        # 1. Check broken internal links
        for href in parser.links:
            if href.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                continue
            target = href.split("#")[0].split("?")[0]
            if target and not os.path.exists(target):
                errors.append(f"{fname}: broken internal link -> {href}")

        # 2. Check missing alt attributes on <img>
        for img in parser.imgs:
            src = img.get("src", "<no src>")
            if "alt" not in img or img["alt"].strip() == "":
                errors.append(f"{fname}: missing/empty alt text on img ({src})")

        # 3. Check excluded words and 8-mat restriction
        visible_text = " ".join(parser.text_chunks)
        for pat in EXCLUDED_WORDS:
            if re.search(pat, visible_text, re.IGNORECASE):
                warnings.append(f"{fname}: contains excluded term matching {pat}")

        if fname != "schedule.html" and re.search(r"\b8[-\s]mat(s)?\b", visible_text, re.IGNORECASE):
            warnings.append(f"{fname}: contains '8-mat' reference (keep on schedule.html only)")

        # 4. Flag potential Oxford commas
        if OXFORD_COMMA_RE.search(visible_text):
            warnings.append(f"{fname}: check for possible Oxford comma (', and ' / ', or ')")

    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR:   {e}")

    print(f"\nChecked {len(html_files)} HTML file(s): {len(errors)} error(s), {len(warnings)} warning(s).")
    if errors:
        sys.exit(1)

if __name__ == "__main__":
    main()
