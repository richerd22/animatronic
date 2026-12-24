#!/usr/bin/env python3
"""Build animatronic.cold.fyi - The Animatronic, a cited guide to robot bands, theme park figures and film creatures.

    python3 build.py            # writes the site to OUT
    STRICT=1 python3 build.py   # also fails on [[GAP:]] markers or unknown footnote keys

Inputs (R = the report folder):
  R/parts/NN-slug.md     one section each, starting "## Title"; footnotes as [^key]
  R/frag/*-sources.tsv   key <TAB> Publisher: Title <TAB> URL
  R/frag/*-glossary.json, *-timeline.json, *-faq.json, *-resources.json
  R/frag/*-figures.json, *-numbers.json (see DATASETS for fields)
  R/quiz.json, R/seo.json, R/gaps.json, R/corrections.json (optional)
Outputs: hub, one page per section, /all/, /figures/, /numbers/, /about/, /timeline/, /glossary/, /sources/, /corrections/, 404,
sitemap.xml, robots.txt, llms.txt, CNAME, favicon, and JSON copies of every dataset (AX).
"""
import glob, html, json, math, os, re, sys, datetime
import markdown
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meta_pixel  # noqa: E402
import about_note  # noqa: E402
META_PIXEL = "2368576097306858"  # cold.fyi Deep Dives pixel; footer note links thirdpolararch.com/privacy

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.environ.get("ANIMATRONIC_REPORT", "src/content")
OUT = os.environ.get("ANIMATRONIC_OUT", ".")
DOMAIN = "animatronic.cold.fyi"
SITE = f"https://{DOMAIN}"
NAME = "The Animatronic"
NO = 43
PUBLISHED = "2026-12-24"
STRICT = os.environ.get("STRICT") == "1"
E = lambda s: html.escape(str(s), quote=True)


def J(p, default=None):
    p = os.path.join(R, p)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


# ------------------------------------------------------------ sources
src, clash = {}, []
for f in sorted(glob.glob(f"{R}/frag/*-sources.tsv")):
    for ln in open(f, encoding="utf-8"):
        parts = ln.rstrip("\n").split("\t")
        if len(parts) < 3 or not parts[0].strip():
            continue
        k, t, u = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if k in src and src[k][1] != u:
            clash.append(k)
        src.setdefault(k, (t, u))


def jl(pattern):
    out = []
    for f in sorted(glob.glob(f"{R}/frag/{pattern}")):
        try:
            out += json.load(open(f, encoding="utf-8"))
        except Exception as ex:
            sys.exit(f"bad json {f}: {ex}")
    return out


glossary = sorted({g["term"].lower(): g for g in jl("*-glossary.json")}.values(), key=lambda g: g["term"].lower())
timeline = sorted(jl("*-timeline.json"), key=lambda t: str(t.get("date", "")))
resources = jl("*-resources.json")
DATASETS = [
    {"key": "figures", "glob": "*-figures.json", "slug": "figures", "title": "Animatronics and automata, by name",
     "desc": "{n} named figures, creatures, bands and shows from 1206 to 2026, with who built each one and where it is or was.",
     "kick": "The cast", "head": "{n} figures", "note": "", "chip": "kind", "yk": "year",
     "name": "name", "sub": ["where", "year"], "cols": [("Kind", "kind"), ("Made by", "maker"), ("Notes", "detail")], "ph": "Lincoln, shark, 1980...", "more": ("disney", "the chapter on who invented the animatronic")},
    {"key": "numbers", "glob": "*-numbers.json", "slug": "numbers", "title": "Animatronics in numbers: prices, sizes and movements",
     "desc": "{n} documented figures, from the 1,344 horsehairs in a robot violin bow to what a dinosaur costs, each with who says so.",
     "kick": "The spec sheet", "head": "{n} numbers", "note": "Prices are in the money of their year.", "chip": "kind", "yk": "year",
     "name": "name", "sub": ["year"], "cols": [("Kind", "kind"), ("Figure", "figure"), ("Who says so", "detail")], "ph": "Dinosaur, price, Kong...", "more": ("now", "the chapter on who builds them and what they cost")},
]
LABELS = {"figures": "named machines", "numbers": "numbers"}
PARTS = {}
for d in DATASETS:
    d["rows"] = jl(d["glob"])
    _yk = d["yk"]
    d["rows"] = [{k: v for k, v in r.items() if str(v).strip().lower() != "not stated"} for r in d["rows"]]
    d["rows"] = sorted(d["rows"], key=lambda r: ((re.findall(r"\d{4}", str(r.get(_yk) or "")) or ["9999"])[0], r.get(d["name"], "")))
quiz = J("quiz.json", [])
seo = J("seo.json", {})
gaps = J("gaps.json", [])
corrections = J("corrections.json", [])

# ------------------------------------------------------------ parts
parts = sorted(glob.glob(f"{R}/parts/*.md"))
lede_md = open(parts[0], encoding="utf-8").read()
sections = []
for p in parts[1:]:
    md = open(p, encoding="utf-8").read()
    md = re.sub(r"^\[\[DIAGRAM-IDEA:.*?\]\]\s*$", "", md, flags=re.M)
    md = re.sub(r"^\[\^[^\]]+\]:.*$", "", md, flags=re.M)
    m = re.match(r"\s*##\s+(.+)", md)
    if not m:
        sys.exit(f"{p}: must start with '## Title'")
    slug = re.sub(r"^\d+-", "", os.path.basename(p)[:-3])
    sections.append({"slug": slug, "title": m.group(1).strip(), "md": md[m.end():].strip(), "file": os.path.basename(p)})
SLUGS = [s["slug"] for s in sections]
faq_by_slug = {}
for f in sorted(glob.glob(f"{R}/frag/*-faq.json")):
    for x in json.load(open(f, encoding="utf-8")):
        if x.get("section"):
            faq_by_slug.setdefault(x["section"], []).append(x)

# ------------------------------------------------------------ footnotes: numbered globally by first use
order, missing = {}, set()


def num(k):
    if k not in src:
        missing.add(k)
        return None
    u = src[k][1]
    if u not in order:
        order[u] = (len(order) + 1, k)
    return order[u][0]


def footnotes(md, page_refs):
    def rep(m):
        n = num(m.group(1))
        if n is None:
            return ""
        page_refs.add(n)
        return f'<sup class="fn"><a href="#src-{n}" data-n="{n}">{n}</a></sup>'
    return re.sub(r"\[\^([A-Za-z0-9_.:-]+)\]", rep, md)


MDX = markdown.Markdown(extensions=["tables", "sane_lists", "attr_list"])


def mdhtml(s):
    MDX.reset()
    return MDX.convert(s)


def heading_ids(h):
    used = set()

    def rep(m):
        lvl, txt = m.group(1), m.group(2)
        base = re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", txt).lower()).strip("-")[:70] or "h"
        sid, i = base, 2
        while sid in used:
            sid, i = f"{base}-{i}", i + 1
        used.add(sid)
        return f'<h{lvl} id="{sid}">{txt}<a class="anchor" href="#{sid}" aria-label="Link to this">#</a></h{lvl}>'
    return re.sub(r"<h([34])>(.*?)</h\1>", rep, h)


SHORT_RE = re.compile(r"^\*\*The short version:\*\*\s*(.+?)\n\n", re.S)

# ------------------------------------------------------------ modules
def mod(kicker, title, intro, inner, id_=""):
    return (f'<section class="mod"{f" id={chr(34)}{id_}{chr(34)}" if id_ else ""}><div class="mod-head"><p class="kick">{E(kicker)}</p><h3>{E(title)}</h3>'
            f'{f"<p>{E(intro)}</p>" if intro else ""}</div>{inner}</section>')


def js_json(o):
    return json.dumps(o, ensure_ascii=False).replace("</", "<\\/")


def srcu(u):
    return f' <a class="s" href="{E(u)}" rel="noopener" target="_blank">source</a>' if u else ""


def _tbl(id_, cols, rows, search, placeholder, chip_attr=None, chip_vals=None):
    chips = ""
    if chip_vals:
        chips = ('<div class="chips" role="group" aria-label="Filter"><button type="button" data-k="" aria-pressed="true">All</button>'
                 + "".join(f'<button type="button" data-k="{E(v)}" aria-pressed="false">{E(v)}</button>' for v in chip_vals) + "</div>")
    return (f'<div class="tools"><label class="sr" for="{id_}-q">Search</label><input id="{id_}-q" type="search" placeholder="{E(placeholder)}" autocomplete="off">{chips}<span class="cnt" id="{id_}-cnt"></span></div>'
            f'<div class="tbl"><table class="dc"><thead><tr>' + "".join(f"<th>{E(c)}</th>" for c in cols) + f'</tr></thead><tbody id="{id_}-list">{rows}</tbody></table></div>')


def m_dataset(d):
    rows = d["rows"]
    if not rows:
        return ""
    chips = []
    if d["chip"]:
        for r in rows:
            v = r.get(d["chip"])
            if v and v not in chips:
                chips.append(v)
    def cell(v):
        v = str(v or "")
        if v.startswith("http"):
            host = re.sub(r"^https?://(www\.)?", "", v).split("/")[0]
            return f'<a href="{E(v)}" rel="noopener">{E(host)}</a>'
        return E(v)
    def status(v):
        c = re.sub(r"[^a-z]", "", str(v).lower().split(" ")[0])
        return f'<span class="st {c}">{E(v)}</span>' if v else ""
    body = ""
    for r in rows:
        srch = " ".join(str(r.get(k, "")) for k in [d["name"]] + d["sub"] + [c for _, c in d["cols"]]).lower()
        sub = " · ".join(E(r[k]) for k in d["sub"] if r.get(k))
        cells = "".join(f'<td data-l="{E(d["cols"][i][0])}">{status(r.get(c, "")) if c in ("kind",) else cell(r.get(c, ""))}{srcu(r.get("source_url")) if i == len(d["cols"]) - 1 else ""}</td>' for i, (_, c) in enumerate(d["cols"]))
        body += f'<tr data-k="{E(r.get(d["chip"], "")) if d["chip"] else ""}" data-s="{E(srch)}"><td class="nm">{E(r.get(d["name"], ""))}' + (f'<br><span class="ex">{sub}</span>{srcu(r.get("origin_url")).replace(">source<", ">origin<")}' if sub else "") + f"</td>{cells}</tr>"
    head_cols = [d["head"].split(" ", 1)[1].capitalize().split(" ")[0]] if False else [""]
    first = {"figures": "Name", "numbers": "What"}[d["key"]]
    return mod(d["kick"], d["head"].format(n=len(rows)), d["note"], _tbl({"figures": "fi", "numbers": "nu"}[d["key"]], [first] + [h for h, _ in d["cols"]], body, True, d["ph"], "k" if chips else None, chips), d["key"])


def m_timeline():
    eras = []
    for t in timeline:
        if t.get("era") and t["era"] not in eras:
            eras.append(t["era"])
    items = "".join(f'<li data-era="{E(t.get("era", ""))}"><span class="d">{E(t["date"])}</span><b>{E(t["label"])}</b> {E(t.get("detail", ""))}{srcu(t.get("source_url"))}</li>' for t in timeline)
    seg = '<div class="chips" role="group" aria-label="Era"><button type="button" data-era="" aria-pressed="true">All</button>' + "".join(f'<button type="button" data-era="{E(x)}" aria-pressed="false">{E(x)}</button>' for x in eras) + "</div>"
    return mod("Timeline", f"{len(timeline)} dates", "", seg + f'<ol class="tl" id="tl-list">{items}</ol>', "timeline")


def m_glossary():
    items = "".join(f'<li id="term-{E(re.sub(r"[^a-z0-9]+", "-", g["term"].lower()).strip("-"))}" data-s="{E((g["term"] + " " + g.get("definition", "")).lower())}"><dfn>{E(g["term"])}</dfn> {E(g.get("definition", ""))}'
                    + (f' <a class="s" href="/{E(g["section"])}/">read more</a>' if g.get("section") in SLUGS else "") + "</li>" for g in glossary)
    return mod("Glossary", f"{len(glossary)} terms of art", "", f'<div class="tools"><label class="sr" for="gl-q">Search the glossary</label><input id="gl-q" type="search" placeholder="Cam, compliance..." autocomplete="off"></div><ul class="gl" id="gl-list">{items}</ul>', "glossary")


def m_resources():
    items = "".join(f'<li><a href="{E(r["url"])}" rel="noopener" target="_blank">{E(r["title"])}</a> - {E(r.get("why", ""))}</li>' for r in resources)
    return mod("Further", "Where to go next", "", f'<ul class="res">{items}</ul>', "resources")


def m_quiz():
    if not quiz:
        return ""
    return mod("Test yourself", f"{len(quiz)} questions", "", f'<div id="quiz"></div><script type="application/json" id="quiz-data">{js_json(quiz)}</script>', "quiz")


def m_gaps():
    items = "".join(f"<li>{E(g)}</li>" for g in gaps) or "<li>None listed.</li>"
    return mod("Still unconfirmed", f"{len(gaps)} open questions", "Know the answer? hello@thirdpolararch.com", f"<ul>{items}</ul>", "gaps")


MODULES = {**{d["key"]: (lambda d=d: m_dataset(d)) for d in DATASETS}, "timeline": m_timeline, "glossary": m_glossary, "resources": m_resources, "quiz": m_quiz, "gaps": m_gaps}


def modules(h):
    def rep(m):
        k = m.group(1).strip().lower()
        if k not in MODULES:
            sys.exit(f"unknown module {k}")
        return MODULES[k]()
    h = re.sub(r"<p>\[\[MODULE:([A-Za-z]+)\]\]</p>", rep, h)
    return re.sub(r"\[\[MODULE:([A-Za-z]+)\]\]", rep, h)


# ------------------------------------------------------------ render sections
gap_left = []
for s in sections:
    refs = set()
    md = s["md"]
    m = SHORT_RE.match(md + "\n\n")
    s["short"] = re.sub(r"\[\^[^\]]+\]", "", m.group(1)).strip() if m else ""
    for g in re.findall(r"\[\[GAP:(.*?)\]\]", md):
        gap_left.append((s["slug"], g))
    md = re.sub(r"^\[\[GAP:.*?\]\]\s*$", "", md, flags=re.M)
    md = footnotes(md, refs)
    h = mdhtml(md)
    h = h.replace("<p><strong>The short version:</strong>", '<p class="short"><strong>The short version:</strong>', 1)
    h = heading_ids(h)
    h = modules(h)
    s["html"], s["refs"] = h, sorted(refs)
    s["words"] = len(re.sub(r"<[^>]+>", " ", h).split())
    s["mins"] = max(1, round(s["words"] / 230))
    s["h3"] = re.findall(r'<h3 id="([^"]+)">(.*?)<a class="anchor"', h)
lede_refs = set()
lede_md = footnotes(re.sub(r"^#\s+.*\n", "", lede_md, count=1), lede_refs)
lede_html = modules(mdhtml(lede_md))
home_lede = lede_html.replace('href="#src-', 'href="/sources/#src-')  # the front page has no source list of its own
if missing:
    msg = "unknown footnote keys: " + ", ".join(sorted(missing))
    if STRICT:
        sys.exit(msg)
    print("WARN", msg)
if gap_left and STRICT:
    sys.exit("GAP markers left: " + "; ".join(f"{a}: {b}" for a, b in gap_left))
nsrc = {n: (k, src[k]) for u, (n, k) in order.items()}
WORDS = sum(s["words"] for s in sections) + len(re.sub(r"<[^>]+>", " ", lede_html).split())

# ------------------------------------------------------------ shell
CSS = open(os.path.join(HERE, "style.css"), encoding="utf-8").read()
JS = open(os.path.join(HERE, "app.js"), encoding="utf-8").read()
FONTS = [('Shrikhand', 400, 'normal', 'shrikhand-latin-400-normal'), ('Vollkorn', 400, 'normal', 'vollkorn-latin-400-normal'), ('Vollkorn', 400, 'italic', 'vollkorn-latin-400-italic'), ('Vollkorn', 700, 'normal', 'vollkorn-latin-700-normal'), ('DM Mono', 400, 'normal', 'dm-mono-latin-400-normal'), ('DM Mono', 500, 'normal', 'dm-mono-latin-500-normal')]
FONT_CSS = "".join(f"@font-face{{font-family:'{f}';font-style:{st};font-weight:{w};font-display:swap;src:url(/fonts/{fn}.woff2) format('woff2')}}" for f, w, st, fn in FONTS)
STAMP = datetime.date.fromisoformat(os.environ.get("ANIMATRONIC_UPDATED", PUBLISHED))
UPDATED = STAMP.strftime("%B %Y")


DB_PADS = [(d["slug"], d["key"], {"figures": "The cast, by name", "numbers": "The spec sheet"}[d["key"]]) for d in DATASETS] + [("timeline", "Dates", "Timeline and quiz"), ("glossary", "Terms", "Glossary"), ("all", "All", "Everything on one page")]

def hero():
    return ""


def head(title, desc, path, ld=None, robots="index, follow, max-image-preview:large"):
    canon = SITE + path
    lds = "".join(f'<script type="application/ld+json">{js_json(x)}</script>' for x in (ld or []))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}"><meta name="robots" content="{robots}">
<meta name="theme-color" content="#5c0f1f"><meta property="og:type" content="article"><meta property="og:site_name" content="cold.fyi">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}">
<meta property="og:image" content="{SITE}/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="alternate" type="text/plain" href="/llms.txt" title="llms.txt">
<link rel="preload" href="/fonts/shrikhand-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="/fonts/vollkorn-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<script>try{{var t=localStorage.getItem('animatronic-theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
{lds}<style>{FONT_CSS}{CSS}</style></head><body><a class="skip" href="#main">Skip to the text</a><div class="progress" id="progress" aria-hidden="true"></div>
<header class="mast"><span><a href="https://cold.fyi">cold.fyi</a><span class="sep">/</span><a href="/" class="nm">{NAME}</a></span><button class="theme-btn" id="theme-btn" type="button">Lights down</button></header>
"""


SISTERS = [("organ", "The Organ", "who plays the music at a ballgame"), ("ghostlight", "The Ghost Light", "why theaters are afraid of the dark"), ("announcer", "The Announcer", "the voices of trains, airports and clocks"), ("ringtone", "The Ringtone", "how a phone got its noise"), ("deepdive", "Deepdive", "every deep dive in one pool"), ("click", "The Click", "how music, film and shows keep time"), ("horn", "The Horn", "how horns work and what they mean"), ("mirrorball", "The Mirror Ball", "how mirror balls work"), ("banned", "Banned in Boston", "strange Massachusetts laws, checked"), ("laugh", "The Laugh", "how laugh tracks and audiences work"), ("countdown", "The Countdown", "why we count backward"), ("jingle", "The Jingle", "how radio jingles work"), ("truck", "The Truck", "how ice cream truck music works"), ("testcard", "The Test Card", "what TV showed when nothing was on"), ("chime", "The Chime", "how short sounds work"), ("library", "The Library", "how library music works"), ("hold", "The Hold", "how hold music works"), ("mic", "The Mic", "how microphones work"), ("fog", "The Fog", "how stage fog and haze work"), ("alarm", "The Alarm", "how cities raise the alarm"), ("rider", "The Rider", "what's really in an artist rider"), ("screen", "The Screen", "how screens and show visuals work"), ("tape", "The Tape", "how magnetic tape works"), ("neon", "The Neon", "how signs light up the world"), ("merch", "The Merch", "the band t-shirt economy"), ("split", "The Split", "how a song gets paid"), ("flyer", "The Flyer", "gig posters and party flyers"), ("stack", "The Stack", "how sound systems work"), ("run", "The Run", "how touring works"), ("exit", "The Exit", "the American highway exit and the strip mall"), ("finale", "The Finale", "how fireworks work"), ("beam", "The Beam", "how lasers work"), ("noise", "The Noise", "every sound in a city"), ("wristband", "The Wristband", "how music festivals work"), ("showfile", "The Show File", "how a dance music show is made"), ("flip", "The Flip", "how sampling works"), ("groove", "The Groove", "how a vinyl record is made"), ("radiowheel", "The Radio Wheel", "every GTA radio station, song and talk show"), ("polo", "Polo", "how Coachella works"), ("lastcall", "Last Call", "how nightlife works"),

           ("tickets", "The Ticket", "how a concert ticket gets from artist to fan"), ("airwaves", "The Airwaves", "every radio signal over a city"),
           ("streetcode", "Street Code", "every mark on the street"), ("works", "How a City Works", "the systems under every street"),
           ("penamnesty", "The Pens Went Away", "pharma swag")]


def foot():
    sis = "".join(f'<li><a href="https://{h}.cold.fyi/">{E(n)}</a> <span>- {E(d)}</span></li>' for h, n, d in SISTERS)
    return f"""<footer class="foot"><div class="foot-in"><p class="k">More deep dives from cold.fyi</p><ul class="sis">{sis}</ul>
<p>made with &lt;3 in boston · <a href="https://thirdpolararch.com">Third Polar Arch</a> · Not affiliated with any park, restaurant, studio, company or person named here.
<a href="/corrections/">Corrections</a> · <a href="/sources/">All {len(nsrc)} sources</a> · <a href="/llms.txt">llms.txt</a> · <a href="mailto:hello@thirdpolararch.com?subject=animatronic.cold.fyi">hello@thirdpolararch.com</a></p></div></footer>
<script>{JS}</script></body></html>
"""


def crumbs(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items, 1)]}


def faq_ld(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in qas]}


def article_ld(title, desc, path):
    return {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "url": SITE + path, "inLanguage": "en",
            "datePublished": PUBLISHED, "dateModified": STAMP.isoformat(), "image": SITE + "/og.png",
            "author": {"@type": "Organization", "name": "Third Polar Arch", "url": "https://thirdpolararch.com"},
            "publisher": {"@type": "Organization", "name": "Third Polar Arch", "url": "https://thirdpolararch.com"},
            "isPartOf": {"@type": "CreativeWork", "name": f"{NAME}: robot bands, theme park figures and film creatures", "url": SITE + "/"}}


def _fnc(t):
    return re.sub(r'</sup>(\s*)<sup class="fn">(?!<span class="fc")', lambda m: '</sup>' + m.group(1) + '<sup class="fn"><span class="fc" aria-hidden="true">,</span>', t)


def write(rel, text):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p) or OUT, exist_ok=True)
    if str(rel).endswith(".html"):
        text = _fnc(about_note.inject(meta_pixel.inject(text, META_PIXEL)[0], "animatronic"))
    open(p, "w", encoding="utf-8").write(text)


def refs_list(nums, title="Sources for this chapter"):
    if not nums:
        return ""
    li = "".join(f'<li id="src-{n}" value="{n}"><a href="{E(nsrc[n][1][1])}" rel="noopener" target="_blank">{E(nsrc[n][1][0])}</a></li>' for n in nums)
    return f'<section class="refs"><h2>{E(title)}</h2><ol>{li}</ol></section>'


def tracklist(active=None):
    items = "".join((f'<li class="part"><span>{E(PARTS[s["slug"]])}</span></li>' if s["slug"] in PARTS else "") + f'<li><a href="/{s["slug"]}/"{" aria-current=page class=on" if s["slug"] == active else ""}><span class="tn">{i:02d}</span><span class="tt">{E(s["title"])}</span><span class="td">{s["mins"]} min</span></a></li>' for i, s in enumerate(sections, 1))
    db = "".join(f'<li><a href="/{slug}/"><span class="tn">DB</span><span class="tt">{E(title)}</span><span class="td"></span></a></li>' for slug, lab, title in DB_PADS)
    return f'<nav class="tracks" aria-label="Sections"><p class="sl">Contents</p><ol>{items}{db}</ol></nav>'


# ------------------------------------------------------------ pages
def section_page(i, s):
    prev_s = sections[i - 1] if i else None
    next_s = sections[i + 1] if i + 1 < len(sections) else None
    qas = faq_by_slug.get(s["slug"], [])[:6]
    qa_html = ('<section class="qa"><h2>Quick answers</h2><dl>' + "".join(f'<dt>{E(q["q"])}</dt><dd>{E(q["a"])}</dd>' for q in qas) + "</dl></section>") if qas else ""
    toc = ("<nav class=\"intoc\" aria-label=\"On this page\"><p class=\"k\">In this chapter</p><ol>" + "".join(f'<li><a href="#{a}">{re.sub(r"<[^>]+>", "", t)}</a></li>' for a, t in s["h3"]) + "</ol></nav>") if len(s["h3"]) > 3 else ""
    pn = ('<nav class="pn">' + (f'<a href="/{prev_s["slug"]}/"><span>Previous</span>{E(prev_s["title"])}</a>' if prev_s else '<span></span>')
          + (f'<a class="nx" href="/{next_s["slug"]}/"><span>Next</span>{E(next_s["title"])}</a>' if next_s else '<a class="nx" href="/"><span>Back to</span>The front page</a>') + "</nav>")
    desc = s["short"][:300] or f"{s['title']} - from {NAME}, a cited guide to animatronics."
    ld = [article_ld(s["title"], desc, f"/{s['slug']}/"), crumbs([(NAME, "/"), (s["title"], f"/{s['slug']}/")])] + ([faq_ld(qas)] if qas else [])
    body = f"""<div class="layout">{tracklist(s['slug'])}<main class="col" id="main">
<p class="readmeta"><span class="tn">{i + 1:02d}</span> · about {s['mins']} min · updated {UPDATED}</p>
<h1>{E(s['title'])}</h1>
{toc}
<article>{s['html']}</article>
{qa_html}
<p class="fix"><a href="mailto:hello@thirdpolararch.com?subject=animatronic.cold.fyi%20-%20{E(s['slug'])}">Spot a mistake? Tell us.</a></p>
{pn}
{refs_list(s['refs'])}
</main></div>"""
    write(f"{s['slug']}/index.html", head(f"{s['title']} | {NAME}", desc, f"/{s['slug']}/", ld) + body + foot())


# front page robot: one bit per part, sixteen steps to the tape. slug, label, computer key, the house show
PARTS8 = [("eyes", "Eyes", "1", "................"), ("mouth", "Mouth", "2", "#.##..#.#.##.#.."), ("headl", "Head left", "3", "####........##.."), ("headr", "Head right", "4", "........####...."),
          ("arml", "Left arm", "5", "#...#...#...#..."), ("armr", "Right arm", "6", "..#...#...#...##"), ("body", "Body", "7", "....####....####"), ("foot", "Foot", "8", "#.#.#.#.#.#.#.#.")]
PARTS8[0] = ("eyes", "Eyes", "1", "......#......#..")

ROBOT = """<svg class="bot" id="bot" viewBox="0 0 480 500" role="img" aria-label="A robot walrus in a dinner jacket, holding two maracas">
<g class="p body"><g class="fr"><path d="M240 220V452M146 282H334M200 350H280M166 470V452H314V470" /><rect x="196" y="372" width="16" height="62"/><rect x="268" y="372" width="16" height="62"/><path class="hose" d="M226 318c-60 6-70 60-24 66M254 318c60 6 70 60 24 66"/><circle cx="240" cy="300" r="13"/><circle cx="240" cy="452" r="11"/></g>
<g class="sk"><path fill="#7a4524" d="M240 214c86 0 128 96 122 262H118c-6-166 36-262 122-262z"/><path fill="#12606a" d="M176 236c-46 40-62 130-58 240h84l38-150zM304 236c46 40 62 130 58 240h-84l-38-150z"/><path fill="#fff6ea" d="M190 240h100l-14 80-36 156-36-156z"/><path fill="none" stroke="#e3cfae" stroke-width="5" d="M206 268q8 10 17 0t17 0 17 0 17 0M210 296q8 10 15 0t15 0 15 0 15 0M216 324q8 10 12 0t12 0 12 0 12 0"/><path fill="#b83208" d="M240 262l-44-20v40zM240 262l44-20v40z"/><circle cx="240" cy="262" r="9" fill="#ffb81c"/><circle cx="240" cy="360" r="5" fill="#2a0710"/><circle cx="240" cy="390" r="5" fill="#2a0710"/></g></g>
<g class="p foot"><g class="fr"><path d="M166 470V484H122"/><circle cx="166" cy="474" r="8"/></g><g class="sk"><path fill="#2a0710" d="M190 494H96c0-26 22-34 44-34h50z"/><path fill="#fff6ea" d="M96 494h94v-8H98z"/></g></g>
<g class="fr"><path d="M314 470V484H358"/><circle cx="314" cy="474" r="8"/></g><path class="sk" fill="#2a0710" d="M290 494h94c0-26-22-34-44-34h-50z"/><path class="sk" fill="#fff6ea" d="M290 494h94l-2-8h-92z"/>
<g class="p arml"><g class="fr"><path d="M146 282L92 344 70 276"/><circle cx="146" cy="282" r="11"/><circle cx="92" cy="344" r="9"/><rect x="104" y="296" width="14" height="44" transform="rotate(42 111 318)"/></g><g class="sk"><path fill="none" stroke="#0d4c55" stroke-width="50" stroke-linecap="round" stroke-linejoin="round" d="M146 286L94 340"/><path fill="none" stroke="#7a4524" stroke-width="42" stroke-linecap="round" d="M88 334L72 290"/><path stroke="#fff6ea" stroke-width="10" d="M66 328l44-14"/></g><path stroke="#e3cfae" stroke-width="9" stroke-linecap="round" d="M72 290L60 236"/><ellipse cx="54" cy="206" rx="25" ry="33" transform="rotate(-12 54 206)" fill="#ffb81c"/><path fill="none" stroke="#b83208" stroke-width="7" d="M29 202q26 14 52-6"/></g>
<g class="p armr"><g class="fr"><path d="M334 282L388 344 410 276"/><circle cx="334" cy="282" r="11"/><circle cx="388" cy="344" r="9"/><rect x="362" y="296" width="14" height="44" transform="rotate(-42 369 318)"/></g><g class="sk"><path fill="none" stroke="#0d4c55" stroke-width="50" stroke-linecap="round" stroke-linejoin="round" d="M334 286L386 340"/><path fill="none" stroke="#7a4524" stroke-width="42" stroke-linecap="round" d="M392 334L408 290"/><path stroke="#fff6ea" stroke-width="10" d="M414 328l-44-14"/></g><path stroke="#e3cfae" stroke-width="9" stroke-linecap="round" d="M408 290L420 236"/><ellipse cx="426" cy="206" rx="25" ry="33" transform="rotate(12 426 206)" fill="#ffb81c"/><path fill="none" stroke="#b83208" stroke-width="7" d="M399 196q26 20 52 6"/></g>
<g class="p head"><g class="p jaw"><g class="fr"><path d="M196 194Q240 236 284 194M196 194V176M284 194V176"/></g><g class="sk"><path fill="#5d3119" d="M196 172h88c4 42-20 60-44 60s-48-18-44-60z"/><path fill="#b83208" d="M208 178h64c0 26-14 36-32 36s-32-10-32-36z"/></g></g>
<g class="fr"><ellipse cx="240" cy="128" rx="78" ry="72"/><path d="M162 128H318M240 56V200M240 200V226"/><rect x="172" y="146" width="14" height="40"/><rect x="294" y="146" width="14" height="40"/><path class="hose" d="M179 186c0 30 30 40 50 44M301 186c0 30-30 40-50 44"/><circle cx="162" cy="128" r="8"/><circle cx="318" cy="128" r="8"/></g>
<g class="sk"><path fill="#8d522c" d="M240 44c66 0 98 48 94 98-4 34-26 50-94 50s-90-16-94-50c-4-50 28-98 94-98z"/></g>
<g class="eyes"><circle cx="206" cy="112" r="21" fill="#fff"/><circle cx="274" cy="112" r="21" fill="#fff"/><g id="pup"><circle cx="206" cy="112" r="9" fill="#2a0710"/><circle cx="274" cy="112" r="9" fill="#2a0710"/></g></g>
<g class="sk lids"><path fill="#8d522c" stroke="#5d3119" stroke-width="3" d="M182 88h48v24a24 24 0 0 1-48 0zM250 88h48v24a24 24 0 0 1-48 0z"/></g>
<g class="sk"><path fill="#fff6ea" d="M204 178l10 66 12-64zM276 178l-10 66-12-64z"/><path fill="#c98a55" d="M240 146c12-14 66-10 70 20 2 26-48 34-70 16-22 18-72 10-70-16 4-30 58-34 70-20z"/><ellipse cx="240" cy="144" rx="17" ry="11" fill="#2a0710"/><g fill="#5d3119"><circle cx="196" cy="164" r="3"/><circle cx="210" cy="172" r="3"/><circle cx="212" cy="158" r="3"/><circle cx="284" cy="164" r="3"/><circle cx="270" cy="172" r="3"/><circle cx="268" cy="158" r="3"/></g><path fill="none" stroke="#5d3119" stroke-width="7" stroke-linecap="round" d="M184 82q22-14 42-2M296 82q-22-14-42-2"/><path fill="#b83208" d="M178 52c0-40 124-40 124 0l4 10H174z"/><path fill="#2a0710" d="M170 50h140v12H170z"/><path fill="#ffb81c" d="M296 48l18-34 4 40z"/></g></g>
</svg>"""


def tape():
    rows = ""
    for slug, lab, key, pat in PARTS8:
        cells = "".join(f'<button type="button" class="bit" data-p="{slug}" data-s="{i}" aria-pressed="{"true" if c == "#" else "false"}" aria-label="{E(lab)}, step {i + 1}"></button>' for i, c in enumerate(pat))
        rows += f'<div class="trk"><button type="button" class="valve" data-p="{slug}" data-k="{key}"><kbd>{key}</kbd>{E(lab)}</button><div class="bits">{cells}</div></div>'
    return f'<div class="tape" id="tape" role="group" aria-label="Show tape: eight parts, sixteen steps">{rows}</div>'


def about():
    simple("/about/", "About this site", f"What {NAME} is, how it is sourced, and what to check before relying on it.", about_note.about_html(NAME, "animatronic"), [crumbs([(NAME, "/"), ("About this site", "/about/")])])


def hub():
    t = seo.get("title", f"{NAME}: robot bands, theme park figures and film creatures")
    d = seo.get("description", "")
    stats = (f'<p class="stats"><b>{WORDS:,}</b> words · <b>{len(sections)}</b> sections · <b>{len(nsrc)}</b> sources' + "".join(f' · <b>{len(d["rows"])}</b> {LABELS[d["key"]]}' for d in DATASETS if d["rows"]) + f' · updated {UPDATED}</p>')
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": SITE + "/", "description": d, "inLanguage": "en",
           "publisher": {"@type": "Organization", "name": "Third Polar Arch", "url": "https://thirdpolararch.com"}},
          article_ld(t, d, "/")] + ([faq_ld(seo["faq"])] if seo.get("faq") else [])
    paths = seo.get("paths", [])
    ph = ""
    if paths:
        ph = '<section class="paths"><h2>Where to start</h2><div class="pgrid">' + "".join(
            f'<div class="path"><p class="k">{E(p["who"])}</p><b>{E(p["title"])}</b><p>{E(p["blurb"])}</p>' + " ".join(f'<a href="/{x}/">{E(next((s["title"] for s in sections if s["slug"] == x), x))}</a>' for x in p["slugs"]) + "</div>" for p in paths) + "</div></section>"
    bulbs = '<span class="bulbs" aria-hidden="true">' + "<i></i>" * 24 + "</span>"
    body = f"""<main id="main" class="hub">
<section class="stage" id="house">
<div class="sign"><p class="kicker">cold.fyi deep dive No. {NO}</p><h1 class="title"><span>The</span> Animatronic</h1>{bulbs}</div>
<div class="show"><div class="drape l" aria-hidden="true"></div><div class="drape r" aria-hidden="true"></div><div class="spot" aria-hidden="true"></div>{ROBOT}</div>
<div class="desk"><div class="ctl"><button type="button" class="go" id="go" aria-pressed="false">Run the show</button><button type="button" id="skin" aria-pressed="false">Skin off</button><button type="button" id="dark" aria-pressed="false">Closing time</button><button type="button" id="wipe">Wipe the tape</button></div>
{tape()}<p class="say" id="say" role="status">Hold a valve, or punch your own show into the tape.</p></div>
</section>
<section class="intro"><div><p class="dek">Who built the robots, what moves them, where the pizza band went, and why the yeti stopped.</p>
<div class="cta"><a class="primary" href="/{sections[0]['slug']}/">Start reading</a><a href="/curtain/">Find the last bands</a><a href="/figures/">Meet the cast</a></div></div>{stats}</section>
<section class="lede col">{home_lede}</section>
<section class="back">{tracklist()}</section>
{ph}
</main>"""
    write("index.html", head(t, d, "/", ld) + body + foot())


def all_page():
    allh = "".join(f'<section id="{s["slug"]}" class="allsec"><p class="readmeta">Chapter {i + 1:02d}</p><h1>{E(s["title"])}</h1>{s["html"]}</section>' for i, s in enumerate(sections))
    refs = refs_list(sorted(nsrc), "Every source")
    write("all/index.html", head(f"Everything on one page | {NAME}", "The whole guide to animatronics on one page, with every source.", "/all/") +
          f'<div class="layout">{tracklist()}<main class="col" id="main"><h1>Everything on one page</h1><div class="lede">{lede_html}</div>{allh}{refs}</main></div>' + foot())


def simple(path, title, desc, inner, ld=None, wide=False):
    write(path.strip("/") + "/index.html" if path != "/404.html" else "404.html",
          head(f"{title} | {NAME}", desc, path, ld, "noindex" if path == "/404.html" else "index, follow, max-image-preview:large") +
          f'<div class="layout">{tracklist()}<main class="col{" wide" if wide else ""}" id="main"><h1>{E(title)}</h1>{inner}</main></div>' + foot())


def main():
    os.makedirs(OUT, exist_ok=True)
    for i, s in enumerate(sections):
        section_page(i, s)
    hub()
    all_page()
    def ds(name, desc, path, file):
        return [{"@context": "https://schema.org", "@type": "Dataset", "name": name, "description": desc, "url": SITE + path, "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
                 "creator": {"@type": "Organization", "name": "Third Polar Arch"}, "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + file}]},
                crumbs([(NAME, "/"), (name, path)])]
    for d in DATASETS:
        if d["rows"]:
            simple(f"/{d['slug']}/", d["title"], d["desc"].format(n=len(d["rows"])), m_dataset(d) + f'<p>The story behind it is in <a href="/{d["more"][0]}/">{E(d["more"][1])}</a>.</p>',
                   ds(d["title"].split(":")[0], d["desc"].format(n=len(d["rows"])), f"/{d['slug']}/", f"/{d['key']}.json"), True)
    simple("/glossary/", "Animatronics glossary", f"{len(glossary)} terms in plain English: cam, endoskeleton, function, compliance, B mode and more.", m_glossary(), [crumbs([(NAME, "/"), ("Glossary", "/glossary/")])], True)
    simple("/timeline/", "Animatronics timeline", f"{len(timeline)} dates, from a book of machines commissioned in 1206 to 2026, plus a quiz and where to read more.", m_timeline() + m_quiz() + m_gaps() + m_resources(), [crumbs([(NAME, "/"), ("Timeline", "/timeline/")])], True)
    simple("/sources/", "Every source", "Every source behind the guide, numbered.", refs_list(sorted(nsrc), f"{len(nsrc)} sources"))
    cl = "".join(f"<li><b>{E(c['date'])}</b> · <a href=\"/{E(c['section'])}/\">{E(c['section'])}</a>: {E(c['what'])}</li>" for c in corrections) or "<li>None yet.</li>"
    simple("/corrections/", "Corrections and updates", "Every correction to a fact, dated.", f'<p>Every fix to a fact, dated. To report one: <a href="mailto:hello@thirdpolararch.com?subject=animatronic.cold.fyi%20correction">hello@thirdpolararch.com</a>.</p><ul>{cl}</ul>')
    about()
    simple("/404.html", "Out of order", "Page not found.", '<p>This figure has been taken down for maintenance. <a href="/">Back to the front page</a>.</p>')
    # data
    write("sections.json", json.dumps([{"n": i + 1, "slug": s["slug"], "title": s["title"], "short": s["short"], "url": f"{SITE}/{s['slug']}/", "words": s["words"], "sources": s["refs"]} for i, s in enumerate(sections)], indent=1, ensure_ascii=False))
    write("sources.json", json.dumps([{"n": n, "key": k, "title": t, "url": u} for n, (k, (t, u)) in sorted(nsrc.items())], indent=1, ensure_ascii=False))
    for nm, data in [(d["key"] + ".json", d["rows"]) for d in DATASETS]:
        write(nm, json.dumps(data, indent=1, ensure_ascii=False))
    write("glossary.json", json.dumps(glossary, indent=1, ensure_ascii=False))
    write("timeline.json", json.dumps(timeline, indent=1, ensure_ascii=False))
    urls = ["/", "/all/"] + [f"/{d['slug']}/" for d in DATASETS if d["rows"]] + ["/timeline/", "/glossary/", "/sources/", "/corrections/", "/about/"] + [f"/{s['slug']}/" for s in sections]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{STAMP.isoformat()}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    llms = [f"# {seo.get('title', NAME)}", "", f"> {seo.get('description', '')}", "",
            f"An independent cited guide, {WORDS:,} words, {len(nsrc)} sources, updated {UPDATED}. Not affiliated with any park, restaurant, studio or company. General information, not a safety procedure: {SITE}/about/", "", "## Sections"]
    llms += [f"- [{s['title']}]({SITE}/{s['slug']}/): {s['short']}" for s in sections]
    llms += ["", "## Tools and data", *[f"- {d['title']}: {SITE}/{d['slug']}/ (data {SITE}/{d['key']}.json)" for d in DATASETS if d["rows"]],
             f"- {SITE}/sections.json, {SITE}/sources.json, {SITE}/timeline.json", f"- Everything on one page: {SITE}/all/", "",
             "## Sister guides"] + [f"- https://{h}.cold.fyi/ - {n}: {d}" for h, n, d in SISTERS]
    write("llms.txt", "\n".join(llms) + "\n")
    write("CNAME", DOMAIN + "\n")
    write(".nojekyll", "")
    write("favicon.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="#a3122a"/><circle cx="32" cy="33" r="22" fill="#b9713a"/><path d="M32 11a22 22 0 0 1 0 44z" fill="#d5dde0"/><circle cx="24" cy="29" r="6" fill="#fff"/><circle cx="40" cy="29" r="6" fill="#fff"/><circle cx="24" cy="29" r="2.600" fill="#2a0710"/><circle cx="40" cy="29" r="2.600" fill="#2a0710"/><path d="M22 43h20" stroke="#2a0710" stroke-width="4"/></svg>')
    os.makedirs(f"{OUT}/fonts", exist_ok=True)
    for f in glob.glob(f"{HERE}/fonts/*.woff2"):
        open(f"{OUT}/fonts/{os.path.basename(f)}", "wb").write(open(f, "rb").read())
    print(f"built: {WORDS:,} words, {len(sections)} sections, {len(nsrc)} refs, {len(glossary)} terms, {", ".join(f"{len(d['rows'])} {d['key']}" for d in DATASETS)}, {len(timeline)} dates"
          + (f", {len(gap_left)} GAP left" if gap_left else "") + (f", clashes {clash}" if clash else ""))


main()
