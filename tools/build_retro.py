"""Generate the retro-web profile panels for github.com/akshukisku.

Every panel is a self-contained SVG: pixel fonts are subset and embedded as
WOFF2, pixel art is drawn as crisp rects, animations are plain CSS (GitHub
renders README SVGs through <img>, which allows CSS animation but no JS).
"""
import base64, io, os, sys, html
from fontTools.ttLib import TTFont
from fontTools import subset

FONTDIR = os.environ.get('FONTDIR', 'fonts')  # folder with the unpacked @fontsource packages
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
os.makedirs(OUT, exist_ok=True)

FONTS = {
    'PX':   f'{FONTDIR}/fontsource-press-start-2p-5.3.1/package/files/press-start-2p-latin-400-normal.woff2',
    'SILK': f'{FONTDIR}/fontsource-silkscreen-5.3.1/package/files/silkscreen-latin-400-normal.woff2',
    'VT':   f'{FONTDIR}/fontsource-vt323-5.3.1/package/files/vt323-latin-400-normal.woff2',
}
FAMILY = {'PX': 'RetroPX', 'SILK': 'RetroSilk', 'VT': 'RetroVT'}
_tt = {k: TTFont(v) for k, v in FONTS.items()}

# ---------------------------------------------------------------- palette
BG = '#1b1340'; GRID = '#271c58'; INK = '#120c2c'; DEEP = '#0d0826'
PURPLE = '#4b3a9e'; PURPLE2 = '#5d48c2'; PURPLE_D = '#33287a'
ORANGE = '#f47a2a'; ORANGE_D = '#c85a14'
TEAL = '#22b8b0'; TEAL_D = '#0f7f7a'; TEAL_DD = '#0a5a57'
BEIGE = '#f3e6c8'; BEIGE_D = '#d9c79e'; BEIGE_DD = '#b8a57a'; CREAM = '#fff6df'
YELLOW = '#ffc83d'; YELLOW_D = '#e09a12'; GREEN = '#5bd16a'; GREEN_D = '#2f8f3c'
PINK = '#ff7b9c'; RED = '#e8443a'; WHITE = '#fffaf0'

PAL = {'k': INK, 'o': ORANGE, 'O': ORANGE_D, 't': TEAL, 'd': TEAL_D, 'D': TEAL_DD,
       'p': PURPLE2, 'P': PURPLE_D, 'y': YELLOW, 'Y': YELLOW_D, 'w': CREAM, 'b': BEIGE,
       'B': BEIGE_D, 'g': GREEN, 'G': GREEN_D, 'r': RED, 'n': PINK, 'W': WHITE}


def esc(s):
    return html.escape(s, quote=True)


def text_width(s, font, size):
    f = _tt[font]
    cmap = f.getBestCmap(); hmtx = f['hmtx']; upm = f['head'].unitsPerEm
    w = 0
    for ch in s:
        g = cmap.get(ord(ch))
        if g is None:
            raise ValueError(f'glyph {ch!r} missing in {font}')
        w += hmtx[g][0]
    return w / upm * size


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h, self.title, self.desc = w, h, title, desc
        self.parts, self.defs, self.css = [], [], []
        self.used = {k: set() for k in FONTS}

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, font='VT', size=22, fill=INK, anchor='start', extra=''):
        text_width(s, font, size)  # validates glyph coverage
        self.used[font].update(s)
        a = '' if anchor == 'start' else f' text-anchor="{anchor}"'
        self.add(f'<text x="{x:g}" y="{y:g}" font-family="{FAMILY[font]}" font-size="{size}" fill="{fill}"{a}{extra}>{esc(s)}</text>')

    def shadow_text(self, x, y, s, font, size, fill, shadow, off=5, anchor='start', extra=''):
        self.text(x + off, y + off, s, font, size, shadow, anchor)
        self.text(x, y, s, font, size, fill, anchor, extra)

    def font_css(self):
        out = []
        for k, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options(); opts.flavor = 'woff2'; opts.layout_features = []
            opts.name_IDs = []; opts.notdef_outline = True
            f = TTFont(FONTS[k])
            sub = subset.Subsetter(opts); sub.populate(text=''.join(sorted(chars | {' '})))
            sub.subset(f)
            buf = io.BytesIO(); f.flavor = 'woff2'; f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            out.append(f"@font-face{{font-family:'{FAMILY[k]}';src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
        return ''.join(out)

    def save(self, name):
        css = self.font_css() + 'text{white-space:pre}' + ''.join(self.css)
        css += '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
        s = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
             f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
             f'role="img" aria-labelledby="t d"><title id="t">{esc(self.title)}</title><desc id="d">{esc(self.desc)}</desc>'
             f'<defs><style>{css}</style>{"".join(self.defs)}</defs>{"".join(self.parts)}</svg>')
        with open(os.path.join(OUT, name), 'w') as fh:
            fh.write(s)
        print(f'{name}: {len(s)/1024:.1f} KB')


# ---------------------------------------------------------------- primitives
def pix(rows, x, y, s, pal=PAL, cls=''):
    """Pixel art from a list of strings; runs of one colour become one rect."""
    out = []
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            ch = row[c]
            if ch == '.':
                c += 1; continue
            e = c
            while e < len(row) and row[e] == ch:
                e += 1
            out.append(f'<rect x="{x + c*s:g}" y="{y + r*s:g}" width="{(e-c)*s:g}" height="{s:g}" fill="{pal[ch]}"/>')
            c = e
    k = f' class="{cls}"' if cls else ''
    return f'<g shape-rendering="crispEdges"{k}>{"".join(out)}</g>'


def rect(x, y, w, h, fill, stroke=None, sw=0, extra=''):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{st}{extra}/>'


def frame(x, y, w, h, fill, border=INK, bw=4, shadow=INK, off=6):
    """Hard-edged box with a solid offset drop shadow."""
    s = ''
    if shadow:
        s += rect(x + off, y + off, w, h, shadow)
    s += rect(x, y, w, h, border) + rect(x + bw, y + bw, w - 2*bw, h - 2*bw, fill)
    return f'<g shape-rendering="crispEdges">{s}</g>'


def window(svg, x, y, w, h, title, bar=PURPLE, body=BEIGE, title_fill=CREAM, buttons=1, bar_h=34, font_size=16):
    svg.add(frame(x, y, w, h, body))
    svg.add(f'<g shape-rendering="crispEdges">{rect(x+4, y+4, w-8, bar_h, bar)}{rect(x+4, y+4+bar_h, w-8, 4, INK)}</g>')
    svg.text(x + 18, y + 4 + bar_h/2 + font_size*0.42, title, 'SILK', font_size, title_fill)
    bx = x + w - 4 - 10 - 22
    glyphs = ['x', 'max', 'min'][:buttons]
    for g in glyphs:
        b = rect(bx, y + 10, 22, 22, BEIGE, INK, 2)
        if g == 'x':
            b += f'<path d="M{bx+6} {y+16}l10 10M{bx+16} {y+16}l-10 10" stroke="{INK}" stroke-width="3"/>'
        elif g == 'max':
            b += rect(bx + 6, y + 16, 10, 10, 'none', INK, 2.5)
        else:
            b += rect(bx + 6, y + 24, 10, 3, INK)
        svg.add(f'<g shape-rendering="crispEdges">{b}</g>')
        bx -= 28
    return y + 4 + bar_h + 4  # top of body


def grid_bg(svg, w, h, fill=BG, line=GRID, step=24, pid='grid'):
    svg.defs.append(f'<pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
                    f'<path d="M{step} 0H0V{step}" fill="none" stroke="{line}" stroke-width="1"/></pattern>')
    svg.add(rect(0, 0, w, h, fill) + rect(0, 0, w, h, f'url(#{pid})'))


def dots_pattern(svg, pid, color, step=6, r=1.4, bg=None):
    b = rect(0, 0, step, step, bg) if bg else ''
    svg.defs.append(f'<pattern id="{pid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">{b}'
                    f'<rect x="1" y="1" width="{r*2:g}" height="{r*2:g}" fill="{color}"/></pattern>')


def planet(cx, cy, r, body=TEAL, shade=TEAL_D, ring=ORANGE, sw=None):
    sw = sw or max(3, r * 0.22)
    rx, ry = r * 1.75, r * 0.5
    back = f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{INK}" stroke-width="{sw+4}" transform="rotate(-18 {cx} {cy})"/>' \
           f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{ring}" stroke-width="{sw}" transform="rotate(-18 {cx} {cy})"/>'
    ball = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{body}" stroke="{INK}" stroke-width="3"/>' \
           f'<path d="M{cx-r*0.9} {cy+r*0.15}q{r*0.9} {r*0.35} {r*1.8} 0" fill="none" stroke="{shade}" stroke-width="{r*0.16}"/>' \
           f'<circle cx="{cx-r*0.38}" cy="{cy-r*0.4}" r="{r*0.16}" fill="{CREAM}" opacity=".7"/>'
    # front half of the ring, drawn over the ball
    front = f'<path d="M{cx-rx} {cy}a{rx} {ry} 0 0 0 {2*rx} 0" fill="none" stroke="{INK}" stroke-width="{sw+4}" transform="rotate(-18 {cx} {cy})"/>' \
            f'<path d="M{cx-rx} {cy}a{rx} {ry} 0 0 0 {2*rx} 0" fill="none" stroke="{ring}" stroke-width="{sw}" transform="rotate(-18 {cx} {cy})"/>'
    return f'<g>{back}{ball}{front}</g>'


def globe(cx, cy, r, color=TEAL):
    s = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="3"/>'
    s += f'<ellipse cx="{cx}" cy="{cy}" rx="{r*0.45}" ry="{r}" fill="none" stroke="{color}" stroke-width="2.5"/>'
    s += f'<path d="M{cx} {cy-r}V{cy+r}M{cx-r} {cy}H{cx+r}M{cx-r*0.87} {cy-r*0.5}H{cx+r*0.87}M{cx-r*0.87} {cy+r*0.5}H{cx+r*0.87}" stroke="{color}" stroke-width="2.5"/>'
    return f'<g class="spin-slow">{s}</g>'


def starburst(cx, cy, r1, r2, n, fill):
    import math
    pts = []
    for i in range(n * 2):
        a = math.pi * i / n - math.pi / 2
        r = r1 if i % 2 == 0 else r2
        pts.append(f'{cx + r*math.cos(a):.1f},{cy + r*math.sin(a):.1f}')
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'


# ---------------------------------------------------------------- pixel sprites
SMILEY = ["...kkkkkk...", "..kyyyyyyk..", ".kyyyyyyyyk.", "kyyykyykyyyk", "kyyykyykyyyk",
          "kyyyyyyyyyyk", "kyyyyyyyyyyk", "kykyyyyyykyk", "kyykkkkkkyyk", ".kyyyyyyyyk.",
          "..kyyyyyyk..", "...kkkkkk..."]
HOUSE = [".....kk.....", "....kook....", "...kooook...", "..kooooook..", ".kooooooook.", "kooooooooook",
         ".kbbbbbbbbk.", ".kbbbbbbbbk.", ".kbbkkkkbbk.", ".kbbkddkbbk.", ".kbbkddkbbk.", ".kkkkkkkkkk."]
DOC = [".kkkkkkk....", ".kwwwwwkk...", ".kwwwwwkwk..", ".kwwwwwkkkk.", ".kwkkkkkwwk.", ".kwwwwwwwwk.",
       ".kwkkkkkkwk.", ".kwwwwwwwwk.", ".kwkkkkkkwk.", ".kwwwwwwwwk.", ".kwkkkkwwwk.", ".kkkkkkkkkk."]
MAIL = ["kkkkkkkkkkkk", "kkwwwwwwwwkk", "kwkwwwwwwkwk", "kwwkwwwwkwwk", "kwwwkkkkwwwk",
        "kwwwwwwwwwwk", "kwwwwwwwwwwk", "kkkkkkkkkkkk"]
FOLDER = [".kkkk.........", "kyyyyk........", "kyyyyykkkkkkk.", "kyyyyyyyyyyyyk", "kYYYYYYYYYYYYk",
          "kyyyyyyyyyyyyk", "kyyyyyyyyyyyyk", "kyyyyyyyyyyyyk", "kyyyyyyyyyyyyk", "kkkkkkkkkkkkkk"]
CURSOR = ["k.......", "kk......", "kWk.....", "kWWk....", "kWWWk...", "kWWWWk..", "kWWWWWk.", "kWWWWWWk",
          "kWWWkkkk", "kWkWk...", "kk.kWk..", "....kk.."]
SPARK = ["...y...", "...y...", "..yyy..", "yyyyyyy", "..yyy..", "...y...", "...y..."]
SPARK_S = [".y.", "yyy", ".y."]
HEART = [".rr.rr.", "rrrrrrr", "rrrrrrr", ".rrrrr.", "..rrr..", "...r..."]

ICON_STACK = [".kkkkkkkkkkkkkk.", ".kppppppppppppk.", ".kpgpkkkkkkpppk.", ".kppppppppppppk.", ".kkkkkkkkkkkkkk.",
              ".kttttttttttttk.", ".ktotkkkkkktttk.", ".kttttttttttttk.", ".kkkkkkkkkkkkkk.",
              ".kooooooooooook.", ".kogokkkkkkoook.", ".kooooooooooook.", ".kkkkkkkkkkkkkk.",
              "......kkkk......", "...kkkkkkkkkk..."]
ICON_FRONT = ["kkkkkkkkkkkkkkkk", "kppppppppoppyptk", "kkkkkkkkkkkkkkkk", "kwwwwwwwwwwwwwwk",
              "kwttttttwwoooowk", "kwttttttwwwwwwwk", "kwttttttwwoooowk", "kwttttttwwwwwwwk",
              "kwwwwwwwwwwwwwwk", "kwyyyyyyyyyyyywk", "kwwwwwwwwwwwwwwk", "kwppppwppppwpppk",
              "kwwwwwwwwwwwwwwk", "kkkkkkkkkkkkkkkk"]
ICON_DB = ["....kkkkkkkk....", "..kkttttttttkk..", ".kttttttttttttk.", ".kkttttttttttkk.",
           ".kdkkkkkkkkkkdk.", ".kddddddddddydk.", ".kddddddddddddk.", ".kkddddddddddkk.",
           ".kdkkkkkkkkkkdk.", ".kddddddddddydk.", ".kddddddddddddk.", ".kkddddddddddkk.",
           ".kdkkkkkkkkkkdk.", ".kddddddddddydk.", "..kkddddddddkk..", "....kkkkkkkk...."]
ICON_EYE = ["tt............tt", "t..............t", ".....kkkkkk.....", "...kkwwwwwwkk...",
            "..kwwwwkkwwwwk..", ".kwwwkooookwwwk.", "kwwwkookkookwwwk", "kwwwkookkookwwwk",
            ".kwwwkooookwwwk.", "..kwwwwkkwwwwk..", "...kkwwwwwwkk...", ".....kkkkkk.....",
            "................", "t..............t", "tt............tt"]


def chip_icon():
    inner = ["pppppppp", "pttttttp", "ptokkotp", "ptokkotp", "pttttttp", "pppppppp"]
    rows = ["...k.k..k.k...", "..kkkkkkkkkk.."]
    for i, r in enumerate(inner):
        side = "kkk" if i in (1, 4) else "..k"
        rows.append(side + r + side[::-1])
    rows += ["..kkkkkkkkkk..", "...k.k..k.k..."]
    return rows


ICON_CHIP = chip_icon()

DOG = ["..kk..........kk....", ".kook........kook...", ".kowok......kowok...", ".kowwokkkkkkowwok...",
       ".k" + "o"*16 + "k.", "k" + "o"*18 + "k", "k" + "ooo" + "kk" + "o"*8 + "kk" + "ooo" + "k",
       "k" + "ooo" + "kk" + "o"*8 + "kk" + "ooo" + "k", "k" + "ww" + "o"*6 + "kk" + "o"*6 + "ww" + "k",
       "k" + "w"*7 + "k" + "ww" + "k" + "w"*7 + "k", ".k" + "w"*7 + "nn" + "w"*7 + "k.",
       "..kk" + "w"*12 + "kk..", "..." + "r"*14 + "...", "..k" + "o"*6 + "yy" + "o"*6 + "k..",
       "..k" + "ooo" + "w"*8 + "ooo" + "k..", "..k" + "ooo" + "w"*8 + "ooo" + "k..",
       ".k" + "oooo" + "w"*8 + "oooo" + "k.", ".k" + "oooo" + "w"*8 + "oooo" + "k.",
       ".k" + "wwwk" + "o"*8 + "kwww" + "k.", ".." + "k"*16 + ".."]
# shift the ear rows so the head is centred (rows 0-3 were drawn 1px left)
DOG[:4] = ["." + r[:-1] for r in DOG[:4]]

MINI_PC = [".kkkkkkkkkkkkk..", ".kbbbbbbbbbbbk..", ".kb" + "k"*9 + "bk..", ".kbk" + "t"*7 + "kbk..",
           ".kbk" + "t"*7 + "kbk..", ".kbk" + "t"*7 + "kbk..", ".kbk" + "t"*7 + "kbk..",
           ".kb" + "k"*9 + "bk..", ".k" + "b"*8 + "g" + "bb" + "k..", ".kkkkkkkkkkkkk..",
           "....kkbbbbkk....", ".kkkkkkkkkkkkkk.", ".kbbbbbbbbbbbbk.", ".kbkkkkbbbbkkbk.", ".kkkkkkkkkkkkkk."]
ROCKET = ["..kkk.............", "..kppkkkkkkkkk....", "yokwwwwwwwkttkwkk.", "oykwwwwwwwkttkwwwk",
          "yokwwwwwwwkkkkwkk.", "..kppkkkkkkkkk....", "..kkk............."]
LEAF = ["......kkkk", "....kkgggk", "...kgggGgk", "..kggGggk.", ".kgGgggk..", ".kGgggk...", "kGkkkk....", "k........."]
FACE = ["...kkkkkk...", "..kwwwwwwk..", ".kwwwwwwwwk.", ".kwkkwwkkwk.", ".kwwwwwwwwk.", ".kwwwkkwwwk.",
        ".kwwwwwwwwk.", ".kwwkkkkwwk.", "..kwwwwwwk..", "...kkkkkk..."]
FACE = [r[:6] + r[6:].replace('w', 't') for r in FACE]
ARROW_R = ["kk....", "kWk...", "kWWk..", "kWWWk.", "kWWWWk", "kWWWk.", "kWWk..", "kWk...", "kk...."]

for name, sprite in list(globals().items()):
    if name.isupper() and isinstance(sprite, list) and sprite and isinstance(sprite[0], str):
        assert len({len(r) for r in sprite}) == 1, (name, [len(r) for r in sprite])

ANIM = """
@keyframes twinkle{0%,100%{opacity:1}50%{opacity:.15}}
.tw1{animation:twinkle 2.4s steps(4) infinite}.tw2{animation:twinkle 3.1s steps(4) .8s infinite}.tw3{animation:twinkle 2.7s steps(4) 1.6s infinite}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1s steps(1) infinite}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}.bob{animation:bob 1.6s steps(2) infinite}
@keyframes spin{to{transform:rotate(360deg)}}
"""


# ================================================================ HERO
def hero():
    W, H = 1000, 640
    s = Svg(W, H, 'AKSHAY - Full Stack Developer',
            'A retro 90s web page header: AKSHAY, Full Stack Developer based in Kolkata, India, '
            'beside a pixel-art beige computer whose screen shows a folder named akshay.exe.')
    s.css.append(ANIM + """
@keyframes flick{0%,92%,100%{opacity:.18}95%{opacity:.32}}.scan{animation:flick 4s steps(1) infinite}
@keyframes cur{0%,100%{transform:translate(0,0)}40%{transform:translate(8px,-22px)}70%{transform:translate(-4px,-30px)}}
.cur{animation:cur 6s steps(12) infinite}
@keyframes sweep{0%{transform:translateY(0)}100%{transform:translateY(146px)}}.sweep{animation:sweep 3.5s linear infinite}
""")
    grid_bg(s, W, H)
    dots_pattern(s, 'burst', '#7a5fe0', 7, 1.6, PURPLE)
    dots_pattern(s, 'floor', '#3b2d86', 6, 1.3)
    dots_pattern(s, 'scanl', '#000', 4, 0)
    s.defs.append('<pattern id="lines" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="2" fill="#000"/></pattern>')
    s.add(rect(0, 0, W, H, 'none', INK, 8))

    # -- nav
    s.add(planet(66, 58, 17))
    s.text(104, 54, 'AKSHUKISKU', 'SILK', 22, TEAL)
    s.text(104, 78, '.DEV STUDIO', 'SILK', 16, BEIGE)
    nav = ['HOME', 'ABOUT', 'STACK', 'WORK', 'CONTACT']
    x = 370
    for i, n in enumerate(nav):
        wdt = text_width(n, 'SILK', 17)
        s.text(x, 66, n, 'SILK', 17, ORANGE if i == 0 else BEIGE)
        if i == 0:
            s.add(rect(x - 2, 76, wdt + 4, 4, ORANGE, extra=' shape-rendering="crispEdges"'))
        x += wdt + 34
    bw = text_width('SAY HI', 'SILK', 17) + 36
    s.add(f'<g shape-rendering="crispEdges">{rect(W - 40 - bw, 38, bw, 42, "none", TEAL, 3)}</g>')
    s.text(W - 40 - bw/2, 66, 'SAY HI', 'SILK', 17, TEAL, 'middle')

    # -- starburst + floor behind the computer
    s.add(f'<g transform="translate(750 205)"><g style="animation:spin 60s linear infinite">'
          f'{starburst(0, 0, 150, 98, 14, "url(#burst)")}</g></g>')
    s.add(f'<ellipse cx="700" cy="560" rx="250" ry="44" fill="url(#floor)"/>')

    # -- computer
    c = []
    mx, my, mw, mh = 585, 160, 280, 240
    c.append(rect(mx + 8, my + 8, mw, mh, DEEP))
    c.append(rect(mx, my, mw, mh, INK))
    c.append(rect(mx + 4, my + 4, mw - 8, mh - 8, BEIGE))
    c.append(rect(mx + 4, my + 4, mw - 8, 6, CREAM) + rect(mx + 4, my + 4, 6, mh - 8, CREAM))
    c.append(rect(mx + mw - 12, my + 4, 8, mh - 8, BEIGE_D) + rect(mx + 4, my + mh - 12, mw - 8, 8, BEIGE_D))
    c.append(rect(mx + 22, my + 22, mw - 44, mh - 70, BEIGE_DD))
    sx, sy, sw_, sh = mx + 32, my + 32, mw - 64, mh - 90
    c.append(rect(sx - 4, sy - 4, sw_ + 8, sh + 8, INK))
    c.append(rect(sx, sy, sw_, sh, TEAL_D))
    c.append(rect(sx + 6, sy + 6, sw_ - 12, sh - 12, TEAL))
    s.add(f'<g shape-rendering="crispEdges">{"".join(c)}</g>')
    s.defs.append(f'<clipPath id="scr"><rect x="{sx}" y="{sy}" width="{sw_}" height="{sh}"/></clipPath>')
    s.add(pix(FOLDER, sx + sw_/2 - 35, sy + 22, 5))
    s.text(sx + sw_/2, sy + 100, 'akshay.exe', 'VT', 26, CREAM, 'middle')
    s.add(f'<g clip-path="url(#scr)"><rect x="{sx}" y="{sy}" width="{sw_}" height="{sh}" fill="url(#lines)" class="scan"/>'
          f'<g class="sweep"><rect x="{sx}" y="{sy - 10}" width="{sw_}" height="10" fill="{CREAM}" opacity=".12"/></g></g>')
    s.add(f'<g class="cur">{pix(CURSOR, sx + sw_ - 40, sy + 56, 4)}</g>')
    # bezel details
    s.add(f'<g shape-rendering="crispEdges">{rect(mx + mw - 74, my + mh - 34, 18, 8, BEIGE_DD)}{rect(mx + mw - 50, my + mh - 34, 18, 8, BEIGE_DD)}'
          f'{rect(mx + 30, my + mh - 34, 40, 8, BEIGE_DD)}</g>')
    # neck + case
    k = []
    k.append(rect(675, 400, 100, 16, INK) + rect(679, 400, 92, 12, BEIGE_D))
    cx0, cy0, cw, ch = 560, 414, 330, 74
    k.append(rect(cx0 + 8, cy0 + 8, cw, ch, DEEP) + rect(cx0, cy0, cw, ch, INK) + rect(cx0 + 4, cy0 + 4, cw - 8, ch - 8, BEIGE))
    k.append(rect(cx0 + 4, cy0 + 4, cw - 8, 5, CREAM) + rect(cx0 + 4, cy0 + ch - 12, cw - 8, 8, BEIGE_D))
    k.append(rect(cx0 + 26, cy0 + 24, 60, 14, INK) + rect(cx0 + 30, cy0 + 28, 52, 6, BEIGE_DD))
    k.append(rect(cx0 + 170, cy0 + 22, 130, 20, INK) + rect(cx0 + 174, cy0 + 26, 122, 4, '#3a3355'))
    k.append(rect(cx0 + 174, cy0 + 32, 122, 6, BEIGE_D))
    s.add(f'<g shape-rendering="crispEdges">{"".join(k)}</g>')
    s.add(f'<rect x="{cx0 + 280}" y="{cy0 + 50}" width="10" height="6" fill="{GREEN}" class="blink" shape-rendering="crispEdges"/>')
    # keyboard (skewed)
    kb = [rect(0, 0, 330, 58, INK), rect(4, 4, 322, 50, BEIGE), rect(4, 46, 322, 8, BEIGE_D)]
    for row in range(3):
        n = 14 - row
        for i in range(n):
            kb.append(rect(14 + row * 10 + i * 21.5, 9 + row * 12, 17, 9, BEIGE_D))
    kb.append(rect(80, 45, 160, 6, BEIGE_D))
    s.add(f'<g transform="translate(530 512) skewX(-24)" shape-rendering="crispEdges">{rect(8, 8, 330, 58, DEEP)}{"".join(kb)}</g>')
    s.add(f'<path d="M890 470c40 0 50 40 20 70s-10 60 30 50" fill="none" stroke="{PURPLE2}" stroke-width="4"/>')

    # -- sparkles
    s.add(pix(SPARK, 548, 128, 4, cls='tw1'))
    s.add(pix(SPARK_S, 548, 300, 4, cls='tw2'))
    s.add(pix(SPARK, 470, 372, 5, cls='tw3'))
    s.add(pix(SPARK_S, 870, 120, 4, cls='tw2'))

    # -- headline
    s.shadow_text(40, 218, 'AKSHAY', 'PX', 82, ORANGE, DEEP, 7)
    s.shadow_text(40, 322, '</DEV>', 'PX', 82, TEAL, DEEP, 7)
    s.text(40, 384, 'FULL STACK DEVELOPER.', 'VT', 38, BEIGE)
    s.text(40, 420, 'BUILD. SHIP. LEARN. REPEAT.', 'VT', 38, BEIGE)
    tw = text_width('BUILD. SHIP. LEARN. REPEAT.', 'VT', 38)
    s.add(f'<rect x="{40 + tw + 6}" y="396" width="14" height="28" fill="{ORANGE}" class="blink"/>')

    # -- buttons
    b1 = '+ VIEW WORK'; b2 = 'LEARN MORE'
    w1 = text_width(b1, 'SILK', 18) + 40; w2 = text_width(b2, 'SILK', 18) + 40
    s.add(f'<g shape-rendering="crispEdges">{rect(46, 456, w1, 46, DEEP)}{rect(40, 450, w1, 46, TEAL)}</g>')
    s.text(40 + w1/2, 480, b1, 'SILK', 18, INK, 'middle')
    x2 = 40 + w1 + 22
    s.add(f'<g shape-rendering="crispEdges">{rect(x2, 450, w2, 46, "none", ORANGE, 3)}</g>')
    s.text(x2 + w2/2, 480, b2, 'SILK', 18, ORANGE, 'middle')

    # -- globe line
    s.add(f'<g transform="translate(72 568)">{globe(0, 0, 28)}</g>')
    s.text(118, 562, 'BASED IN KOLKATA, INDIA.', 'SILK', 16, TEAL)
    s.text(118, 588, 'INDEPENDENT. OPEN TO COLLABS.', 'SILK', 16, TEAL)

    # -- side icon rail
    icons = [(HOUSE, 'HOME'), (DOC, 'ABOUT'), (None, 'WORK'), (MAIL, 'CONTACT')]
    for i, (sp, lab) in enumerate(icons):
        cy = 120 + i * 92
        if sp is None:
            s.add(planet(940, cy + 22, 13, PURPLE2, PURPLE_D, ORANGE, 3))
        else:
            s.add(pix(sp, 940 - 24, cy, 4))
        s.text(940, cy + 70, lab, 'SILK', 12, BEIGE, 'middle')

    # -- best viewed badge
    s.add(frame(840, 528, 140, 76, PURPLE_D, PURPLE2, 3, None))
    s.text(910, 552, 'BEST VIEWED IN', 'SILK', 11, BEIGE, 'middle')
    s.text(910, 578, 'DARK MODE', 'VT', 28, CREAM, 'middle')
    s.text(910, 594, 'ANY RESOLUTION', 'SILK', 9, BEIGE_D, 'middle')
    s.save('hero.svg')


# ================================================================ HELLO STRIP
def hello():
    W, H = 1000, 132
    s = Svg(W, H, 'Hello',
            'Hello! I build scalable, performant and impactful web experiences. Badges: Next.js ready, '
            'React friendly, AI and ML curious, always learning.')
    s.css.append(ANIM + '@keyframes needle{0%,100%{transform:rotate(-55deg)}50%{transform:rotate(50deg)}}'
                 '.needle{animation:needle 3s steps(10) infinite;transform-origin:0 0}'
                 '.orbit{animation:spin 8s linear infinite;transform-origin:0 0;transform-box:view-box}')
    s.add(rect(0, 0, W, H, ORANGE))
    s.add(rect(0, 0, W, 6, ORANGE_D) + rect(0, H - 6, W, 6, ORANGE_D))
    s.add(f'<g class="bob">{pix(SMILEY, 34, 36, 5)}</g>')
    s.text(112, 84, 'HELLO!', 'PX', 30, INK)
    s.text(300, 52, 'I build scalable,', 'VT', 26, INK)
    s.text(300, 76, 'performant, impactful', 'VT', 26, INK)
    s.text(300, 100, 'web experiences.', 'VT', 26, INK)
    s.add(rect(562, 26, 3, 80, INK))
    cols = [622, 720, 818, 920]
    # Next.js style N box
    x = cols[0]
    s.add(frame(x - 22, 22, 44, 44, TEAL, INK, 3, INK, 4))
    s.text(x, 58, 'N', 'PX', 26, INK, 'middle')
    # atom
    x = cols[1]
    orb = ''.join(f'<ellipse rx="24" ry="9" fill="none" stroke="{INK}" stroke-width="5" transform="rotate({a})"/>'
                  f'<ellipse rx="24" ry="9" fill="none" stroke="{TEAL}" stroke-width="2.5" transform="rotate({a})"/>' for a in (0, 60, 120))
    s.add(f'<g transform="translate({x} 44)">{orb}<circle r="5" fill="{INK}"/></g>')
    # chip
    s.add(pix(ICON_CHIP, cols[2] - 28, 20, 4))
    # gauge
    x = cols[3]
    g = f'<path d="M{x-26} 64a26 26 0 0 1 52 0z" fill="{INK}"/>'
    g += f'<path d="M{x-21} 64a21 21 0 0 1 42 0" fill="none" stroke="{TEAL}" stroke-width="3" stroke-dasharray="3 5"/>'
    g += f'<path d="M{x+8} 46a21 21 0 0 1 13 18" fill="none" stroke="{RED}" stroke-width="4"/>'
    s.add(g)
    s.add(f'<g transform="translate({x} 62)"><g class="needle"><rect x="-2" y="-20" width="4" height="20" fill="{ORANGE}"/></g></g>')
    s.add(f'<circle cx="{x}" cy="62" r="4" fill="{CREAM}"/>')
    labels = [('NEXT.JS', 'READY'), ('REACT', 'FRIENDLY'), ('AI + ML', 'CURIOUS'), ('ALWAYS', 'LEARNING')]
    for x, (a, b) in zip(cols, labels):
        s.text(x, 92, a, 'SILK', 13, INK, 'middle')
        s.text(x, 108, b, 'SILK', 13, INK, 'middle')
    s.save('hello.svg')


# ================================================================ SERVICES
def services():
    W, H = 1000, 316
    s = Svg(W, H, 'What I build',
            'Four retro windows: Full-stack web apps with React.js, Next.js, Node.js, Express.js and Django; '
            'frontend experiences with Tailwind CSS, Shadcn UI, Zustand and TanStack Query; APIs and data with REST, '
            'MongoDB, Supabase and Appwrite; AI and computer vision with TensorFlow, Keras, OpenCV and Python.')
    s.css.append(ANIM + '.hov{animation:bob 2s steps(2) infinite}.d1{animation-delay:.5s}.d2{animation-delay:1s}.d3{animation-delay:1.5s}')
    dots_pattern(s, 'paper', '#e6d6b0', 8, 1, '#efe2c2')
    s.add(rect(0, 0, W, H, 'url(#paper)'))
    s.add(rect(0, 0, W, H, 'none', INK, 8))
    cards = [('FULL-STACK', ICON_STACK, ['Web apps end to end:', 'React.js, Next.js,', 'Node.js, Express,', 'Django.']),
             ('FRONTEND', ICON_FRONT, ['Bold, fast UIs with', 'Tailwind CSS, Shadcn', 'UI, Zustand and', 'TanStack Query.']),
             ('APIS + DATA', ICON_DB, ['REST APIs wired to', 'MongoDB, Supabase', 'and Appwrite.']),
             ('AI + VISION', ICON_EYE, ['Computer vision and', 'ML with TensorFlow,', 'Keras, OpenCV and', 'Python.'])]
    cw, gap = 212, 22
    x0 = (W - (4 * cw + 3 * gap) - 6) / 2
    for i, (t, icon, lines) in enumerate(cards):
        x = x0 + i * (cw + gap)
        top = window(s, x, 26, cw, 262, t, PURPLE, CREAM, buttons=1)
        s.add(f'<g class="hov d{i}">{pix(icon, x + cw/2 - len(icon[0])*5/2, top + 14, 5)}</g>')
        for j, ln in enumerate(lines):
            s.text(x + 16, top + 120 + j * 22, ln, 'VT', 22, INK)
    s.save('services.svg')


# ================================================================ STACK
def stack():
    rows = [('LANGUAGES', ['JavaScript', 'TypeScript', 'Python'], YELLOW),
            ('FRONTEND', ['HTML', 'CSS', 'React.js', 'Next.js', 'Tailwind CSS', 'Shadcn UI'], TEAL),
            ('BACKEND', ['Node.js', 'Express.js', 'Django', 'REST APIs'], ORANGE),
            ('DATA + BAAS', ['MongoDB', 'Supabase', 'Appwrite'], GREEN),
            ('STATE', ['Zustand', 'Redux Toolkit', 'TanStack Query'], PINK),
            ('AI / ML', ['TensorFlow', 'Keras', 'OpenCV'], PURPLE2),
            ('TOOLS', ['Git', 'GitHub', 'VS Code', 'Postman', 'Figma'], BEIGE_D)]
    n = sum(len(r[1]) for r in rows)
    W, H = 1000, 128 + len(rows) * 50 + 34
    s = Svg(W, H, 'Tech stack',
            'A retro terminal window listing the stack by layer. ' +
            '. '.join(f'{a}: {", ".join(b)}' for a, b, _ in rows) + '.')
    s.css.append(ANIM + '@keyframes fill{0%{width:0}80%,100%{width:156px}}.bar{animation:fill 4s steps(13) infinite}')
    grid_bg(s, W, H, PURPLE_D, '#3d3190', 24, 'g2')
    s.add(rect(0, 0, W, H, 'none', INK, 8))
    ww = 722
    top = window(s, 26, 24, ww, H - 54, 'C:\\> STACK.EXE', TEAL_D, DEEP, CREAM, buttons=3)
    s.text(48, top + 34, 'C:\\>', 'VT', 26, GREEN)
    s.text(48 + text_width('C:\\>', 'VT', 26) + 8, top + 34, f'dir /stack  -- {n} tools, {len(rows)} layers', 'VT', 26, BEIGE)
    y = top + 60
    for lab, items, col in rows:
        s.add(f'<g shape-rendering="crispEdges">{rect(48, y + 9, 10, 10, col)}</g>')
        s.text(68, y + 21, lab, 'SILK', 14, col)
        x = 196
        for it in items:
            w = text_width(it, 'VT', 22) + 16
            s.add(f'<g shape-rendering="crispEdges">{rect(x + 3, y + 3, w, 30, INK)}{rect(x, y, w, 30, BEIGE)}{rect(x, y + 26, w, 4, BEIGE_D)}</g>')
            s.text(x + 8, y + 22, it, 'VT', 22, INK)
            x += w + 9
        assert x < 26 + ww - 10, (lab, x)
        y += 50
    s.text(48, y + 14, 'C:\\>', 'VT', 26, GREEN)
    s.add(f'<rect x="{48 + text_width("C:\\>", "VT", 26) + 8}" y="{y - 4}" width="12" height="22" fill="{BEIGE}" class="blink"/>')

    # side panel
    sx, sw_ = 26 + ww + 26, W - (26 + ww + 26) - 32
    top2 = window(s, sx, 24, sw_, 236, 'SYSTEM', PURPLE, CREAM, buttons=1)
    s.text(sx + sw_/2, top2 + 54, f'{n}', 'PX', 40, ORANGE, 'middle')
    s.text(sx + sw_/2, top2 + 80, 'TOOLS LOADED', 'SILK', 13, INK, 'middle')
    s.text(sx + sw_/2, top2 + 124, f'{len(rows)}', 'PX', 40, TEAL_D, 'middle')
    s.text(sx + sw_/2, top2 + 150, 'LAYERS DEEP', 'SILK', 13, INK, 'middle')
    top3 = window(s, sx, 286, sw_, 150, 'INSTALLING...', ORANGE, CREAM, INK, buttons=1)
    s.text(sx + 18, top3 + 34, 'more tools.exe', 'VT', 24, INK)
    bx = sx + 18
    s.add(f'<g shape-rendering="crispEdges">{rect(bx, top3 + 50, 164, 26, INK)}</g>')
    s.add(f'<rect x="{bx + 4}" y="{top3 + 54}" width="156" height="18" fill="{TEAL}" class="bar" shape-rendering="crispEdges"/>')
    s.text(sx + 18, top3 + 98, 'ALWAYS ADDING MORE', 'SILK', 12, INK)
    s.add(pix(SPARK, sx + sw_ - 44, H - 64, 4, cls='tw1'))
    s.add(pix(SPARK_S, sx + 22, H - 52, 4, cls='tw2'))
    s.add(planet(sx + sw_/2, H - 40, 14, PURPLE2, PURPLE_D, ORANGE, 3))
    s.save('stack.svg')


# ================================================================ PROJECTS
def zigzag(x, y, n, col, step=10):
    d = f'M{x} {y}' + ''.join(f'l{step} {-step if i % 2 == 0 else step}' for i in range(n))
    return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="4" stroke-linejoin="miter"/>'


def projects():
    W, H = 1000, 432
    s = Svg(W, H, 'Featured projects',
            'StartupSphere+: a startup ecosystem platform connecting founders, investors and mentors, with role-based dashboards. '
            'Deepfake AI Detection: detects deepfake media using Python, Django, TensorFlow/Keras and computer vision. '
            'AGRI-VISION: crop and plant disease management with prediction workflows and role-based admin. '
            'Beside them, a developer ID panel: Full Stack Developer, Independent / Student, Kolkata, India, '
            'focused on React / Next.js and AI / ML.')
    s.css.append(ANIM + """
@keyframes fly{0%,100%{transform:translate(0,0)}50%{transform:translate(6px,-4px)}}.fly{animation:fly 1.2s steps(2) infinite}
@keyframes flame{0%,100%{opacity:1}50%{opacity:.3}}.flame{animation:flame .4s steps(1) infinite}
@keyframes scanY{0%{transform:translateY(0)}100%{transform:translateY(118px)}}.scanY{animation:scanY 2.2s steps(22) infinite alternate}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}.pulse{animation:pulse 1.4s steps(2) infinite}
""")
    s.add(rect(0, 0, W, H, TEAL_D))
    dots_pattern(s, 'tdots', TEAL, 10, 1.2)
    s.add(rect(0, 0, W, H, 'url(#tdots)'))
    for y in (60, 190, 320):
        s.add(zigzag(-4, y, 2, TEAL, 10))
        s.add(zigzag(W - 18, y + 70, 2, YELLOW, 8))
    s.add(rect(0, 0, W, H, 'none', INK, 8))

    wx, ww = 30, 690
    top = window(s, wx, 26, ww, H - 56, 'FEATURED PROJECTS', PURPLE, CREAM, buttons=3)
    cw, gap = 204, 19
    cx0 = wx + (ww - (3 * cw + 2 * gap)) / 2 - 2
    projs = [('STARTUPSPHERE+', 'platform', ['Founders, investors', 'and mentors, with', 'role-based dashboards.']),
             ('DEEPFAKE AI', 'ai / ml', ['Spots deepfake media', 'with Django, Keras', 'and computer vision.']),
             ('AGRI-VISION', 'agritech', ['Crop + plant disease', 'care, predictions and', 'admin workflows.'])]
    ty = top + 18
    th = 150
    for i, (name, tag, lines) in enumerate(projs):
        x = cx0 + i * (cw + gap)
        s.add(frame(x, ty, cw, th, DEEP, INK, 4, BEIGE_DD, 4))
        s.defs.append(f'<clipPath id="th{i}"><rect x="{x+4}" y="{ty+4}" width="{cw-8}" height="{th-8}"/></clipPath>')
        ix, iy = x + 4, ty + 4
        if i == 0:
            for (px_, py_) in [(20, 22), (150, 18), (176, 80), (34, 108), (110, 120), (90, 30)]:
                s.add(pix(SPARK_S, ix + px_, iy + py_, 2, cls='tw' + str(px_ % 3 + 1)))
            s.text(ix + cw - 16, iy + 18, 'PITCH . FUND . GROW', 'SILK', 8, BEIGE, 'end')
            s.shadow_text(ix + 12, iy + 52, 'STARTUP', 'PX', 17, CREAM, PURPLE2, 2)
            s.shadow_text(ix + 12, iy + 76, 'SPHERE+', 'PX', 17, ORANGE, ORANGE_D, 2)
            s.add(f'<g class="fly"><g transform="rotate(-18 {ix+120} {iy+108})">'
                  f'<g class="flame">{pix(["yo", "oy", "yo"], ix + 70, iy + 102, 4)}</g>{pix(ROCKET, ix + 78, iy + 96, 4)}</g></g>')
        elif i == 1:
            g = f'<g clip-path="url(#th{i})">'
            bands = [PURPLE_D, PURPLE, '#7a4bb8', '#b2509f', '#e0647f', ORANGE]
            for b, col in enumerate(bands):
                g += rect(ix, iy + b * 24, cw - 8, 24, col)
            g += '</g>'
            s.add(f'<g shape-rendering="crispEdges">{g}</g>')
            s.add(pix(FACE, ix + 116, iy + 22, 6))
            s.add(f'<g clip-path="url(#th{i})"><g class="scanY"><rect x="{ix + 108}" y="{iy + 14}" width="88" height="4" fill="{GREEN}"/></g></g>')
            s.add(f'<g shape-rendering="crispEdges">{rect(ix + 108, iy + 14, 88, 82, "none", GREEN, 2)}</g>')
            s.shadow_text(ix + 12, iy + 44, 'DEEP', 'PX', 17, YELLOW, INK, 2)
            s.shadow_text(ix + 12, iy + 68, 'FAKE?', 'PX', 17, YELLOW, INK, 2)
            s.add(frame(ix + 12, iy + 104, 84, 26, TEAL, INK, 2, None))
            s.text(ix + 54, iy + 122, 'REAL 12%', 'SILK', 9, INK, 'middle')
            s.add(frame(ix + 104, iy + 104, 88, 26, RED, INK, 2, None))
            s.text(ix + 148, iy + 122, 'FAKE 88%', 'SILK', 9, CREAM, 'middle', ' class="pulse"')
        else:
            s.add(f'<g shape-rendering="crispEdges">{rect(ix + 10, iy + 10, cw - 28, th - 28, "none", GREEN_D, 2)}</g>')
            s.text(ix + 22, iy + 42, 'AGRI-VISION', 'PX', 13, GREEN)
            s.text(ix + 22, iy + 60, 'CROP HEALTH SUITE', 'SILK', 9, BEIGE)
            for j, it in enumerate(['> SCAN LEAF', '> PREDICT', '> ADMIN']):
                s.text(ix + 22, iy + 84 + j * 16, it, 'SILK', 10, CREAM)
            s.add(f'<g class="bob">{pix(LEAF, ix + 140, iy + 78, 5)}</g>')
        s.text(x + 2, ty + th + 32, name, 'SILK', 16, INK)
        s.text(x + 2, ty + th + 50, tag, 'VT', 20, TEAL_D)
        for j, ln in enumerate(lines):
            s.text(x + 2, ty + th + 78 + j * 21, ln, 'VT', 21, INK)

    # sidebar: dev id
    sx = wx + ww + 30
    sw_ = W - sx - 34
    s.add(frame(sx, 26, sw_, 286, TEAL_DD, INK, 4, INK, 6))
    s.add(f'<g shape-rendering="crispEdges">{rect(sx + 4, 30, sw_ - 8, 36, TEAL_D)}{rect(sx + 4, 66, sw_ - 8, 3, INK)}</g>')
    s.text(sx + 18, 55, 'DEV ID #0001', 'SILK', 16, CREAM)
    fields = [(HOUSE, 'ROLE', 'Full Stack Dev'), (DOC, 'STATUS', 'Indie / Student'),
              (None, 'BASE', 'Kolkata, India'), (ICON_CHIP, 'FOCUS', 'React/Next, AI/ML')]
    for j, (ic, k_, v) in enumerate(fields):
        y = 92 + j * 52
        if ic is None:
            s.add(f'<g transform="translate({sx + 30} {y + 12})">{globe(0, 0, 11, YELLOW)}</g>')
        else:
            sc = 2 if len(ic[0]) <= 12 else 1.6
            s.add(pix(ic, sx + 30 - len(ic[0]) * sc / 2, y + 12 - len(ic) * sc / 2, sc))
        s.text(sx + 54, y + 6, k_, 'SILK', 11, YELLOW)
        s.text(sx + 54, y + 28, v, 'VT', 22, CREAM)
    fy = 326
    s.add(frame(sx, fy, sw_, 76, DEEP, ORANGE, 3, INK, 6))
    s.add(pix(MINI_PC, sx + 14, fy + 14, 3))
    s.text(sx + 70, fy + 33, 'FOLLOW ON', 'SILK', 15, ORANGE)
    s.text(sx + 70, fy + 57, 'GITHUB', 'SILK', 15, ORANGE)
    s.add(pix(ARROW_R, sx + sw_ - 34, fy + 25, 3, cls='blink'))
    s.save('projects.svg')


# ================================================================ SNAKE TITLE BAR
def snake_title():
    W, H = 1000, 64
    s = Svg(W, H, 'Contribution snake', 'Window title bar for the contribution graph below: SNAKE.EXE, feeding on commits.')
    s.css.append(ANIM)
    s.add(rect(0, 0, W, H, INK))
    s.add(f'<g shape-rendering="crispEdges">{rect(4, 4, W - 8, H - 8, PURPLE)}{rect(4, 4, W - 8, 4, PURPLE2)}</g>')
    s.text(28, 41, 'SNAKE.EXE', 'SILK', 20, CREAM)
    s.text(28 + text_width('SNAKE.EXE', 'SILK', 20) + 22, 40, '-- feeding on my commits, refreshed every 12h', 'VT', 25, BEIGE)
    s.add(pix(SPARK_S, 860, 26, 4, cls='tw1'))
    bx = W - 4 - 12 - 28
    for g in ('x', 'max', 'min'):
        b = rect(bx, 18, 28, 28, BEIGE, INK, 2)
        if g == 'x':
            b += f'<path d="M{bx+8} 26l12 12M{bx+20} 26l-12 12" stroke="{INK}" stroke-width="3"/>'
        elif g == 'max':
            b += rect(bx + 8, 26, 12, 12, 'none', INK, 2.5)
        else:
            b += rect(bx + 8, 35, 12, 3, INK)
        s.add(f'<g shape-rendering="crispEdges">{b}</g>')
        bx -= 34
    s.save('snake-title.svg')


# ================================================================ CONNECT / FOOTER
def connect():
    W, H = 1000, 262
    s = Svg(W, H, "Let's connect",
            "Footer: Let's build something rad. Bring your ideas, I'll handle the code. Find me on GitHub at @akshukisku. "
            'Level up: always learning, 76 percent. A pixel shiba says woof, thanks for visiting.')
    s.css.append(ANIM + '@keyframes lvl{0%{width:0}60%,100%{width:139px}}.lvl{animation:lvl 5s steps(19) infinite}'
                 '@keyframes wag{0%,100%{transform:rotate(-4deg)}50%{transform:rotate(4deg)}}'
                 '.wag{animation:wag 1s steps(2) infinite;transform-box:fill-box;transform-origin:50% 100%}')
    s.add(rect(0, 0, W, H, PURPLE))
    dots_pattern(s, 'pdots', '#5846b5', 8, 1.2)
    s.add(rect(0, 0, W, H - 44, 'url(#pdots)'))
    s.add(rect(0, H - 44, W, 44, DEEP))
    s.add(rect(0, 0, W, H, 'none', INK, 8))

    s.add(pix(MINI_PC, 26, 46, 7))
    s.text(150, 60, "LET'S BUILD", 'SILK', 20, CREAM)
    s.text(150, 86, 'SOMETHING RAD', 'SILK', 20, CREAM)
    s.text(150, 118, 'Bring your ideas.', 'VT', 24, BEIGE)
    s.text(150, 140, "I'll handle the code.", 'VT', 24, BEIGE)
    uw = text_width('github.com/akshukisku', 'VT', 22) + 24
    s.add(frame(150, 156, uw, 34, CREAM, INK, 3, None))
    s.text(162, 180, 'github.com/akshukisku', 'VT', 22, INK)

    s.add(f'<path d="M376 30V196" stroke="{BEIGE_D}" stroke-width="3" stroke-dasharray="6 6"/>')
    s.text(400, 56, 'FIND ME ON', 'SILK', 18, CREAM)
    for j, it in enumerate(['GITHUB  @akshukisku', 'BASE  KOLKATA, IN', 'STATUS  OPEN TO COLLABS']):
        s.add(f'<g shape-rendering="crispEdges">{rect(402, 76 + j * 26, 6, 6, YELLOW)}</g>')
        s.text(416, 84 + j * 26, it, 'SILK', 11, BEIGE)
    s.add(planet(540, 186, 16))
    s.add(pix(SPARK_S, 572, 150, 4, cls='tw1'))

    s.add(f'<path d="M608 30V196" stroke="{BEIGE_D}" stroke-width="3" stroke-dasharray="6 6"/>')
    s.text(632, 56, 'LEVEL UP', 'SILK', 18, CREAM)
    s.text(632, 84, 'Always learning.', 'VT', 22, BEIGE)
    s.add(frame(632, 100, 150, 34, CREAM, INK, 3, None))
    s.add(f'<rect x="637" y="105" width="139" height="24" fill="{TEAL}" class="lvl" shape-rendering="crispEdges"/>')
    s.add(frame(632, 146, 150, 34, TEAL_D, INK, 3, None))
    s.text(707, 169, 'XP 76%', 'SILK', 13, CREAM, 'middle')

    # dog + bubble
    s.add(f'<g class="bob">{pix(DOG, 818, 100, 4.5)}</g>')
    s.add(frame(872, 34, 88, 40, CREAM, INK, 3, None))
    s.add(f'<path d="M888 71l-10 16 22-13z" fill="{INK}"/><path d="M890 70l-6 9 12-8z" fill="{CREAM}"/>')
    s.text(916, 62, 'WOOF!', 'SILK', 15, INK, 'middle', ' class="blink"' if False else '')
    s.text(982, 168, 'THANKS FOR', 'SILK', 10, CREAM, 'end')
    s.text(970, 186, 'VISITING!', 'SILK', 10, CREAM, 'end')
    s.add(pix(HEART, 973, 176, 1.6))

    # bottom bar
    msg1 = '(C) 1999-2026 AKSHAY  *  MADE WITH '
    msg2 = ' AND PIXELS'
    w1 = text_width(msg1, 'SILK', 13); w2 = text_width(msg2, 'SILK', 13)
    total = w1 + 16 + w2
    x = (W - total) / 2
    s.text(x, H - 17, msg1, 'SILK', 13, BEIGE_D)
    s.add(pix(HEART, x + w1 + 1, H - 30, 2))
    s.text(x + w1 + 16, H - 17, msg2, 'SILK', 13, BEIGE_D)
    s.save('connect.svg')


# ================================================================ BUTTON
def button():
    W, H = 320, 76
    s = Svg(W, H, 'GitHub @akshukisku', 'Retro button: follow @akshukisku on GitHub.')
    s.css.append(ANIM)
    s.add(f'<g shape-rendering="crispEdges">{rect(8, 10, W - 14, H - 16, INK)}{rect(2, 4, W - 14, H - 16, INK)}'
          f'{rect(6, 8, W - 22, H - 24, TEAL)}{rect(6, 8, W - 22, 4, "#5fe0d8")}{rect(6, H - 20, W - 22, 4, TEAL_D)}</g>')
    s.add(pix(MINI_PC, 18, 16, 2.6))
    s.text(64, 46, 'GITHUB @AKSHUKISKU', 'SILK', 14, INK)
    s.add(pix(ARROW_R, W - 46, 25, 3, cls='blink'))
    s.save('btn-github.svg')


if __name__ == '__main__':
    hero(); hello(); services(); stack(); projects(); snake_title(); connect(); button()
