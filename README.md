# georgehuo.com

Plain HTML and CSS. No framework, no npm, no build dependency — one optional
Python script, standard library only.

```
index.html               About: the bio, the links, the one image
writing/index.html       the post list (generated — see below)
writing/*.html           the posts
writing/_template.html   copy this to start a post
style.css                the whole design
theme.js                 light/dark toggle
katex-go.js              renders LaTeX on posts that load KaTeX
tools/build.py           the anti-drift script
.nojekyll                empty on purpose — see "Hosting"
```

## Putting it on GitHub Pages

This is already set up for **https://nous67.github.io/** — `SITE_URL` in
`tools/build.py` is set and every derived link points there. What is left
needs you signed in to GitHub.

**1. Push this folder.** From inside it — the folder that contains
`index.html`, not its parent:

```
git init -b main
git add .
git commit -m "First version"
gh repo create nous67.github.io --public --source=. --push
```

No `gh`? Create an empty public repo named exactly `nous67.github.io` on
github.com (no README, no licence — it must be empty), then:

```
git remote add origin https://github.com/nous67/nous67.github.io.git
git push -u origin main
```

**2. Turn on Pages.** github.com → the repo → **Settings → Pages** →
*Build and deployment* → Source **Deploy from a branch** → Branch **main**,
folder **/ (root)** → **Save**.

**3.** About a minute later it is live at https://nous67.github.io/.

**Updating it** from then on: edit, run `python3 tools/build.py`, then

```
git add . && git commit -m "what changed" && git push
```

Pages redeploys on every push.

### Things that would otherwise bite

- **`index.html` must be at the top of the repo.** If you push the folder's
  parent, the site lands at `/site/` and the root is a 404.
- **`.nojekyll`** turns off Jekyll, which Pages runs by default and which
  ignores anything whose name starts with `_`. Nothing on the live site
  depends on that today — the only such file is `_template.html`, which
  should not be served anyway — but it keeps a future `_something` from
  vanishing silently. Finder hides dotfiles; `git add .` does not, so it
  goes up either way.
- **Using a project repo instead** (any other name) puts the site under
  `https://<username>.github.io/<repo>/`. That works too — every link between
  pages is relative — but set `SITE_URL` to include `/<repo>`, or the 404
  page's links will point at the wrong place.
- **A custom domain later:** add a file named `CNAME` containing only the
  domain, point a DNS `CNAME` record at `<username>.github.io`, enter the
  domain under Settings → Pages, tick *Enforce HTTPS*, then change `SITE_URL`
  and rebuild.

## The build script

```
python3 tools/build.py          # rebuild the derived bits
python3 tools/build.py --check  # verify only; exits 1 if stale or broken
```

It copies the top bar from `index.html` into every page, rewrites its links
for pages one directory down, marks where you are, regenerates the post list
from the post files, and writes the canonicals, sitemap, robots.txt and the
404's links. It refuses to finish on a broken internal link, a duplicate id,
a nav that resolves differently on one page, or the About column appearing
anywhere but About.

It also lists what is still a placeholder, so none of it goes live by
accident.

## Writing a post

```
cp writing/_template.html writing/some-slug.html
```

Fill in `<title>`, `og:title`, the `description` and
`article:published_time` (YYYY-MM-DD, and real), write the post, run
`build.py`. The list on `writing/index.html` is read off the post files
themselves, so it cannot disagree with what is there. A post missing its
title or date is skipped with a warning rather than listed with a guess.

Posts can carry LaTeX — `$…$` inline, `$$…$$` on its own line — if they keep
the three KaTeX tags and the `katex-go.js` script from the template. A post
with no maths should delete them and not load 300KB for nothing.

## Before it goes live

`build.py` lists these on every run:

- **Long Road Ahead** is still the two-sentence stand-in written for it.
  Write it, then delete `data-stub` from its `<article>`.
- `profile.svg` is a placeholder. Replace it with an image of your work —
  any aspect ratio, it is deliberately not cropped — and put its real
  `width`/`height` on the `<img>` so the page does not jump while it loads.
- The Scholar link points at Google Scholar, not at your profile.
- `cv.pdf` is a stub.

## Parked

Notes (with Algebraic Stacks and the LaTeX composer), Projects and Misc are
in `../parked/`, outside this folder, so no way of uploading it can publish
them. To bring one back: move it in here, add one `<a>` to the nav in
`index.html`, run the build — it copies the nav everywhere else.
