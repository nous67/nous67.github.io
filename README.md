# nous67.github.io

George Huo's site. Plain HTML and CSS, no framework, no npm. One optional Python
script (standard library only) that derives the things that are easy to forget.

Right now it is deliberately bare: **About** is empty, and **Writing** is a weekly
blog, posted on **Saturdays**.

```
index.html               About — empty for now
writing/index.html       the post list (generated — do not edit between the markers)
writing/*.html           the posts
writing/_template.html   copy this to start a post
style.css                the whole design
theme.js                 light/dark toggle
katex-go.js              renders LaTeX on posts
tools/build.py           the anti-drift script
.nojekyll                empty on purpose (turns off GitHub's Jekyll step)
```

## Publishing a post

Every post is one file in `writing/`, dated a Saturday.

1. Put the post file in `writing/` — either one Claude made for you (download it
   from the chat, then `cp ~/Downloads/<name>.html writing/`), or your own:
   `cp writing/_template.html writing/<name>.html` and fill it in.
2. From this folder:
   ```
   python3 tools/build.py
   git add -A && git commit -m "Post: <title>" && git push
   ```
3. About a minute later it is live, and listed on the Writing page.

`build.py` reads each post's `og:title`, `description` and
`article:published_time` and writes the list on `writing/index.html` from them,
newest first — so the list can never disagree with what is actually in the
folder. A post with no title or date is **skipped with a warning** rather than
listed with a guess, and a post dated on any day but **Saturday** gets a warning
too (it still publishes; it is just almost always a typo).

**Maths:** posts render LaTeX — `$…$` inline, `$$…$$` on its own line — via
KaTeX, pinned to an exact version with an integrity hash. A post with no maths
can delete the three KaTeX tags and the `katex-go.js` script to skip the 300KB.

## Updating anything else

Edit, then the same two lines:

```
python3 tools/build.py
git add -A && git commit -m "what changed" && git push
```

`build.py` copies the nav from `index.html` into every page (rewriting links for
pages one directory down), marks where you are, writes the canonical links,
sitemap and the 404 page's links from `SITE_URL`, and refuses to finish on a
broken internal link, a duplicate id, or a nav that differs between pages.

`SITE_URL` (top of `tools/build.py`) is `https://nous67.github.io`. Change it only
if the address changes — e.g. a custom domain later: add a `CNAME` file containing
the domain, point a DNS CNAME record at `nous67.github.io`, set it under the repo's
Settings → Pages, then update `SITE_URL` and rebuild.

## Not on the site right now

Kept out of this folder, so no upload can publish them: a bio, the side image,
the CV link, and the Notes, Projects and Misc pages. Long Road Ahead was taken
down too — its text was a stand-in, not George's. All of it is in git history
and in the `parked` folder that came with the zip.
