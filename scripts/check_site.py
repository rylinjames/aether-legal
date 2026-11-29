#!/usr/bin/env python3
"""Check links and Delia marketing/support copy without making network calls."""
import json
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote, urljoin, urlsplit

SITE = "https://joindelia.com/"
COPY_PAGES = {"index.html", "support.html"}
BANNED = re.compile(r"\b(?:free\s+trial|trial|complimentary|local|offline|manifest)\b", re.I)
IGNORED = {"script", "style", "template"}
BOUNDARY = {"p", "div", "main", "section", "li", "br", "h1", "h2", "h3", "a", "nav", "footer", "header"}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchors = set()
        self.copy = []
        self.ignored = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in IGNORED:
            self.ignored.append(tag)
            return
        if self.ignored:
            return
        if tag in BOUNDARY:
            self.copy.append(" ")
        attrs = dict(attrs)
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])
        for key in (("id", "name") if tag == "a" else ("id",)):
            if attrs.get(key):
                self.anchors.add(attrs[key])
        for key in ("alt", "title", "aria-label", "placeholder"):
            if attrs.get(key):
                self.copy.extend((" ", attrs[key], " "))
        if tag == "meta" and (attrs.get("name") == "description" or
                              attrs.get("property") in {"og:title", "og:description", "og:image:alt"}):
            self.copy.extend((" ", attrs.get("content") or "", " "))

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        if tag in BOUNDARY or tag == "title":
            self.copy.append(" ")

    def handle_data(self, data):
        if not self.ignored:
            self.copy.append(data)


def check_site(documents, exists, allowlist):
    pages = {path: Page(source) for path, source in documents.items()}
    errors = []
    for path in sorted(COPY_PAGES - pages.keys()):
        errors.append(f"missing copy page: {path}")
    for path, page in sorted(pages.items()):
        if path in COPY_PAGES:
            copy = " ".join("".join(page.copy).split())
            for phrase in allowlist.get(path, []):
                copy = re.sub(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", " ", copy, flags=re.I)
            for hit in BANNED.finditer(copy):
                errors.append(f"{path}: banned copy: {hit.group()}")
        for link in page.links:
            url = urlsplit(urljoin(SITE + path, link))
            if url.scheme not in {"http", "https"} or url.hostname != "joindelia.com":
                continue
            relative = unquote(url.path).lstrip("/")
            target = posixpath.normpath((relative + "index.html") if relative.endswith("/") else (relative or "index.html"))
            if target.startswith("../") or not (target in pages or exists(target)):
                errors.append(f"{path}: broken link: {link}")
            elif target in pages and url.fragment and unquote(url.fragment) not in pages[target].anchors:
                errors.append(f"{path}: missing fragment: {link}")
    return errors


def main():
    root = Path(__file__).resolve().parents[1]
    allowlist = json.loads((root / "scripts/site-copy-allowlist.json").read_text(encoding="utf-8"))
    documents = {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in root.glob("*.html")
    }
    errors = check_site(documents, lambda path: (root / path).is_file(), allowlist)
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Checked internal links on {len(documents)} pages and copy on {len(COPY_PAGES)} pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
