#!/usr/bin/env python3
"""Copy a self-contained research report into the site under /research/<slug>/.

Usage:
  python3 tools/publish_report.py <slug> <lang>=<report.html> [<lang>=<report.html> ...] [--no-og]

The first edition listed is the default and is served at /research/<slug>/.
Each further edition is served at /research/<slug>/<short-lang>/ (e.g. zh-CN -> /zh/).

For each edition the script:
  - adds description, canonical, hreflang, Open Graph and Twitter card tags to <head>
  - adds a small LeapShell bar (back to Research + language switch) to the top of the rail
  - copies local images the report references (src="images/...") to research/<slug>/,
    re-encoding JPEGs when that makes them smaller, and points the page at the copies
  - writes research/<slug>/[<short-lang>/]index.html
  - renders a 1200x630 social card (og.png / og-<short-lang>.png) with headless Chrome

The source file is never modified. Re-run after every report update; the output is
regenerated from scratch, so never hand-edit the copied report.
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

SITE = "https://leapshell.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

UI = {
    "en": {"research": "Research", "label": "EN", "locale": "en_US",
           "card": "LeapShell Research"},
    "zh": {"research": "研究", "label": "中文", "locale": "zh_CN",
           "card": "LeapShell 研究"},
}
MARK = ('<svg viewBox="0 0 100 100" aria-hidden="true">'
        '<polygon points="58,50 80,50 46,84 24,84" fill="#FF8A1F"/>'
        '<polygon points="24,16 46,16 80.6,50.6 58.6,50.6" fill="currentColor"/></svg>')
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def short(lang):
    return lang.split("-")[0].lower()


def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def pick(pattern, src, default=""):
    m = re.search(pattern, src, re.S)
    return text(m.group(1)) if m else default


def read_meta(src):
    meta = re.search(r'<div class="meta">(.*?)</div>', src, re.S)
    spans = re.findall(r"<span>(.*?)</span>", meta.group(1), re.S) if meta else []
    return {
        "lang": re.search(r'<html[^>]*lang="([^"]+)"', src).group(1),
        "title": pick(r"<title>(.*?)</title>", src),
        "deck": pick(r'<blockquote class="deck">(.*?)</blockquote>', src),
        "kicker": pick(r'<div class="kicker">(.*?)</div>', src).split(" · ")[0],
        "asof": pick(r'class="asof">(.*?)<', src),
        "spans": [text(s) for s in spans if "asof" not in s],
    }


def edition_path(slug, lang, is_default):
    return f"/research/{slug}/" if is_default else f"/research/{slug}/{short(lang)}/"


def og_name(lang, is_default):
    return "og.png" if is_default else f"og-{short(lang)}.png"


def fmt_date(asof, lang):
    y, m, d = (int(x) for x in asof.split("-"))
    return f"{y} 年 {m} 月 {d} 日" if short(lang) == "zh" else f"{MONTHS[m - 1]} {d}, {y}"


def head_tags(slug, info, editions):
    esc = lambda s: html.escape(s, quote=True)
    url = SITE + info["path"]
    lines = [
        '<link rel="icon" href="/favicon.ico" sizes="32x32">',
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        f'<meta name="description" content="{esc(info["deck"])}">',
        f'<link rel="canonical" href="{url}">',
    ]
    for e in editions:
        lines.append(f'<link rel="alternate" hreflang="{e["lang"]}" href="{SITE + e["path"]}">')
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{SITE + editions[0]["path"]}">')
    ui = UI[short(info["lang"])]
    lines += [
        '<meta property="og:type" content="article">',
        '<meta property="og:site_name" content="LeapShell">',
        f'<meta property="og:title" content="{esc(info["title"])}">',
        f'<meta property="og:description" content="{esc(info["deck"])}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{SITE}/research/{slug}/{info["og"]}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:locale" content="{ui["locale"]}">',
        f'<meta property="article:published_time" content="{info["asof"]}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(info["title"])}">',
        f'<meta name="twitter:description" content="{esc(info["deck"])}">',
        f'<meta name="twitter:image" content="{SITE}/research/{slug}/{info["og"]}">',
    ]
    return "\n".join(lines)


BAR_CSS = """<style>
/* LeapShell site bar, added on publish */
.ls-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .55rem .75rem;
  padding: 0 1.25rem 1rem; margin-bottom: 1rem; border-bottom: 1px solid var(--line); }
.ls-crumb { font-size: .8rem; color: var(--ink-3); white-space: nowrap; }
.rail .ls-bar a { display: inline; padding: 0; border: 0; font-size: .8rem; color: var(--ink-2); white-space: nowrap; }
.rail .ls-bar a:hover { background: none; color: var(--ink); text-decoration: underline; }
.rail .ls-bar a.ls-home { font-weight: 700; color: var(--ink); }
.ls-home svg { width: 15px; height: 15px; vertical-align: -3px; margin-right: 5px; }
.ls-lang { display: flex; gap: .2rem; font: 500 .72rem var(--mono); }
.rail .ls-lang a, .ls-lang span { font: inherit; padding: .18rem .45rem; border-radius: 4px; }
.ls-lang span[aria-current] { background: var(--ink); color: var(--bg); }
@media (max-width: 900px) { .ls-bar { padding: 0 16px .75rem; margin-bottom: .6rem; } }
@media print { .ls-bar { display: none; } }
</style>"""


def bar_html(info, editions):
    ui = UI[short(info["lang"])]
    langs = []
    for e in editions:
        lab = UI[short(e["lang"])]["label"]
        if e["lang"] == info["lang"]:
            langs.append(f'<span aria-current="true">{lab}</span>')
        else:
            langs.append(f'<a href="{e["path"]}" hreflang="{e["lang"]}" lang="{e["lang"]}">{lab}</a>')
    lang_html = f'<div class="ls-lang">{"".join(langs)}</div>' if len(editions) > 1 else ""
    return (f'\n  <div class="ls-bar"><span class="ls-crumb"><a class="ls-home" href="/">{MARK}LeapShell</a> / '
            f'<a href="/research/">{ui["research"]}</a></span>{lang_html}</div>')


CARD = """<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500&family=JetBrains+Mono:wght@500;600&family=Newsreader:opsz,wght@6..72,600&display=swap">
<style>
html,body{{margin:0;width:1200px;height:630px;background:#FFFFFF;color:#0A0A0B;overflow:hidden}}
body{{box-sizing:border-box;padding:64px 72px;display:flex;flex-direction:column;justify-content:space-between;
  font-family:"Inter",-apple-system,"PingFang SC",sans-serif}}
.top{{display:flex;align-items:center;gap:4px;margin-left:-10px;font:600 20px "JetBrains Mono",ui-monospace,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#58585D}}
.top svg{{width:46px;height:46px;color:#0A0A0B}}
h1{{font-family:"Newsreader",Georgia,"PingFang SC",serif;font-weight:600;font-size:{size}px;line-height:1.02;
  letter-spacing:-.02em;margin:0 0 26px;max-width:1000px}}
p{{font-size:34px;line-height:1.3;color:#3d3d42;margin:0;max-width:960px;border-left:6px solid #0A0A0B;padding-left:24px}}
.foot{{display:flex;justify-content:space-between;font:500 22px "JetBrains Mono",ui-monospace,Menlo,monospace;color:#58585D;
  border-top:2px solid #E5E5E8;padding-top:22px}}
</style></head><body>
<div class="top">{mark}<span>{card}</span></div>
<div><h1>{title}</h1><p>{deck}</p></div>
<div class="foot"><span>{foot}</span><span>leapshell.com</span></div>
</body></html>"""


JPEG_QUALITY = "82"
COPIED = set()  # assets already copied in this run (shared by all editions)


def copy_assets(slug, src_html, src_dir):
    """Copy relative src="..." images next to the report and rewrite them to absolute site paths."""
    def repl(m):
        rel = m.group(2)
        src = os.path.normpath(os.path.join(src_dir, rel))
        if not os.path.isfile(src):
            sys.exit(f"Missing asset referenced by the report: {src}")
        dest = os.path.join(ROOT, "research", slug, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if dest not in COPIED:
            shutil.copyfile(src, dest)
            if rel.lower().endswith((".jpg", ".jpeg")) and shutil.which("sips"):
                tmp = dest + ".tmp.jpg"
                subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", JPEG_QUALITY, src, "--out", tmp],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.getsize(tmp) < os.path.getsize(dest):
                    os.replace(tmp, dest)
                else:
                    os.remove(tmp)
            COPIED.add(dest)
            print(f"  asset {os.path.relpath(dest, ROOT)}  ({os.path.getsize(dest) // 1024} KB)")
        return f'{m.group(1)}/research/{slug}/{rel}"'

    return re.sub(r'(\bsrc=")(?!https?:|//|/|data:)([^"]+)"', repl, src_html)


def render_card(info, out_png):
    if not os.path.exists(CHROME):
        print(f"  ! Chrome not found, skipped {out_png}")
        return
    ui = UI[short(info["lang"])]
    sources = next((s for s in info["spans"] if re.search(r"\d+\s*(sources|个来源)", s)), "")
    size = 94 if len(info["title"]) <= 34 else 76
    foot = " · ".join(p for p in (info["kicker"], fmt_date(info["asof"], info["lang"]), sources) if p)
    page = CARD.format(lang=info["lang"], card=ui["card"], mark=MARK, title=html.escape(info["title"]),
                       deck=html.escape(info["deck"]), foot=html.escape(foot), size=size)
    with tempfile.TemporaryDirectory() as tmp:
        card = os.path.join(tmp, "card.html")
        with open(card, "w") as f:
            f.write(page)
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--window-size=1200,630",
                        "--virtual-time-budget=4000", f"--screenshot={out_png}", "file://" + card],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"  card  {os.path.relpath(out_png, ROOT)}")


def main(argv):
    make_og = "--no-og" not in argv
    args = [a for a in argv if a != "--no-og"]
    if len(args) < 2 or not all("=" in a for a in args[1:]):
        sys.exit(__doc__)
    slug = args[0]
    editions = []
    for i, pair in enumerate(args[1:]):
        lang, path = pair.split("=", 1)
        path = os.path.expanduser(path)
        src = open(path, encoding="utf-8").read()
        info = read_meta(src)
        src = copy_assets(slug, src, os.path.dirname(os.path.abspath(path)))
        if info["lang"] != lang:
            sys.exit(f"{path}: <html lang> is {info['lang']!r}, expected {lang!r}")
        if short(lang) not in UI:
            sys.exit(f"No UI strings for language {lang!r}; add it to UI.")
        info.update(src=src, path=edition_path(slug, lang, i == 0), og=og_name(lang, i == 0))
        editions.append(info)

    for info in editions:
        out = info["src"]
        out = re.sub(r'(<meta name="viewport"[^>]*>)', lambda m: m.group(1) + "\n" + head_tags(slug, info, editions), out, count=1)
        out = out.replace("</head>", BAR_CSS + "\n</head>", 1)
        out, n = re.subn(r'(<aside class="rail">)', lambda m: m.group(1) + bar_html(info, editions), out, count=1)
        if n != 1:
            sys.exit("Could not find <aside class=\"rail\"> in the report.")
        dest_dir = os.path.join(ROOT, info["path"].strip("/"))
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, "index.html")
        with open(dest, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"  page  {os.path.relpath(dest, ROOT)}  ->  {SITE}{info['path']}")
        if make_og:
            render_card(info, os.path.join(ROOT, "research", slug, info["og"]))


if __name__ == "__main__":
    main(sys.argv[1:])
