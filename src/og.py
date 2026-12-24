"""OG image and touch icon for The Animatronic, taken from the built front page. Run after build.py; needs playwright."""
import pathlib, re, sys
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent.parent
page = (OUT / "index.html").read_text(encoding="utf-8")
css = "\n".join(re.findall(r"<style>(.*?)</style>", page, re.S)).replace("url(/fonts/", f"url({OUT.as_uri()}/fonts/")
bot = re.search(r'<svg class="bot".*?</svg>', page, re.S).group(0)
n = sys.argv[1] if len(sys.argv) > 1 else ""
card = f"""<!doctype html><meta charset=utf-8><style>{css}
body{{margin:0;width:1200px;height:630px;overflow:hidden;background:linear-gradient(#ffb81c 0 36%,#f2701d 36% 68%,#b83208 68%)}}
.pan{{position:absolute;right:0;top:0;width:470px;height:630px;background:#2f6f70;border-left:12px solid #2a0710;overflow:hidden}}.pan .spot{{width:120%;bottom:-20%}}
.pan .drape{{width:44px}}.pan .bot{{position:absolute;left:20px;bottom:14px;width:430px}}
h1.t{{font:400 97px/1 Shrikhand;color:#fff6ea;-webkit-text-stroke:8px #2a0710;paint-order:stroke fill;text-shadow:5px 7px 0 #2a0710;margin:0;position:absolute;left:40px;top:170px;white-space:nowrap}}h1.t i{{font-style:normal;font-size:72px;display:block;margin-bottom:4px}}
.b{{position:absolute;left:44px;bottom:40px;font:500 27px/1 'DM Mono';color:#fff6ea}}</style>
<h1 class=t><i>The</i>Animatronic</h1><p class=b>animatronic.cold.fyi{f" - {n} sources" if n else ""}</p>
<div class=pan><div class=spot></div><div class="drape l"></div><div class="drape r"></div><div class="stage-x on-arml on-headr on-mouth">{bot}</div></div>"""
icon = f"""<!doctype html><style>{css} body{{margin:0;width:180px;height:180px;overflow:hidden;background:#ffb81c}}.bot{{position:absolute;width:330px;left:-75px;top:-4px}}</style>{bot}"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for html, w, h, name in ((card, 1200, 630, "og.png"), (icon, 180, 180, "apple-touch-icon.png")):
        f = OUT / "_og.html"; f.write_text(html, encoding="utf-8")
        g = b.new_page(viewport={"width": w, "height": h}); g.goto(f.as_uri()); g.wait_for_timeout(500); g.screenshot(path=str(OUT / name)); f.unlink()
    b.close()
print("og ok")
