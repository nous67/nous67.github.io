#!/usr/bin/env python3
"""
build.py — the anti-drift script.

This is NOT a site generator. You still hand-write every page in plain HTML.
All it does is derive the handful of things that are easy to forget:

    • the post list on writing/index.html, read off the post files themselves
    • the 404 page's root-absolute links, from SITE_URL's own path
    • every <link rel=canonical> and <meta property="og:url">
    • sitemap.xml and robots.txt

...derived from files that already exist, so an index can never disagree with
what is actually there, and a domain change can never leave a dead link.

It also refuses to finish on a broken link or a duplicate id.

Standard library only. No pip install, no node_modules, no lockfile.

    python3 tools/build.py            # rebuild everything
    python3 tools/build.py --check    # verify only, exit 1 if stale or broken

Run it before you commit. That is the whole workflow.

─────────────────────────────────────────────────────────────────────────────
HOSTING

SITE_URL below is the only place the address lives. Set it to where the site
actually is and everything else follows — canonicals, og:url, the sitemap,
and the 404's links.

  GitHub Pages, project repo   https://<user>.github.io/<repo>
  GitHub Pages, user repo      https://<user>.github.io
  a custom domain             https://huogeorge.com

The project-repo case is the one that breaks naive static sites, because the
site lives under /<repo>/ rather than at the root. This one survives it: every
link between pages is relative, and the only root-absolute links — the 404's
— are written from SITE_URL's path by build_404() below.
─────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import argparse
import html
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

# ─────────────────────────────────────────────────────────────── configuration

SITE_URL = "https://huogeorge.com"

AUTHOR = "George Huo"
ROOT = Path(__file__).resolve().parent.parent

# Directories holding dated posts. The index inside each gets a generated list
# between <!-- BEGIN:posts --> and <!-- END:posts -->.
POST_DIRS = ["writing"]

# Never treated as a post, wherever they appear.
NOT_A_POST = {"index.html", "404.html", "_template.html"}

def site_root() -> str:
    """The path the site is served from, always with both slashes.

    "https://huogeorge.com"            -> "/"
    "https://u.github.io/my-site"      -> "/my-site/"
    """
    p = urlsplit(SITE_URL).path.strip("/")
    return f"/{p}/" if p else "/"


# ───────────────────────────────────────────────────────────────────── helpers

def _meta(source: str, attr: str, key: str) -> str | None:
    # The closing quote must match the opening one (\2), or a title containing
    # an apostrophe — "What basin entropy didn't tell me" — is truncated at it.
    m = re.search(
        rf'<meta\s+{attr}=(["\']){re.escape(key)}\1\s+content=(["\'])(.*?)\2',
        source, re.I | re.S,
    )
    return m.group(3).strip() if m else None


@dataclass
class Post:
    path: Path
    url_path: str
    title: str
    description: str
    date: str          # ISO YYYY-MM-DD

    @property
    def pretty(self) -> str:
        d = datetime.strptime(self.date, "%Y-%m-%d")
        return f"{d.day} {d:%B %Y}"


def url_path_for(path: Path) -> str:
    """The page's real URL path, matching the file that actually gets served.

    index.html          -> /
    writing/index.html  -> /writing/
    notes.html          -> /notes.html

    The .html is kept deliberately. Extensionless URLs need server rewriting,
    which makes links that work in production but 404 from file:// and from a
    plain `python3 -m http.server`. Matching links to files means the same
    site works when you double-click index.html, serve it locally, push it to
    GitHub Pages, or drop the whole thing in a subdirectory.
    """
    rel = path.relative_to(ROOT).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def href_from(page: Path, target_url_path: str) -> str:
    """A relative href from one page to another page's url path."""
    target = target_url_path.lstrip("/") or "index.html"
    if target.endswith("/"):
        target += "index.html"
    base = page.parent.relative_to(ROOT).as_posix()
    return os.path.relpath(target, start=base if base != "." else "")


# Parked pages live OUTSIDE this folder (in ../parked), so no upload method —
# git push or github.com drag-and-drop — can publish them. This skip is only a
# guard in case one is moved back in by mistake as a directory called
# _parked: without it the nav check would fail on every run.
PARKED = "_parked"


def all_pages() -> list[Path]:
    return sorted(
        p for p in ROOT.rglob("*.html")
        if "tools" not in p.parts
        and PARKED not in p.relative_to(ROOT).parts
        and p.name != "_template.html"
        and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
    )


def collect_posts() -> dict[str, list[Post]]:
    out: dict[str, list[Post]] = {}
    for d in POST_DIRS:
        posts: list[Post] = []
        if (ROOT / d).is_dir():
            for f in sorted((ROOT / d).glob("*.html")):
                if f.name in NOT_A_POST:
                    continue
                src = f.read_text(encoding="utf-8")
                title = _meta(src, "property", "og:title")
                date = _meta(src, "property", "article:published_time")
                # Skipped rather than guessed at: a post with a missing date
                # would otherwise land on the index sorted somewhere arbitrary,
                # and you would not find out until someone told you.
                if not title or not date:
                    print(f"  ! skipping {f.relative_to(ROOT)} — needs og:title "
                          f"and article:published_time", file=sys.stderr)
                    continue
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                    print(f"  ! skipping {f.relative_to(ROOT)} — published_time "
                          f"{date!r} is not YYYY-MM-DD", file=sys.stderr)
                    continue
                day = datetime.strptime(date, "%Y-%m-%d")
                if day.weekday() != 5:
                    print(f"  ~ {f.relative_to(ROOT)} is dated {date}, a "
                          f"{day:%A}. Posts go out on Saturdays — typo?",
                          file=sys.stderr)
                posts.append(Post(f, url_path_for(f), html.unescape(title),
                                  html.unescape(_meta(src, "name", "description") or ""),
                                  date))
        posts.sort(key=lambda p: p.date, reverse=True)
        out[d] = posts
    return out


def replace_block(src: str, marker: str, body: str) -> str:
    """Swap whatever sits between <!-- BEGIN:x --> and <!-- END:x -->."""
    pattern = re.compile(
        rf"(<!--\s*BEGIN:{re.escape(marker)}\s*-->).*?(<!--\s*END:{re.escape(marker)}\s*-->)",
        re.S,
    )
    if not pattern.search(src):
        return src
    return pattern.sub(lambda m: m.group(1) + "\n" + body + "\n  " + m.group(2), src)


# ──────────────────────────────────────────────────────────────────── builders

def build_post_lists(posts: dict[str, list[Post]], writes: dict[Path, str]) -> None:
    for d, items in posts.items():
        index = ROOT / d / "index.html"
        if not index.exists():
            continue
        page = writes.get(index, index.read_text(encoding="utf-8"))
        if "BEGIN:posts" not in page:
            continue
        if not items:
            # Empty means empty: George asked for no text on the site until he
            # writes his own, and that includes a "Nothing here yet" line.
            body = ''
        else:
            rows = []
            for e in items:
                rows.append(
                    f'      <li>\n'
                    f'        <a href="{href_from(index, e.url_path)}">'
                    f'{html.escape(e.title)}</a>\n'
                    f'        ('
                    f'<time datetime="{e.date}">{e.pretty}</time>)\n'
                    f'      </li>')
            body = '    <ul>\n' + "\n".join(rows) + "\n    </ul>"
        writes[index] = replace_block(page, "posts", body)


def build_404(writes: dict[Path, str]) -> None:
    """Write the site's root path into 404.html.

    This page is the one that cannot use relative links. A server hands it
    back for ANY missing path, so "style.css" resolves against whatever the
    visitor mistyped — /writing/typo gives /writing/style.css. Root-absolute
    links are the fix, and on GitHub Pages "root" is /<repo>/, not /.
    """
    p = ROOT / "404.html"
    if not p.exists():
        return
    page = writes.get(p, p.read_text(encoding="utf-8"))
    r = site_root()
    page = replace_block(page, "root",
                         f'  <link rel="stylesheet" href="{r}style.css">\n'
                         f'  <link rel="icon" href="{r}favicon.svg" type="image/svg+xml">')
    page = replace_block(page, "home", f'    <a href="{r}">Back to the start</a>.</p>')
    writes[p] = page


def build_canonicals(writes: dict[Path, str]) -> None:
    """Force canonical + og:url on every page to SITE_URL + its real path."""
    base = SITE_URL.rstrip("/")
    for p in all_pages():
        page = writes.get(p, p.read_text(encoding="utf-8"))
        url = base + url_path_for(p)
        page = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf'\g<1>{url}\g<2>', page)
        page = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf'\g<1>{url}\g<2>', page)
        writes[p] = page


def build_sitemap(posts: dict[str, list[Post]], writes: dict[Path, str]) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    base = SITE_URL.rstrip("/")
    dates = {url_path_for(e.path): e.date for items in posts.values() for e in items}
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in all_pages():
        if p.name == "404.html":
            continue
        up = url_path_for(p)
        lines.append(f"  <url><loc>{base}{up}</loc>"
                     f"<lastmod>{dates.get(up, today)}</lastmod></url>")
    lines.append("</urlset>")
    writes[ROOT / "sitemap.xml"] = "\n".join(lines) + "\n"


def build_robots(writes: dict[Path, str]) -> None:
    writes[ROOT / "robots.txt"] = (
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL.rstrip('/')}/sitemap.xml\n")


# ────────────────────────────────────────────────────────────────────── checks

def check_links() -> list[str]:
    """Every internal href must point at a file that exists.

    This is the check that catches a rename. A root-absolute href is resolved
    against the SITE ROOT, not the filesystem root, and against the repo
    prefix when there is one — otherwise the 404's links would look broken on
    a Pages deployment and fine locally, or the reverse.
    """
    problems = []
    r = site_root()
    for p in all_pages():
        src = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S)
        for href in re.findall(r'(?:href|src)="([^"]+)"', src):
            if href.startswith(("http://", "https://", "mailto:", "tel:", "#",
                                "data:", "//")):
                continue
            clean = href.split("#")[0].split("?")[0]
            if clean.startswith("/"):
                if not clean.startswith(r):
                    problems.append(f"{p.relative_to(ROOT)} -> {href} "
                                    f"(outside the site root {r})")
                    continue
                rest, base = clean[len(r):], ROOT
            else:
                rest, base = clean, p.parent
            target = (base / rest).resolve() if rest else ROOT
            if target.is_dir():
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{p.relative_to(ROOT)} -> {href}")
    return problems


def check_ids() -> list[str]:
    """No id may appear twice on one page.

    Cheap, and it catches a whole class of bug: getElementById returns the
    first match, so a duplicate makes a script silently operate on the wrong
    element while every test that looks at the right one still passes.
    """
    problems = []
    for p in all_pages():
        src = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S)
        seen: dict[str, int] = {}
        for _, ident in re.findall(r'\bid=(["\'])([^"\']+)\1', src):
            seen[ident] = seen.get(ident, 0) + 1
        problems += [f'{p.relative_to(ROOT)}: id="{i}" ×{n}'
                     for i, n in sorted(seen.items()) if n > 1]
    return problems


# ────────────────────────────────────────────────────── pre-launch placeholders

PLACEHOLDERS: list[tuple[str, str, str]] = [
    ("dead link",    r'href="#"',                              "an href that goes nowhere"),
    ("bare profile", r'href="https://github\.com/"',           "links to github.com, not to you"),
    ("bare profile", r'href="https://scholar\.google\.com/"',  "links to scholar, not to you"),
    ("bare profile", r'href="https://substack\.com/?"',        "links to substack, not to your publication"),
    ("placeholder",  r'class="todo"',                          "content that is still scaffold"),
    ("placeholder",  r'\bprofile\.svg\b',                      "the stand-in image, not your work"),
    ("placeholder",  r'<p class="empty">',                     "a section with nothing in it yet"),
    ("placeholder",  r'<article data-stub',                    "a post whose words are still a stand-in"),
]


def check_placeholders() -> list[str]:
    """Report scaffold left in the pages. Never fatal — the site is meant to go
    up before it is finished — but it should be impossible to forget."""
    found: dict[tuple[str, str], list[str]] = {}
    for p in all_pages():
        src = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S)
        for kind, pattern, why in PLACEHOLDERS:
            n = len(re.findall(pattern, src))
            if n:
                rel = p.relative_to(ROOT).as_posix()
                found.setdefault((kind, why), []).append(f"{rel}×{n}" if n > 1 else rel)
    return [f"{kind}: {why} — {', '.join(w)}" for (kind, why), w in sorted(found.items())]


# ─────────────────────────────────────────────────────────────────────── main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true",
                    help="verify without writing; exit 1 if anything is stale")
    args = ap.parse_args()

    if SITE_URL.rstrip("/") != SITE_URL:
        print("SITE_URL must not end in a slash.", file=sys.stderr)
        return 1

    posts = collect_posts()
    writes: dict[Path, str] = {}

    build_post_lists(posts, writes)
    build_404(writes)
    build_canonicals(writes)
    build_sitemap(posts, writes)
    build_robots(writes)

    stale = [p for p, text in writes.items()
             if not p.exists() or p.read_text(encoding="utf-8") != text]

    if args.check:
        for p in stale:
            print(f"  stale: {p.relative_to(ROOT)}", file=sys.stderr)
    else:
        for p in stale:
            p.write_text(writes[p], encoding="utf-8")
            print(f"  wrote: {p.relative_to(ROOT)}")

    broken, dupes = check_links(), check_ids()
    for label, items in (("broken link", broken), ("duplicate id", dupes)):
        for it in items:
            print(f"  {label}: {it}", file=sys.stderr)

    todo = check_placeholders()
    if todo:
        print("\n  still scaffold:")
        for t in todo:
            print(f"    · {t}")

    counts = ", ".join(f"{len(v)} {k} post(s)" for k, v in posts.items())
    print(f"\n{counts}. {len(stale)} file(s) "
          f"{'stale' if args.check else 'updated'}, {len(broken)} broken link(s), "
          f"{len(dupes)} duplicate id(s).")
    print(f"Serving from: {SITE_URL}  (site root {site_root()})")

    if broken or dupes:
        return 1
    if args.check and stale:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
