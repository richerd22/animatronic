# The Animatronic - source

`build.py` turns `content/` (markdown parts, source tables and JSON data) into the static site at the repo root.

    ANIMATRONIC_REPORT=src/content ANIMATRONIC_OUT=. STRICT=1 python3 src/build.py
    python3 src/og.py <source count>        # needs playwright; screenshots the front page robot

Needs Python 3.12 or newer and `markdown`.
Footnotes are `[^key]` in the parts; keys map to URLs in `content/frag/*-sources.tsv`.
Datasets (`*-figures.json`, `*-numbers.json`) become /figures/ and /numbers/, each also published as JSON.
The front page robot is inline SVG in `build.py`; its valves, tape and tune live in `app.js` (Web Audio, no samples).
