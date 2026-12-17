"""Generate terminal.svg, the animated terminal bio shown in the profile README.

Usage:
    pip install fonttools brotli
    python terminal/build.py [path/to/JetBrainsMono/fonts/ttf]

Design follows shaneso.com: its blue pastel palette, numbered sections, blur-in reveals,
and the navbar's rolling breadcrumb pill. Everything sits on a monospace character grid
(JetBrains Mono, subset and embedded), so columns line up exactly. Animation is SMIL
inside the SVG, which GitHub plays in <img> tags.

ramen.json is the site's low-poly ramen illustration converted to colored ASCII.
Without a font directory argument, JetBrains Mono (OFL) is downloaded to a temp folder.
"""
import base64, io, json, random, sys, tempfile, urllib.request, zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from fontTools import subset as ftsubset
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
TMP = Path(tempfile.mkdtemp(prefix="terminal-svg-"))
JBM_ZIP = "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip"

# ── site palette (shaneso.com, app/globals.css) ──────────────────────────────
MIST, FROST, BABY, PERI, CORN = "#e6ebff", "#d6e1ff", "#b6d1ff", "#9fb8fa", "#76a1f0"
INK, SLATE, STRONG = "#132341", "#455b82", "#3a65b8"
EASE = "0.62 0.61 0.02 1"  # the nav's cubic-bezier(.62,.61,.02,1)

# ── grid ─────────────────────────────────────────────────────────────────────
FS = 14
CW = FS * 0.6          # JetBrains Mono advance: 600/1000 em
LH = 21
COLS = 98              # window width in characters, borders included
MARGIN = 18
W = round(COLS * CW + 2 * MARGIN)
X0 = (W - COLS * CW) / 2
Y0 = MARGIN
C0 = 4                 # first content column inside the frame
INNER_END = COLS - 4   # last content column + 1

def x(col): return X0 + col * CW
def base(row): return Y0 + row * LH + LH * 0.72

# ── element builders ─────────────────────────────────────────────────────────
defs, body = [], []
used_chars = set()
_uid = 0
def uid(p):
    global _uid; _uid += 1; return f"{p}{_uid}"

def seg(row, col, text, color=SLATE, weight=400, extra=""):
    used_chars.update(text)
    w = ' font-weight="500"' if weight == 500 else ""
    return f'<text x="{x(col):.1f}" y="{base(row):.1f}" fill="{color}"{w}{extra}>{escape(text)}</text>'

def at(t): return f"{t:.2f}s"

def reveal(children, t, rise=10, blur=6, dur=0.6):
    """The site's section reveal: blur + rise -> sharp, fading in."""
    fid = uid("b")
    defs.append(
        f'<filter id="{fid}" x="-10%" y="-60%" width="120%" height="220%">'
        f'<feGaussianBlur stdDeviation="{blur}">'
        f'<animate attributeName="stdDeviation" from="{blur}" to="0" begin="{at(t)}" dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>'
        f'</feGaussianBlur></filter>')
    return (f'<g opacity="0" filter="url(#{fid})" transform="translate(0 {rise})">'
            f'<animate attributeName="opacity" from="0" to="1" begin="{at(t)}" dur="{dur}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 {rise}" to="0 0" begin="{at(t)}" dur="{dur}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>'
            + "".join(children) + "</g>")

def appear(children, t, until=None):
    """Instant on (and optionally off), like terminal output."""
    off = f'<set attributeName="opacity" to="0" begin="{at(until)}" fill="freeze"/>' if until is not None else ""
    return (f'<g opacity="0"><set attributeName="opacity" to="1" begin="{at(t)}" fill="freeze"/>{off}'
            + "".join(children) + "</g>")

CHAR_T = 0.055  # typing speed, seconds per character

def prompt(row, cmd, t, cursor_until):
    """`shane@sfu:~ $ cmd` typed out with a block cursor. Returns when typing ends."""
    parts = [seg(row, C0, "shane@sfu", STRONG, 500), seg(row, C0 + 9, ":", SLATE),
             seg(row, C0 + 10, "~", CORN, 500), seg(row, C0 + 12, "$", SLATE)]
    col = C0 + 14
    n = len(cmd)
    cid = uid("c")
    steps = ";".join(f"{i * CW:.1f}" for i in range(n + 1))
    defs.append(f'<clipPath id="{cid}"><rect x="{x(col):.1f}" y="{Y0 + row * LH:.1f}" width="0" height="{LH}">'
                f'<animate attributeName="width" values="{steps}" calcMode="discrete" begin="{at(t + 0.25)}" dur="{(n + 1) * CHAR_T:.3f}s" fill="freeze"/>'
                f'</rect></clipPath>')
    used_chars.update(cmd)
    typed = f'<g clip-path="url(#{cid})">{seg(row, col, cmd, INK)}</g>'
    xs = ";".join(f"{x(col) + i * CW:.1f}" for i in range(n + 1))
    end = t + 0.25 + (n + 1) * CHAR_T
    cur = (f'<rect x="{x(col):.1f}" y="{Y0 + row * LH + 3:.1f}" width="{CW:.1f}" height="{LH - 6}" fill="{CORN}">'
           f'<animate attributeName="x" values="{xs}" calcMode="discrete" begin="{at(t + 0.25)}" dur="{(n + 1) * CHAR_T:.3f}s" fill="freeze"/></rect>')
    body.append(appear(parts + [typed], t))
    body.append(appear([cur], t, cursor_until if cursor_until is not None else end + 0.2))
    return end

def scramble(row, col, text, t, color=INK, weight=500, frames=12, dur=0.7):
    """Decode effect: random glyphs settle into the text left to right."""
    rnd = random.Random(7)
    pool = "!<>-_/[]{}=+*^?#%@&"
    out, step = [], dur / frames
    for k in range(frames + 1):
        settled = round(len(text) * k / frames)
        s = "".join(ch if (i < settled or ch == " ") else rnd.choice(pool) for i, ch in enumerate(text))
        until = t + (k + 1) * step if k < frames else None
        out.append(appear([seg(row, col, s, color, weight)], t + k * step, until))
    return out

# ── layout ───────────────────────────────────────────────────────────────────
rows_total = 0
def frame_rows(n):
    """Window frame: rounded box-drawing border, title bar, palette dots."""
    title, dots, foot = " shane@sfu: ~ ", " ● ● ● ", " shaneso.com "
    dash_top = COLS - 5 - len(title) - len(dots)
    dash_bot = COLS - 4 - len(foot)
    top = "╭─" + title + "─" * dash_top + dots + "──╮"
    bottom = "╰" + "─" * dash_bot + foot + "──╯"
    assert len(top) == COLS and len(bottom) == COLS, (len(top), len(bottom))
    items = [seg(0, 0, "╭─", PERI), seg(0, 2, title, SLATE), seg(0, 2 + len(title), "─" * dash_top, PERI)]
    dc = 2 + len(title) + dash_top          # column where " ● ● ● " starts
    for i, colr in enumerate([CORN, PERI, BABY]):
        items.append(seg(0, dc + 1 + i * 2, "●", colr))
    items.append(seg(0, COLS - 3, "──╮", PERI))
    # Side borders as continuous lines: the "│" glyph is shorter than the line height, so
    # stacked glyphs leave hairline gaps. 0.48·LH is where the box-drawing horizontals sit.
    y1, y2 = Y0 + 0.48 * LH, Y0 + (n - 1) * LH + 0.48 * LH
    for col in (0, COLS - 1):
        cxl = x(col) + CW / 2
        items.append(f'<line x1="{cxl:.2f}" y1="{y1:.1f}" x2="{cxl:.2f}" y2="{y2:.1f}" stroke="{PERI}" stroke-width="1.2"/>')
    items += [seg(n - 1, 0, "╰" + "─" * dash_bot, PERI), seg(n - 1, 1 + dash_bot, foot, SLATE), seg(n - 1, COLS - 3, "──╯", PERI)]
    return items

def rule(row):
    return seg(row, 0, "├" + "─" * (COLS - 2) + "┤", BABY)

def dashes(row):
    return seg(row, C0, "┄" * (INNER_END - C0), BABY)

def right(row, text, color=SLATE):
    return seg(row, INNER_END - len(text), text, color)

timeline = {}

# 01 — about ───────────────────────────────────────────────────────────────
ramen = json.load(open(HERE / "ramen.json"))
R_TOP, R_COL = 6, C0 + 1
ramen_items = []
for ri, line in enumerate(ramen):
    for ci, (ch, colr) in enumerate(line):
        if ch != " ":
            ramen_items.append(seg(R_TOP + ri, R_COL + ci, ch, colr))
ramen_w = len(ramen[0])
TX = R_COL + ramen_w + 4   # text column beside the illustration

STEAM = [["  ~    ~    ~ ", " (    )    (  "],
         [" ~    ~    ~  ", "  )    (    ) "],
         ["   ~    ~    ~", " (    (    )  "]]
steam_col = R_COL + ramen_w // 2 - 7

t = 0.35
body.append(reveal(ramen_items, t + 0.15))
for j, (a, b) in enumerate(STEAM):
    vals = ";".join("1" if k == j else "0" for k in range(3))
    body.append(f'<g opacity="0"><animate attributeName="opacity" values="{vals}" calcMode="discrete" dur="1.8s" begin="{at(t + 0.9)}" repeatCount="indefinite"/>'
                + seg(R_TOP - 2, steam_col, a, PERI) + seg(R_TOP - 1, steam_col, b, PERI) + "</g>")

body.append(reveal([seg(5, TX, "01", SLATE)], t))
body += scramble(6, TX, "hey! i'm shane.", t + 0.15)
body.append(reveal([seg(8, TX, "Shane So", INK, 500), seg(8, TX + 9, "·", PERI), seg(8, TX + 11, "CS @ SFU", STRONG, 500)], t + 0.45))
desc = ["Third-year student studying computer science at",
        "Simon Fraser University. Currently building a Redis",
        "key-value store in C++ and x86 assembly."]
for i, l in enumerate(desc):
    assert TX + len(l) <= INNER_END, l
    body.append(reveal([seg(10 + i, TX, l, SLATE)], t + 0.6 + i * 0.15))
row = max(16, R_TOP + len(ramen) + 1)
body.append(reveal([rule(row)], t + 1.0))

# 02 — experience ─────────────────────────────────────────────────────────
row += 2
t2 = 2.0
timeline["experience"] = t2
EXP = [("AIRob Lab", "research assistant · drone swarms", "sep 2025 – jun 2026"),
       ("SFU Rocketry", "software developer · rocket guidance", "sep 2025 – jun 2026"),
       ("National Research Council", "swe intern · robotic systems", "jun 2025 – aug 2025")]
role_col = C0 + 2 + max(len(e[0]) for e in EXP) + 3
type_end = prompt(row, "cat experience.txt", t2, None)
row += 2
out = type_end + 0.2
body.append(reveal([seg(row, C0, "02", SLATE)], out))
body.append(reveal([seg(row + 1, C0, "experience:", INK, 500)], out + 0.1))
row += 3
for i, (org, role, when) in enumerate(EXP):
    assert role_col + len(role) + 2 <= INNER_END - len(when), org
    items = [seg(row, C0, "▸", CORN), seg(row, C0 + 2, org, INK, 500), seg(row, role_col, role, SLATE), right(row, when)]
    if i < len(EXP) - 1:
        items.append(dashes(row + 1))
    body.append(reveal(items, out + 0.25 + i * 0.15))
    row += 2
row += 0
body.append(reveal([rule(row)], out + 0.8))

# 03 — projects ───────────────────────────────────────────────────────────
row += 2
t3 = out + 1.3
timeline["projects"] = t3
PROJ = [("■", "#e5604f", "Redis Key-Value Store", "fast in-memory KV store", "c++ · x86-asm · posix · epoll · cmake"),
        ("■", "#5b8eea", "AIRial", "drone swarm path planning", "c++ · ros · docker · vicon · opengl"),
        ("■", "#46aea4", "NRC Data Streaming + Serial Parsers", "water-quality monitoring software", "c++ · c · arduino · qt · sensors")]
type_end = prompt(row, "ls ~/projects", t3, None)
out = type_end + 0.2
row += 2
body.append(reveal([seg(row, C0, "03", SLATE)], out))
body.append(reveal([seg(row + 1, C0, "things i've made:", INK, 500)], out + 0.1))
body.append(reveal([seg(row + 3, C0, "robotics", SLATE), seg(row + 3, C0 + 9, "·", PERI), seg(row + 3, C0 + 11, "systems", SLATE),
                    seg(row + 3, C0 + 19, "·", PERI), seg(row + 3, C0 + 21, "interfaces", SLATE)], out + 0.2))
row += 5
for i, (g, gc, title, tag, tech) in enumerate(PROJ):
    items = [seg(row, C0, g, gc), seg(row, C0 + 2, title, INK, 500), right(row, tag),
             ]
    c = C0 + 2
    for k, word in enumerate(tech.split(" · ")):   # words in slate, separators in periwinkle
        if k:
            items.append(seg(row + 1, c, "·", PERI)); c += 2
        items.append(seg(row + 1, c, word, SLATE)); c += len(word) + 1
    if i < len(PROJ) - 1:
        items.append(dashes(row + 2))
    body.append(reveal(items, out + 0.35 + i * 0.15))
    row += 3
row -= 1
body.append(reveal([rule(row)], out + 0.9))

# 04 — languages ──────────────────────────────────────────────────────────
row += 2
t4 = out + 1.4
timeline["languages"] = t4
LANGS = ["C", "C++", "x86-ASM", "Java", "Python", "TypeScript", "Scheme"]
type_end = prompt(row, "cat languages.txt", t4, None)
out = type_end + 0.2
row += 2
body.append(reveal([seg(row, C0, "04", SLATE)], out))
body.append(reveal([seg(row + 1, C0, "languages:", INK, 500)], out + 0.1))
row += 3
col = C0
for i, lang in enumerate(LANGS):
    w = len(lang) + 2
    chip = [seg(row, col, "┌" + "─" * w + "┐", BABY), seg(row + 1, col, "│", BABY), seg(row + 1, col + 2, lang, SLATE),
            seg(row + 1, col + w + 1, "│", BABY), seg(row + 2, col, "└" + "─" * w + "┘", BABY)]
    body.append(reveal(chip, out + 0.2 + i * 0.08, rise=6, blur=4, dur=0.45))
    col += w + 3
assert col - 3 <= INNER_END, col
row += 4

# final prompt with a blinking cursor
t5 = out + 0.2 + len(LANGS) * 0.08 + 0.6
timeline["end"] = t5
fin = [seg(row, C0, "shane@sfu", STRONG, 500), seg(row, C0 + 9, ":", SLATE), seg(row, C0 + 10, "~", CORN, 500), seg(row, C0 + 12, "$", SLATE)]
body.append(appear(fin, t5))
body.append(f'<rect x="{x(C0 + 14):.1f}" y="{Y0 + row * LH + 3:.1f}" width="{CW:.1f}" height="{LH - 6}" fill="{CORN}" opacity="0">'
            f'<animate attributeName="opacity" values="1;0" calcMode="discrete" dur="1.1s" begin="{at(t5)}" repeatCount="indefinite"/></rect>')
row += 2
ROWS = row + 1

# ── breadcrumb pill (the site's nav), rolling between sections ──────────────
PILL_ROW = 2
labels = [(0.15, ["~", "about"]), (timeline["experience"], ["~", "about", "experience"]),
          (timeline["projects"], ["~", "work", "projects"]), (timeline["languages"], ["~", "about", "languages"]),
          (timeline["end"], ["~", "shaneso.com"])]
cx = x(COLS / 2)
py = Y0 + PILL_ROW * LH - 4
ph = LH + 8
def pill_w(parts): return (len(" ▸ ".join(parts))) * CW + 36
pill = []
w0 = pill_w(labels[0][1])
anims = "".join(
    f'<animate attributeName="width" from="{pill_w(labels[i - 1][1]):.1f}" to="{pill_w(p):.1f}" begin="{at(tt)}" dur="0.7s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>'
    f'<animate attributeName="x" from="{cx - pill_w(labels[i - 1][1]) / 2:.1f}" to="{cx - pill_w(p) / 2:.1f}" begin="{at(tt)}" dur="0.7s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>'
    for i, (tt, p) in enumerate(labels) if i > 0)
pill.append(f'<rect x="{cx - w0 / 2:.1f}" y="{py:.1f}" width="{w0:.1f}" height="{ph}" rx="{ph / 2}" fill="{FROST}">{anims}</rect>')
clip = uid("p")
defs.append(f'<clipPath id="{clip}"><rect x="0" y="{py:.1f}" width="{W}" height="{ph}"/></clipPath>')
roll = []
for i, (tt, parts) in enumerate(labels):
    spans = []
    for j, p in enumerate(parts):
        if j:
            spans.append(f'<tspan fill="{SLATE}"> ▸ </tspan>')
        colr = CORN if p == "~" else (INK if j == len(parts) - 1 else SLATE)
        spans.append(f'<tspan fill="{colr}">{escape(p)}</tspan>')
        used_chars.update(p)
    used_chars.update(" ▸ ")
    nxt = labels[i + 1][0] if i + 1 < len(labels) else None
    off = PH = ph
    a = (f'<animateTransform attributeName="transform" type="translate" from="0 {PH}" to="0 0" begin="{at(tt)}" dur="0.7s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>')
    if nxt is not None:
        a += (f'<animateTransform attributeName="transform" type="translate" from="0 0" to="0 {-PH}" begin="{at(nxt)}" dur="0.7s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="{EASE}"/>')
    roll.append(f'<g transform="translate(0 {PH})">{a}<text x="{cx:.1f}" y="{base(PILL_ROW):.1f}" text-anchor="middle">{"".join(spans)}</text></g>')
pill.append(f'<g clip-path="url(#{clip})">{"".join(roll)}</g>')

# ── assemble ─────────────────────────────────────────────────────────────────
H = round(Y0 + ROWS * LH + MARGIN - LH * 0.25)
frame = reveal(frame_rows(ROWS), 0.0, rise=6, blur=4, dur=0.5)
pill_g = reveal(pill, 0.1, rise=0, blur=4, dur=0.5)

def font_dir():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    print("downloading JetBrains Mono…")
    data = urllib.request.urlopen(JBM_ZIP, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in ("JetBrainsMono-Regular.ttf", "JetBrainsMono-Medium.ttf"):
            (TMP / name).write_bytes(z.read(f"fonts/ttf/{name}"))
    return TMP

def subset(src, weight):
    out = TMP / f"jbm-{weight}.woff2"
    txt = TMP / "chars.txt"
    txt.write_text("".join(sorted(used_chars)) + "!<>-_/[]{}=+*^?#%@&")
    ftsubset.main([str(src), f"--text-file={txt}", "--flavor=woff2", "--layout-features=",
                   "--no-hinting", "--desubroutinize", f"--output-file={out}"])
    return base64.b64encode(out.read_bytes()).decode()

FONTS = font_dir()
f400 = subset(FONTS / "JetBrainsMono-Regular.ttf", 400)
f500 = subset(FONTS / "JetBrainsMono-Medium.ttf", 500)

# report glyphs the subset font is missing (they would fall back and break the grid)
cmap = TTFont(FONTS / "JetBrainsMono-Regular.ttf").getBestCmap()
missing = [c for c in used_chars if ord(c) not in cmap and c not in " \n"]
if missing:
    print("MISSING GLYPHS:", missing)

style = f"""<style>
@font-face{{font-family:"JBM";font-weight:400;src:url(data:font/woff2;base64,{f400}) format("woff2")}}
@font-face{{font-family:"JBM";font-weight:500;src:url(data:font/woff2;base64,{f500}) format("woff2")}}
text{{font-family:"JBM",ui-monospace,SFMono-Regular,Menlo,monospace;font-size:{FS}px;white-space:pre;font-variant-ligatures:none}}
</style>"""

alt = "Shane So — CS @ SFU"
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" xml:space="preserve" role="img" aria-label="{escape(alt)}">'
       f"<title>{escape(alt)}</title>{style}<defs>{''.join(defs)}</defs>"
       f'<rect width="{W}" height="{H}" rx="14" fill="{MIST}"/>'
       f"{frame}{pill_g}{''.join(body)}</svg>")
(HERE / "terminal.svg").write_text(svg)
print(f"terminal.svg {W}x{H}, {len(svg) / 1024:.0f} KB, rows={ROWS}, timeline={ {k: round(v, 2) for k, v in timeline.items()} }")
