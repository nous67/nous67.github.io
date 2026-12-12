#!/usr/bin/env python3
"""
build.py — the anti-drift script.

This is NOT a site generator. You still hand-write every page in plain HTML.
All it does is derive the handful of things that are easy to forget:

    • the top bar, copied from index.html into every other page, with the
      current item marked and the hrefs rewritten for pages in subdirectories
    • the post list on writing/index.html, read off the post files themselves
    • the 404 page's root-absolute links, from SITE_URL's own path
    • every <link rel=canonical> and <meta property="og:url">
    • sitemap.xml and robots.txt

...derived from files that already exist, so an index can never disagree with
what is actually there, and a domain change can never leave a dead link.

It also refuses to finish if the pages have drifted apart in ways that matter:
broken internal links, duplicate ids, a second copy of the side column, or a
page that has lost its top bar.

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
  a custom domain             https://georgehuo.com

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

SITE_URL = "https://nous67.github.io"

AUTHOR = "George Huo"
ROOT = Path(__file__).resolve().parent.parent

# Directories holding dated posts. The index inside each gets a generated list
# between <!-- BEGIN:posts --> and <!-- END:posts -->.
POST_DIRS = ["writing"]

# Never treated as a post, wherever they appear.
NOT_A_POST = {"index.html", "404.html", "_template.html"}

# The page that owns the side column. Everywhere else it is a template tell.
RAIL_PAGE = "index.html"


def site_root() -> str:
    """The path the site is served from, always with both slashes.

    "https://georgehuo.com"            -> "/"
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

def build_topbar(writes: dict[Path, str]) -> None:
    """Copy the top bar from index.html into every other page.

    The bar is the ONLY thing the pages share. Hand-maintaining five copies of
    a nav is the most reliable way to end up with five subtly different ones.
    The side column used to be synced here too; it is not any more, because
    the same image, name and role line on every page is what makes a site read
    as generated rather than written.

    Two things are derived per page rather than stored, so neither can go
    stale:

      · which item is current, from the page's own url path
      · the hrefs, rewritten relative to where the page sits. writing/ is one
        directory down, so its bar needs ../notes.html where the root's needs
        notes.html. Copying the master verbatim would point every link on that
        page back into writing/.
    """
    master = ROOT / "index.html"
    if not master.exists():
        return
    src = writes.get(master, master.read_text(encoding="utf-8"))

    m = re.search(r"<!--\s*BEGIN:topbar\s*-->(.*?)<!--\s*END:topbar\s*-->", src, re.S)
    if not m:
        print("  ! index.html has no topbar block to copy from", file=sys.stderr)
        return
    # Trim both ends. replace_block re-indents what it writes and the next read
    # picks that indentation back up, so without this the block grows a line of
    # trailing whitespace on every build and --check can never report clean.
    body = m.group(1).strip("\n").rstrip()

    nav_m = re.search(r"(<nav\b[^>]*>)(.*?)(</nav>)", body, re.S)
    if not nav_m:
        print("  ! the topbar block has no <nav>", file=sys.stderr)
        return

    # Resolve each href ONCE, against the master's own location, into a
    # canonical url path. Everything after this works in url paths, so no
    # page's rewrite can depend on another page's.
    canon = [h if h.startswith(("http", "mailto:")) else url_path_for(ROOT / h)
             for h in re.findall(r'<a href="([^"]+)"', nav_m.group(2))]

    for p in all_pages():
        page = writes.get(p, p.read_text(encoding="utf-8"))
        if "BEGIN:topbar" not in page:
            continue
        here = url_path_for(p)
        i = [0]

        def one(a: re.Match) -> str:
            target = canon[i[0]]
            i[0] += 1
            href = target if target.startswith(("http", "mailto:")) else href_from(p, target)
            # "page" when the link IS this page. "true" when this page lives
            # inside the section the link points at — a post under writing/.
            # The Writing link does not point at the post, so "page" would be
            # a false claim; but showing a post as belonging to nothing in the
            # nav is worse. "true" is ARIA's word for "current within this
            # set", which is exactly the relationship.
            if target == here:
                cur = ' aria-current="page"'
            elif target.endswith("/") and target != "/" and here.startswith(target):
                cur = ' aria-current="true"'
            else:
                cur = ""
            return f'<a href="{href}"{cur}>'

        def mark(nav: re.Match) -> str:
            i[0] = 0
            return nav.group(1) + re.sub(
                r'<a href="[^"]+"(?:\s+aria-current="(?:page|true)")?>', one, nav.group(2)
            ) + nav.group(3)

        out = re.sub(r"(<nav\b[^>]*>)(.*?)(</nav>)", mark, body, flags=re.S)
        writes[p] = replace_block(page, "topbar", out.strip("\n").rstrip())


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
                say = (f'\n        <p class="say">{html.escape(e.description)}</p>'
                       if e.description else "")
                rows.append(
                    f'      <li>\n'
                    f'        <span class="what"><a href="{href_from(index, e.url_path)}">'
                    f'{html.escape(e.title)}</a></span>\n'
                    f'        <span class="mark">'
                    f'<time datetime="{e.date}">{e.pretty}</time></span>{say}\n'
                    f'      </li>')
            body = '    <ul class="rows">\n' + "\n".join(rows) + "\n    </ul>"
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


def check_shell() -> list[str]:
    """The pages share a top bar and nothing else. Keep it that way.

    · The side column — image, name, role — belongs to About alone. The same
      three things repeated everywhere is the clearest tell of a template, and
      it crept back twice while the block was synced.

    · Every page must have the top bar, or it silently stops updating.

    · Where both exist, <main> must come before <aside class="rail"> in the
      source: the layout puts the words left and the column right by ORDER,
      not by grid-column, so the tab order matches what is on screen.

    Elements are looked for with comments stripped, so prose describing the
    markup is not mistaken for it. The MARKERS are looked for in the raw
    source, because the markers are themselves comments — stripping first made
    an earlier version of this check unable to find them by construction.
    """
    problems, rails = [], []
    for p in all_pages():
        if p.name == "404.html":
            continue
        raw = p.read_text(encoding="utf-8")
        body = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        rel = p.relative_to(ROOT).as_posix()
        m, a = body.find("<main>"), body.find('<aside class="rail"')
        if a != -1:
            rails.append(rel)
        if m == -1:
            problems.append(f"{rel}: no <main>")
        elif a != -1 and a < m:
            problems.append(f"{rel}: side column comes before <main> in the source")
        if "BEGIN:topbar" not in raw:
            problems.append(f"{rel}: no topbar markers — it will stop updating")
    # None at all is allowed (About is empty for now); anywhere but About is not.
    if rails not in ([], [RAIL_PAGE]):
        problems.append(f"the side column belongs to {RAIL_PAGE} only, found on: "
                        + ", ".join(rails))
    return problems


def check_nav() -> list[str]:
    """Every page's nav must RESOLVE to the same destinations.

    The hrefs legitimately differ per page (writing/ is one level down), so
    comparing them as strings would be wrong. Comparing the url paths they
    resolve to is the real invariant, and it is what catches a bad rewrite —
    a nav pointing back into its own directory still looks fine in the source.

    Also: exactly one item per page may claim to be current, and it must be
    that page.
    """
    problems: list[str] = []
    want: list[str] | None = None
    for p in all_pages():
        raw = p.read_text(encoding="utf-8")
        nav = re.search(r'<nav\b[^>]*>(.*?)</nav>', raw, re.S)
        if not nav:
            continue
        rel = p.relative_to(ROOT).as_posix()
        got = [h if h.startswith(("http", "mailto:"))
               else url_path_for((p.parent / h).resolve())
               for h in re.findall(r'<a href="([^"]+)"', nav.group(1))]
        if want is None:
            want = got
        elif got != want:
            problems.append(f"{rel}: nav resolves to {got}, expected {want}")

        # Exactly one marker per page: "page" on a nav destination, "true" on
        # a page inside a section (a post). Each kind has to be TRUE — "page"
        # must resolve to this page, "true" to a section that contains it.
        cur = re.findall(r'<a href="([^"]+)"\s+aria-current="(page|true)">', nav.group(1))
        me = url_path_for(p)
        if len(cur) != 1:
            problems.append(f"{rel}: {len(cur)} items marked current, expected 1")
        else:
            href, kind = cur[0]
            target = url_path_for((p.parent / href).resolve())
            if kind == "page" and target != me:
                problems.append(f"{rel}: marks {href!r} as this page, but this page is {me}")
            if kind == "true" and not (target.endswith("/") and me.startswith(target)
                                       and target != me):
                problems.append(f"{rel}: marks {href!r} as its section, but {me} "
                                f"is not inside {target}")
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

    build_topbar(writes)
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
    shell, nav = check_shell(), check_nav()
    for label, items in (("broken link", broken), ("duplicate id", dupes),
                         ("shell", shell), ("nav", nav)):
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
          f"{len(dupes)} duplicate id(s), {len(shell)} shell problem(s), "
          f"{len(nav)} nav problem(s).")
    print(f"Serving from: {SITE_URL}  (site root {site_root()})")

    if broken or dupes or shell or nav:
        return 1
    if args.check and stale:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
