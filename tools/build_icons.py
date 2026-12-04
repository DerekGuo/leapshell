#!/usr/bin/env python3
"""Build the LeapShell mark (the folded ">") and every icon file derived from it.

Usage:
  python3 tools/build_icons.py

Writes:
  assets/logo.svg              mark for light backgrounds (ink + amber), no background
  assets/logo-on-dark.svg      mark for dark backgrounds (light + amber), no background
  favicon.svg                  browser tab icon: mark on a white rounded square
  favicon.ico                  16, 32 and 48 px PNGs of the same, for older browsers
  apple-touch-icon.png         180 px, white, full bleed (iOS rounds the corners)
  assets/brand/profile-light.png, profile-dark.png   1024 px profile pictures
  assets/og-site.png           1200x630 social card for the home, Research and Apps pages

Needs Google Chrome (headless screenshots) and macOS `sips` (resizing).
"""
import os
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK = "#0A0A0B"
LIGHT = "#F5F5F6"
AMBER = "#FF8A1F"

# Geometry on a 100-unit grid. Two arms at 45 degrees, 22 units wide, meeting on the
# centre line. The top arm runs 0.6 units past the fold and is drawn last, so no
# hairline seam shows between the two tones at small sizes.
BOTTOM = "58,50 80,50 46,84 24,84"
TOP = "24,16 46,16 80.6,50.6 58.6,50.6"
CENTRE = (52, 50)  # centre of the mark's bounding box


def mark(top_fill, scale=1.0):
    cx, cy = CENTRE
    return (f'<g transform="translate(50 50) scale({scale}) translate({-cx} {-cy})">'
            f'<polygon points="{BOTTOM}" fill="{AMBER}"/>'
            f'<polygon points="{TOP}" fill="{top_fill}"/></g>')


def svg(body, bg=None, rx=0):
    rect = f'<rect width="100" height="100" rx="{rx}" fill="{bg}"/>' if bg else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{rect}{body}</svg>\n'


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    print("  wrote", rel)


def shoot(html, w, h, out):
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "page.html")
        with open(page, "w") as f:
            f.write(html)
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--default-background-color=00000000",
                        f"--window-size={w},{h}", "--virtual-time-budget=4000",
                        f"--screenshot={out}", "file://" + page],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def page_for(svg_text, size):
    return (f'<!doctype html><html><head><style>html,body{{margin:0;background:transparent}}'
            f'svg{{display:block;width:{size}px;height:{size}px}}</style></head><body>{svg_text}</body></html>')


def resize(src, size, out):
    subprocess.run(["sips", "-z", str(size), str(size), src, "--out", out],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def write_ico(pngs, out):
    data = [open(p, "rb").read() for _, p in pngs]
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries = b""
    for (size, _), blob in zip(pngs, data):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    with open(out, "wb") as f:
        f.write(header + entries + b"".join(data))
    print("  wrote", os.path.relpath(out, ROOT))


OG_SITE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@900&family=Inter:wght@400&family=Newsreader:ital,opsz,wght@0,6..72,500;1,6..72,400&display=swap">
<style>
html,body{{margin:0;width:1200px;height:630px;background:#FFFFFF;color:#0A0A0B;overflow:hidden}}
body{{box-sizing:border-box;padding:56px 80px 52px;display:flex;flex-direction:column;justify-content:space-between;
  font-family:"Inter",-apple-system,sans-serif}}
.lock{{display:flex;align-items:center;gap:4px;margin-left:-16px}}
.lock svg{{width:72px;height:72px}}
.word{{font-family:"Archivo",-apple-system,sans-serif;font-weight:900;font-size:40px;letter-spacing:-.01em}}
h1{{font-family:"Newsreader",Georgia,serif;font-weight:500;font-size:92px;line-height:.98;letter-spacing:-.03em;margin:0 0 24px}}
h1 em{{font-style:italic;font-weight:400}} h1 .dot{{color:#FF8A1F}}
p{{font-size:28px;line-height:1.4;color:#58585D;margin:0;max-width:900px}}
.foot{{font:500 22px ui-monospace,Menlo,monospace;color:#58585D;border-top:2px solid #E5E5E8;padding-top:22px}}
</style></head><body>
<div class="lock">{mark}<span class="word">LeapShell</span></div>
<div><h1>Look closely.<br><em>Then leap<span class="dot">.</span></em></h1>
<p>We study how technology is reshaping commerce, in depth and with every number sourced. Then we build small apps that each solve one real problem.</p></div>
<div class="foot">leapshell.com</div>
</body></html>"""


def main():
    write("assets/logo.svg", svg(mark(INK)))
    write("assets/logo-on-dark.svg", svg(mark(LIGHT)))
    favicon = svg(mark(INK, 1.08), bg="#FFFFFF", rx=22)
    write("favicon.svg", favicon)

    with tempfile.TemporaryDirectory() as tmp:
        big = os.path.join(tmp, "favicon-1024.png")
        shoot(page_for(favicon, 1024), 1024, 1024, big)
        pngs = []
        for size in (16, 32, 48):
            out = os.path.join(tmp, f"favicon-{size}.png")
            resize(big, size, out)
            pngs.append((size, out))
        write_ico(pngs, os.path.join(ROOT, "favicon.ico"))

        touch = os.path.join(tmp, "touch-1024.png")
        shoot(page_for(svg(mark(INK, 0.95), bg="#FFFFFF"), 1024), 1024, 1024, touch)
        resize(touch, 180, os.path.join(ROOT, "apple-touch-icon.png"))
        print("  wrote apple-touch-icon.png")

    os.makedirs(os.path.join(ROOT, "assets/brand"), exist_ok=True)
    shoot(page_for(svg(mark(INK, 0.86), bg="#FFFFFF"), 1024), 1024, 1024,
          os.path.join(ROOT, "assets/brand/profile-light.png"))
    print("  wrote assets/brand/profile-light.png")
    shoot(page_for(svg(mark(LIGHT, 0.86), bg=INK), 1024), 1024, 1024,
          os.path.join(ROOT, "assets/brand/profile-dark.png"))
    print("  wrote assets/brand/profile-dark.png")

    inline = svg(mark(INK)).replace('<svg xmlns="http://www.w3.org/2000/svg" ', "<svg ")
    shoot(OG_SITE.format(mark=inline), 1200, 630, os.path.join(ROOT, "assets/og-site.png"))
    print("  wrote assets/og-site.png")


if __name__ == "__main__":
    main()
