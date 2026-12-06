# LeapShell

The static site for [leapshell.com](https://leapshell.com): research reports and apps, under two tabs.

Plain static files, no build step. Served by GitHub Pages; the `CNAME` file points it at the custom domain. Push to `main` and GitHub Pages redeploys automatically.

## Layout

```
index.html                     Home: hero, latest research, apps
research/index.html            Research tab: list of reports, newest first
research/<slug>/index.html     A report (default edition)
research/<slug>/<lang>/        Other editions of the same report (e.g. zh/)
research/<slug>/og*.png        Social preview cards for LinkedIn and X
apps/index.html                Apps tab
assets/site.css                Shared styles for home, Research and Apps
assets/*.png                   App icons
tools/publish_report.py        Copies a report into research/<slug>/
tools/build_icons.py           Builds the mark and every icon file from it
favicon.svg, favicon.ico, apple-touch-icon.png    Browser and home-screen icons
assets/logo*.svg, assets/brand/                   The mark and profile pictures
```

Report pages are self-contained HTML with their own styles. The publish script adds a small LeapShell bar to each one (back to Research, language switch) plus description, canonical, hreflang and Open Graph tags, and renders the preview cards.

## Publish or update a report

```
python3 tools/publish_report.py <slug> en=<path/to/report-en.html> zh-CN=<path/to/report-zh.html>
```

- The first edition listed is the default, served at `/research/<slug>/`; the others at `/research/<slug>/<lang>/`.
- Images the report references with a relative `src` (e.g. `images/cover.jpg`, relative to the source HTML) are copied to `research/<slug>/`, JPEGs re-encoded when that makes them smaller, and the page is pointed at the copies, so every edition shares one set.
- Re-run it after every report change. The copies are regenerated from the source, so don't edit them by hand.
- New report: also add an entry to `research/index.html`, and update the "Latest research" block in `index.html`.
- Preview locally with `python3 -m http.server` from the repo root, then open http://localhost:8000.

## Brand mark

The mark is a folded ">": two arms at 45 degrees on a 100-unit grid, the top arm in ink (#0A0A0B, or the page text colour) and the bottom arm in amber (#FF8A1F). Browser-tab icons sit on a white rounded square. The geometry lives in `tools/build_icons.py`; change it there and run `python3 tools/build_icons.py` to regenerate every icon file, then re-run `publish_report.py` so report pages and preview cards pick it up. The site headers inline the same two polygons.
