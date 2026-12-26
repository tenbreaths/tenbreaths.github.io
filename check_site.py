#!/usr/bin/env python3
"""
Ten Breaths Studio — Automated Site & Editorial Guardrail Checker
Run locally:  python3 check_site.py
Exit code 0 = clean (or warnings/info only), 1 = errors found.
"""

from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent

HTML_FILES = sorted(
    p for p in ROOT.glob("*.html")
    if p.name != "alt.html"
)

# Editorial & brand guardrails (case-insensitive)
BANNED_TERMS = [
    (r"\bunhurried\b", "Excluded word: 'unhurried'"),
    (r"\bsanctuary\b", "Excluded word: 'sanctuary'"),
    (r"\bhaven\b", "Excluded word: 'haven'"),
    (r"\bbirthright\b", "Excluded word: 'birthright'"),
    (r"\beye\s+pillows?\b", "Excluded prop term: 'eye pillow(s)'"),
    (r"\bc7\b", "Excluded anatomical term: 'C7'"),
    (r"\bat-home\b", "Disallowed 'home' variant: 'at-home' (use 'online' or 'your space')"),
    (r"\bhousehold\b", "Disallowed 'home' variant: 'household' (use 'everyday items')"),
    (r"\bhome\b", "Check 'home' usage (prefer 'your space' or 'online' in outward copy)"),
]

PLACEHOLDERS = [
    "YOUR_GOOGLE_FORM_ID_HERE",
    "REPLACE-WITH-YOUR",
    "G-XXXXXXXXXX",
]

OXFORD_COMMA_RE = re.compile(r"\b\w+,\s+\w+,\s+(?:and|or)\s+\w+", re.IGNORECASE)
EIGHT_MAT_RE = re.compile(r"\b8[\s-]?mats?\b", re.IGNORECASE)
WE_US_OUR_RE = re.compile(r"\b(we|us|our|ours|we're|we'll|we've)\b", re.IGNORECASE)


class PageAuditor(HTMLParser):
    def __init__(self, filename: str):
        super().__init__()
        self.filename = filename
        self.errors = []
        self.warnings = []
        self.infos = []
        self.text_chunks = []
        self.in_ignored = 0
        self.h1_count = 0
        self.has_skip_link = False
        self.css_versions = set()
        self.local_refs = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)

        if tag in ("script", "style", "head"):
            self.in_ignored += 1

        if tag == "style":
            self.warnings.append("Inline <style> block found (keep styles in styles.css)")

        if tag == "h1":
            self.h1_count += 1
            # Note: index.html hero <h1> is intentionally exempt from the
            # uppercase Montserrat wordmark rule and uses standard Georgia, serif.

        if tag == "a":
            href = attr_map.get("href", "")
            if href == "#main-content":
                self.has_skip_link = True

            if attr_map.get("target") == "_blank":
                rel = attr_map.get("rel", "")
                if "noopener" not in rel.split():
                    self.errors.append(f'target="_blank" missing rel="noopener": {href}')

            if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
                self._record_ref(href, "a[href]")

        if tag == "img":
            src = attr_map.get("src", "")
            if "alt" not in attr_map:
                self.errors.append(f"<img> missing alt attribute: {src}")
            if src:
                self._record_ref(src, "img[src]")

        if tag == "link":
            href = attr_map.get("href", "")
            if href.startswith("styles.css"):
                self.css_versions.add(href)
                self._record_ref(href.split("?")[0], "link[href]")

        if tag == "source":
            src = attr_map.get("src", "")
            if src:
                self._record_ref(src, "source[src]")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self.in_ignored > 0:
            self.in_ignored -= 1

    def handle_data(self, data):
        if self.in_ignored == 0:
            stripped = data.strip()
            if stripped:
                self.text_chunks.append(stripped)

    def _record_ref(self, ref: str, label: str):
        parsed = urlparse(ref)
        if parsed.scheme or parsed.netloc:
            return
        clean_path = unquote(parsed.path.split("#")[0])
        if clean_path:
            self.local_refs.append((clean_path, label))


def verify_local_path(rel_path: str) -> bool:
    """Case-sensitive existence check (matches GitHub Pages / Linux)."""
    target = ROOT / rel_path
    if not target.exists():
        return False
    # Walk parts to catch case mismatches on Windows/macOS
    current = ROOT
    for part in Path(rel_path).parts:
        if part in ("", "."):
            continue
        entries = {p.name for p in current.iterdir()} if current.is_dir() else set()
        if part not in entries:
            return False
        current = current / part
    return True


def main() -> int:
    if not HTML_FILES:
        print("No HTML files found in repository root.")
        return 1

    total_errors = 0
    total_warnings = 0
    total_infos = 0
    all_css_versions = {}

    if (ROOT / "alt.html").exists():
        print("[WARN] Retired file still present: alt.html")
        total_warnings += 1

    for html_path in HTML_FILES:
        raw = html_path.read_text(encoding="utf-8", errors="replace")
        auditor = PageAuditor(html_path.name)
        auditor.feed(raw)

        # 1. Local file & image path verification
        for ref, label in auditor.local_refs:
            if not verify_local_path(ref):
                auditor.errors.append(f"Broken or miscapitalized local ref ({label}): {ref}")

        # 2. CSS cache-buster tracking
        for v in auditor.css_versions:
            all_css_versions.setdefault(v, []).append(html_path.name)

        # 3. Accessibility basics
        if auditor.h1_count != 1:
            auditor.warnings.append(f"Expected 1 <h1>, found {auditor.h1_count}")
        if not auditor.has_skip_link:
            auditor.warnings.append('Missing skip link (href="#main-content")')

        # 4. Placeholder check
        for ph in PLACEHOLDERS:
            if ph in raw:
                auditor.warnings.append(f"Placeholder still present: {ph}")

        # 5. Visible copy guardrails (skip legal docs for voice/Oxford/banned terms)
        is_legal = html_path.name in ("terms-and-conditions.html", "privacy-policy.html")
        if not is_legal:
            visible_text = " ".join(auditor.text_chunks)

            for pattern, msg in BANNED_TERMS:
                if re.search(pattern, visible_text, re.IGNORECASE):
                    auditor.warnings.append(msg)

            if html_path.name not in ("schedule.html", "index.html") and EIGHT_MAT_RE.search(visible_text):
                auditor.errors.append("Found '8-mat' / '8 mats' outside schedule.html / index.html")

            if WE_US_OUR_RE.search(visible_text):
                matches = sorted(set(m.lower() for m in WE_US_OUR_RE.findall(visible_text)))
                auditor.infos.append(
                    f"Collective pronoun(s) found ({', '.join(matches)}) — OK if describing shared workshop experience"
                )

            oxford_hits = OXFORD_COMMA_RE.findall(visible_text)
            if oxford_hits:
                sample = oxford_hits[0][:60]
                auditor.warnings.append(f'Possible Oxford comma: "{sample}"')

        # Print per-file report
        if auditor.errors or auditor.warnings or auditor.infos:
            print(f"\n=== {html_path.name} ===")
            for e in auditor.errors:
                print(f"  [ERROR] {e}")
            for w in auditor.warnings:
                print(f"  [WARN]  {w}")
            for i in auditor.infos:
                print(f"  [INFO]  {i}")
            total_errors += len(auditor.errors)
            total_warnings += len(auditor.warnings)
            total_infos += len(auditor.infos)

    # 6. Cross-page stylesheet version consistency
    if len(all_css_versions) > 1:
        print("\n=== Stylesheet Version Mismatch ===")
        for ver, pages in sorted(all_css_versions.items()):
            print(f"  [ERROR] {ver}: {', '.join(pages)}")
        total_errors += 1

    print(
        f"\nSummary: {len(HTML_FILES)} HTML file(s) checked | "
        f"{total_errors} error(s) | {total_warnings} warning(s) | {total_infos} info note(s)"
    )
    return 1 if total_errors > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
