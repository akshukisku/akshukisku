"""Build the techwear / magazine README panels (assets/tw-*.svg) for github.com/akshukisku.

The README can't run the GSAP site, so each section of portfolio/index.html is redrawn
here as a self-contained SVG with CSS animations (GitHub plays those inside <img>).
Fonts are subset and embedded; the photo is embedded as JPEG.

Usage: FONTDIR=<folder of unpacked @fontsource packages> python3 tools/build_techwear.py portfolio/akshay.webp assets
"""
import base64, io, os, re, sys, html, math, random
import numpy as np
from PIL import Image, ImageEnhance, ImageDraw, ImageOps
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'portfolio', 'tools'))
from glyphs import word  # custom techno wordmark glyphs

FD = os.environ.get('FONTDIR', 'fonts')
PHOTO, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

FONTS = {
    'ANTON': f'{FD}/fontsource-anton/package/files/anton-latin-400-normal.woff2',
    'A9': f'{FD}/fontsource-archivo/package/files/archivo-latin-900-normal.woff2',
    'A8': f'{FD}/fontsource-archivo/package/files/archivo-latin-800-normal.woff2',
    'A5': f'{FD}/fontsource-archivo/package/files/archivo-latin-500-normal.woff2',
    'MONO': f'{FD}/fontsource-jetbrains-mono/package/files/jetbrains-mono-latin-500-normal.woff2',
    'MONOB': f'{FD}/fontsource-jetbrains-mono/package/files/jetbrains-mono-latin-700-normal.woff2',
    'DOTO': f'{FD}/fontsource-doto/package/files/doto-latin-800-normal.woff2',
}
_tt = {k: TTFont(v) for k, v in FONTS.items()}

# Noto Sans JP ships as ~120 unicode-range slices: map every code point to its slice.
JPDIR = f'{FD}/fontsource-noto-sans-jp/package'
_jp_map = {}
for m in re.finditer(r"src: url\(\./files/(noto-sans-jp-\d+-700-normal\.woff2)\).*?unicode-range: ([^;]+);",
                     open(f'{JPDIR}/700.css').read(), re.S):
    for part in m.group(2).split(','):
        part = part.strip()[2:]
        a, _, b = part.partition('-')
        for cp in range(int(a, 16), int(b or a, 16) + 1):
            _jp_map.setdefault(cp, m.group(1))

K, K2, K3, LN = '#0b0b0b', '#131313', '#1c1c1c', '#2b2b2b'
Y, P, P2, M, W = '#efe31b', '#ebe9e2', '#d8d5cb', '#8d8b84', '#f6f5f0'


def esc(s):
    return html.escape(s, quote=True)


def tw(s, f, size, ls=0):
    t = _tt[f]; cm = t.getBestCmap(); hm = t['hmtx']; upm = t['head'].unitsPerEm
    w = 0
    for ch in s:
        g = cm.get(ord(ch))
        if g is None:
            raise ValueError(f'{ch!r} missing in {f}')
        w += hm[g][0]
    return w / upm * size + ls * len(s)


def wrap(text, f, size, width):
    lines, cur = [], ''
    for wd in text.split():
        nxt = (cur + ' ' + wd).strip()
        if tw(nxt, f, size) > width and cur:
            lines.append(cur); cur = wd
        else:
            cur = nxt
    return lines + [cur]


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h, self.title, self.desc = w, h, title, desc
        self.p, self.defs, self.css = [], [], []
        self.used = {k: set() for k in list(FONTS) + ['JP']}

    def add(self, s):
        self.p.append(s)

    def t(self, x, y, s, f='MONO', size=12, fill=K, anchor='start', ls=0, extra='', cls=''):
        if f != 'JP':
            tw(s, f, size)
        self.used[f].update(s)
        a = '' if anchor == 'start' else f' text-anchor="{anchor}"'
        l = f' letter-spacing="{ls}"' if ls else ''
        c = f' class="{cls}"' if cls else ''
        self.add(f'<text x="{x:g}" y="{y:g}" font-family="{f}" font-size="{size}" fill="{fill}"{a}{l}{c}{extra}>{esc(s)}</text>')

    def vt(self, x, y, s, f, size, fill=K, ls=0):
        """Vertical (top-to-bottom, right-to-left) text, as on Japanese magazine covers."""
        self.used[f].update(s)
        self.add(f'<text x="{x}" y="{y}" font-family="{f}" font-size="{size}" fill="{fill}" letter-spacing="{ls}" '
                 f'style="writing-mode:vertical-rl">{esc(s)}</text>')

    def mono_lines(self, x, y, lines, size=10, fill=K, lh=15, f='MONO', anchor='start'):
        for i, ln in enumerate(lines):
            self.t(x, y + i * lh, ln, f, size, fill, anchor)

    def font_css(self):
        out = []
        for k, chars in self.used.items():
            if not chars:
                continue
            if k == 'JP':
                by = {}
                for c in chars:
                    if ord(c) > 0x7f:
                        by.setdefault(_jp_map[ord(c)], set()).add(c)
                for fn, cs in by.items():
                    out.append(self._face('JP', f'{JPDIR}/files/{fn}', cs, ['*'],
                                          ','.join(f'U+{ord(c):X}' for c in sorted(cs))))
            else:
                out.append(self._face(k, FONTS[k], chars, ['kern']))
        return ''.join(out)

    @staticmethod
    def _face(fam, path, chars, feats, urange=None):
        o = subset.Options(); o.flavor = 'woff2'; o.layout_features = feats; o.name_IDs = []
        f = TTFont(path); s = subset.Subsetter(o); s.populate(text=''.join(chars | {' '})); s.subset(f)
        b = io.BytesIO(); f.flavor = 'woff2'; f.save(b)
        ur = f';unicode-range:{urange}' if urange else ''
        return f"@font-face{{font-family:'{fam}';src:url(data:font/woff2;base64,{base64.b64encode(b.getvalue()).decode()}) format('woff2'){ur}}}"

    def save(self, name):
        css = self.font_css() + 'text{white-space:pre}' + BASE_CSS + ''.join(self.css) + \
            '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
        s = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
             f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="t d"><title id="t">{esc(self.title)}</title>'
             f'<desc id="d">{esc(self.desc)}</desc><defs><style>{css}</style>{"".join(self.defs)}</defs>{"".join(self.p)}</svg>')
        open(os.path.join(OUT, name), 'w').write(s)
        print(f'{name}: {len(s) / 1024:.0f} KB')


BASE_CSS = """
.fb{transform-box:fill-box}
@keyframes bl{50%{opacity:0}}.blink{animation:bl 1s steps(1) infinite}
@keyframes up{from{opacity:0}to{opacity:1}}.up{animation:up .9s ease-out both}
@keyframes fi{from{opacity:0}to{opacity:1}}.fi{animation:fi 1.2s ease-out both}
@keyframes spin{to{transform:rotate(360deg)}}.spin{transform-box:fill-box;transform-origin:center;animation:spin 12s linear infinite}
@keyframes tw{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.25;transform:scale(.55)}}.twk{transform-box:fill-box;transform-origin:center;animation:tw 2.6s ease-in-out infinite}
@keyframes ap{from{fill-opacity:0}to{fill-opacity:1}}
"""

# ---------------------------------------------------------------- shared pieces
ICONS = {
    'cross': '<circle cx="32" cy="32" r="26" fill="none" stroke="currentColor" stroke-width="4"/><path d="M32 14v36M14 32h36" stroke="currentColor" stroke-width="4"/>',
    'in': '<g fill="currentColor"><path d="M6 6h20v8H18l12 12-4 4L14 18v8H6z"/><path d="M58 6v20h-8v-8L38 30l-4-4 12-12h-8V6z"/><path d="M6 58V38h8v8l12-12 4 4-12 12h8v8z"/><path d="M58 58H38v-8h8L34 38l4-4 12 12v-8h8z"/></g>',
    'orbit': '<g fill="none" stroke="currentColor" stroke-width="3.5"><ellipse cx="32" cy="32" rx="28" ry="11"/><ellipse cx="32" cy="32" rx="28" ry="11" transform="rotate(60 32 32)"/><ellipse cx="32" cy="32" rx="28" ry="11" transform="rotate(-60 32 32)"/></g><circle cx="32" cy="32" r="5" fill="currentColor"/>',
    'globe': '<g fill="none" stroke="currentColor" stroke-width="3"><circle cx="32" cy="32" r="27"/><ellipse cx="32" cy="32" rx="12" ry="27"/><path d="M5 32h54M9 18h46M9 46h46M32 5v54"/></g>',
    'star': '<path d="M32 2c3 18 12 27 30 30-18 3-27 12-30 30-3-18-12-27-30-30C20 29 29 20 32 2z" fill="currentColor"/>',
    'target': '<g fill="none" stroke="currentColor" stroke-width="4"><path d="M4 18V4h14M46 4h14v14M60 46v14H46M18 60H4V46"/><circle cx="32" cy="32" r="10"/></g><circle cx="32" cy="32" r="3" fill="currentColor"/>',
    'flower': '<g fill="currentColor"><circle cx="32" cy="12" r="9"/><circle cx="32" cy="52" r="9"/><circle cx="12" cy="32" r="9"/><circle cx="52" cy="32" r="9"/><circle cx="32" cy="32" r="6"/></g>',
    'disc': '<ellipse cx="32" cy="32" rx="29" ry="16" fill="none" stroke="currentColor" stroke-width="3.5"/><g fill="currentColor"><rect x="8" y="22" width="48" height="3"/><rect x="5" y="28" width="54" height="3"/><rect x="5" y="34" width="54" height="3"/><rect x="8" y="40" width="48" height="3"/></g><path d="M14 50L50 14" stroke="currentColor" stroke-width="3.5"/>',
}


def icon(name, x, y, size, color, cls=''):
    """Icon placed at x,y; the class (spin, twk...) lives on an inner group so it never fights the placement."""
    c = f' class="{cls}"' if cls else ''
    return (f'<g transform="translate({x} {y}) scale({size / 64:g})" color="{color}"><g{c}>'
            f'<rect width="64" height="64" fill="none"/>{ICONS[name]}</g></g>')


def barcode(x, y, w, h, col=K):
    pat = [2, 1, 1, 2, 3, 1, 1, 1, 2, 2, 1, 3, 1, 1, 2, 1, 1, 2]
    cx, i, out = x, 0, ''
    while cx < x + w:
        bw = pat[i % len(pat)]
        if i % 2 == 0:
            out += f'<rect x="{cx:g}" y="{y}" width="{bw * 1.5:g}" height="{h}"/>'
        cx += bw * 1.5 + 1.5; i += 1
    return f'<g fill="{col}" shape-rendering="crispEdges">{out}</g>'


def plus(x, y, col, cls=''):
    c = f' class="{cls}"' if cls else ''
    return f'<path d="M{x - 7} {y}h14M{x} {y - 7}v14" stroke="{col}" stroke-width="2"{c}/>'


def wordmark(x, y, height, color, cls='', stagger=None):
    d, w = word('AKSHAY KISKU' if cls != 'ak' else 'AK')
    return wm_paths(d, w, x, y, height, color, stagger)


def wm_paths(d, w, x, y, height, color, stagger=None, text='AKSHAY KISKU'):
    sc = height / 10
    paths = re.findall(r'M[^Z]*Z', d)
    out = ''
    for i, p in enumerate(paths):
        st = f' class="up" style="animation-delay:{stagger + i * .035:.3f}s"' if stagger is not None else ''
        out += f'<path d="{p}"{st}/>'
    return f'<g transform="translate({x} {y}) scale({sc:g})" fill="{color}">{out}</g>', w * sc


def word_svg(s, x, y, height, color, stagger=None):
    d, w = word(s)
    return wm_paths(d, w, x, y, height, color, stagger)


def dot_title(svg, x, y, text, size=64, fill=W, delay=0):
    """Dot-matrix title whose letters switch on in a scattered order, with a blinking underscore."""
    svg.used['DOTO'].update(text)
    rnd = random.Random(text)
    order = list(range(len(text))); rnd.shuffle(order)
    spans = ''.join(f'<tspan style="animation:ap .25s steps(2) {delay + order[i] * .07:.2f}s both">{esc(c)}</tspan>'
                    for i, c in enumerate(text))
    svg.add(f'<text x="{x}" y="{y}" font-family="DOTO" font-size="{size}" fill="{fill}">{spans}</text>')
    tw_ = tw(text, 'DOTO', size)
    svg.add(f'<rect x="{x + tw_ + 8}" y="{y - 4}" width="{size * .5}" height="{size * .1}" fill="{fill}" class="blink"/>')


def glyph_row(word_, f, size, baseline, width):
    """SVG path data for one line of text, stretched horizontally to exactly `width` (like textLength)."""
    t = _tt[f]; cm = t.getBestCmap(); gs = t.getGlyphSet(); upm = t['head'].unitsPerEm
    names = [cm[ord(c)] for c in word_]
    adv = sum(t['hmtx'][n][0] for n in names)
    sx, sy = width / adv, size / upm
    out, x = '', 0
    for n in names:
        pen = SVGPathPen(gs, lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
        gs[n].draw(TransformPen(pen, (sx, 0, 0, -sy, x * sx, baseline)))
        out += pen.getCommands()
        x += t['hmtx'][n][0]
    return out


# ================================================================ 1. COVER (hero)
def cover():
    """Cyber-poster cover: dark HUD panel in a bone frame, grayscale portrait, techno wordmark, barcode footer."""
    W_, H_ = 1000, 1180
    s = Svg(W_, H_, 'AKSHAY KISKU - Full Stack Developer, Issue 01',
            'Dark cyber-poster cover in a bone-white frame. A grayscale portrait of Akshay Kisku stands in front of a halftone '
            'disc; the name AKSHAY KISKU is set in a big techno wordmark. Around it: a DEVELOPER ADVISORY / EXPLICIT CODE label, '
            'stat chips (MAX 100, LVL 07, TLS 27), a Japanese line reading "shaping the future with code", code-style captions, '
            'a barcode and a FULL STACK compact-disc footer. Kolkata, India. Scalable, performant, impactful.')
    s.css.append("""
@keyframes mq{to{transform:translateX(-24px)}}.mq{animation:mq 1s linear infinite}
@keyframes bar{0%{transform:scaleX(0)}70%,100%{transform:scaleX(1)}}.bar{transform-box:fill-box;transform-origin:0 50%;animation:bar 3.2s ease-in-out infinite}
@keyframes gl{0%,88%,100%{opacity:0;transform:translate(0,0)}90%{opacity:.9;transform:translate(-7px,0)}92%{opacity:.9;transform:translate(6px,2px)}94%{opacity:.9;transform:translate(-3px,-1px)}96%{opacity:0}}.gl{animation:gl 7s steps(1) infinite}
@keyframes ptr{0%,100%{opacity:1}50%{opacity:.3}}.ptr{animation:ptr 1.8s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}.pulse{animation:pulse 2s ease-in-out infinite}
@keyframes hud{0%,100%{stroke-opacity:.25}50%{stroke-opacity:1}}.hud{animation:hud 3s ease-in-out infinite}
""")
    PX, PY, PW, PH = 24, 24, 952, 1016          # dark panel
    PHX, PHY, PHW, PHH = 190, 132, 620, 827      # portrait box
    s.add(f'<rect width="{W_}" height="{H_}" fill="{P}"/>')
    s.defs.append(f'<clipPath id="pn"><rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" rx="38"/></clipPath>')
    s.add(f'<rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" rx="38" fill="{K}"/>')

    # ---- portrait: halftone disc + grayscale cutout (akshay.webp), composited on the panel colour so it is one JPEG
    sc2 = 1.4
    bw, bh = int(PHW * sc2), int(PHH * sc2)
    bg = Image.new('L', (bw, bh), 0x0b)
    dr = ImageDraw.Draw(bg)
    cx, cy, R = bw * .52, bh * .27, bw * .40
    step = 13
    for gy in range(0, bh, step):
        for gx in range(0, bw, step):
            x0 = gx + (gy // step % 2) * step / 2
            dd = math.hypot(x0 - cx, gy - cy)
            if dd < R:
                r = 1.2 + 4.6 * (1 - dd / R) ** .8
                dr.ellipse((x0 - r, gy - r, x0 + r, gy + r), fill=0x3a)
    dr.ellipse((cx - R - 16, cy - R - 16, cx + R + 16, cy + R + 16), outline=0x4a, width=2)
    ph = Image.open(PHOTO).convert('RGBA').resize((int(bw * .98), int(bw * .98 * 1280 / 960)), Image.LANCZOS)
    g = ImageEnhance.Contrast(ImageEnhance.Brightness(ph.convert('L')).enhance(1.35)).enhance(1.25)
    bg.paste(g, (int(bw * .01), int(bh * .02)), ph.getchannel('A'))
    # fade to the panel colour at the bottom and the sides, add grain
    yy = np.arange(bh)[:, None] / bh
    fade = np.clip(1 - (yy - .62) / .34, 0, 1)
    xx = np.minimum(np.arange(bw), bw - 1 - np.arange(bw))[None, :] / (bw * .07)
    m = fade * np.clip(xx, 0, 1)
    arr = np.array(bg, dtype=float) * m + 0x0b * (1 - m)
    arr += np.random.default_rng(7).normal(0, 5, arr.shape) * (m > .05)
    out = Image.fromarray(np.clip(arr, 0, 255).astype('uint8'))
    b = io.BytesIO(); out.save(b, 'JPEG', quality=76, optimize=True, progressive=True)
    img = base64.b64encode(b.getvalue()).decode()
    s.defs.append(f'<image id="ph" href="data:image/jpeg;base64,{img}" width="{PHW}" height="{PHH}"/>')
    s.add(f'<g clip-path="url(#pn)"><use href="#ph" class="fi" style="animation-delay:.2s" x="{PHX}" y="{PHY}"/>'
          f'</g>')

    # ---- top tab (notch) with three spinning marks
    s.add(f'<path d="M316 {PY - 1}h368l-26 62H342z" fill="{P}" stroke="{P}" stroke-width="14" stroke-linejoin="round"/>')
    for i, nm in enumerate(['cross', 'orbit', 'flower']):
        s.add(icon(nm, 442 + i * 58 - 18, 38, 34, K, 'spin'))
    # side notches
    for sx in (PX, PX + PW):
        s.add(f'<rect x="{sx - 8}" y="900" width="16" height="70" rx="8" fill="{P}"/>')
    s.add(f'<rect x="150" y="{PY - 8}" width="150" height="14" rx="7" fill="{P}"/><rect x="700" y="{PY - 8}" width="150" height="14" rx="7" fill="{P}"/>')

    # ---- left HUD column
    L = 58
    s.add('<g class="up" style="animation-delay:.4s">')
    for i, nm in enumerate(['cross', 'star', 'flower', 'in', 'orbit', 'target', 'star', 'globe']):
        s.add(icon(nm, L + i * 24, 72, 16, W, 'twk" style="animation-delay:%.1fs' % (i * .3)))
    for i in range(3):
        s.add(f'<rect x="{L + i * 26}" y="108" width="20" height="8" fill="{Y}"/>')
    s.t(L, 140, '00:00.15.12.26', 'MONOB', 11, W)
    s.t(L, 164, 'DEVELOPER', 'A8', 11, W, ls=9)
    s.t(L, 214, 'ADVISORY', 'ANTON', 50, W)
    s.t(L, 240, 'EXPLICIT CODE', 'A9', 14.5, W, ls=1.4)
    for i, ln in enumerate(wrap('Developers who were not attached to one framework or working for a single stack were called full stack (literally: "people of every layer"). Those who ship from the database to the pixel were called Akshay.', 'A5', 10, 232)):
        s.t(L, 280 + i * 13.5, ln, 'A5', 10, W)
    s.add('</g>')

    s.add('<g class="up" style="animation-delay:.9s">')
    s.add(icon('in', L, 392, 36, W, 'hud'))
    s.t(L + 52, 408, '開発神', 'JP', 14, W)
    s.add(f'<rect x="{L + 52}" y="414" width="180" height="1.5" fill="{W}"/>')
    s.t(L + 52, 436, 'AK-2026-0042', 'ANTON', 17, W, ls=2)
    s.add('</g>')

    # ---- right HUD column
    RX = 916
    s.add('<g class="up" style="animation-delay:1s">')
    for y0, h, tx in [(160, 74, 'KOL.IN'), (248, 38, '×'), (300, 50, '07'), (364, 78, '26:12')]:
        s.add(f'<rect x="{RX}" y="{y0}" width="38" height="{h}" rx="12" fill="none" stroke="{W}" stroke-width="2.2"/>')
        s.add(f'<text x="{RX + 19}" y="{y0 + h / 2}" font-family="MONOB" font-size="12" fill="{W}" text-anchor="middle" dominant-baseline="central" '
              f'transform="rotate(90 {RX + 19} {y0 + h / 2})">{esc(tx)}</text>')
        s.used['MONOB'].update(tx)
    s.add(f'<g class="ptr"><path d="M{RX + 4} 470v36l9-8 7 15 7-3-7-15h12z" fill="{K}" stroke="{W}" stroke-width="2" stroke-linejoin="round"/></g>')
    s.vt(868, 150, 'コードで、未来を形にする。', 'JP', 20, W, ls=3)
    s.vt(842, 150, '— SHAPING THE FUTURE WITH CODE', 'A5', 9, '#c9c7bf', ls=2.4)
    s.add('</g>')

    # ---- wordmark block: big name over the jacket, yellow offset shadow
    BY, HH = 640, 94
    s.t(58, BY - 14, '開発者', 'JP', 15, W)
    s.t(120, BY - 14, 'FULL STACK DEVELOPER', 'A9', 10.5, W, ls=3)
    s.add(f'<text x="942" y="{BY - 14}" font-family="MONOB" font-size="10" fill="{Y}" text-anchor="end" class="blink">REC ●</text>'); s.used['MONOB'].update('REC ●')
    y2 = BY + HH + 18
    m1, w1 = word_svg('AKSHAY', 58, BY, HH, P, stagger=.7)
    m2, w2 = word_svg('KISKU', 58, y2, HH, P, stagger=1.1)
    s.add(m1 + m2)
    g1, _ = word_svg('AKSHAY', 58, BY, HH, W); g2, _ = word_svg('KISKU', 58, y2, HH, W)
    s.add(f'<g class="gl" style="mix-blend-mode:screen">{g1}{g2}</g>')
    hx, hy = 58 + w2 + 40, y2 + 4
    s.defs.append(f'<clipPath id="hc"><rect x="{hx}" y="{hy + 6}" width="120" height="14"/></clipPath>')
    s.add(f'<g clip-path="url(#hc)"><g class="mq">' + ''.join(f'<path d="M{hx - 10 + i * 12} {hy + 20}l8-14h6l-8 14z" fill="{P}"/>' for i in range(13)) + '</g></g>')

    # ---- info bar
    iy = y2 + HH + 34
    s.add('<g class="up" style="animation-delay:1.3s">')
    s.add(f'<rect x="{L}" y="{iy}" width="884" height="1.5" fill="{W}" opacity=".35"/>')
    for i, (a_, v) in enumerate([('MAX', '100'), ('LVL', '07'), ('TLS', '27')]):
        x = L + i * 138; y = iy + 26
        s.add(f'<rect x="{x}" y="{y}" width="64" height="25" fill="{W}"/><rect x="{x + 64}" y="{y}" width="50" height="25" fill="none" stroke="{W}" stroke-width="2"/>')
        s.t(x + 8, y + 18, a_, 'ANTON', 16, K, ls=1)
        s.t(x + 89, y + 18, v, 'ANTON', 16, W, anchor='middle', ls=1, cls='pulse', extra=f' style="animation-delay:{i * .5}s"')
    s.t(942, iy + 40, 'FULL STACK DEVELOPER', 'A9', 15, W, anchor='end', ls=2)
    s.t(942, iy + 58, 'KOLKATA, INDIA  ·  REACT · NODE · DJANGO · AI', 'MONO', 9, '#c9c7bf', anchor='end')
    for i, ln in enumerate(["<code name 'frontend' content - react / next.js>", "<code name 'backend' content - node.js / django>"]):
        s.t(L, iy + 86 + i * 13, ln, 'MONO', 8, '#c9c7bf')
    s.add('</g>')

    # ---- footer on the bone frame
    s.add(f'<g class="up" style="animation-delay:1.5s">')
    fy = PY + PH + 22
    s.add(barcode(44, fy + 8, 150, 50))
    s.t(44, fy + 74, 'FULL STACK QUARTERLY / ISSUE 01', 'MONO', 6.6, K, ls=.8)
    for i in range(3):
        s.add(f'<circle cx="{66 + i * 44}" cy="{fy + 92}" r="12" fill="none" stroke="{K}" stroke-width="3" class="pulse" style="animation-delay:{i * .4}s"/>')
    s.t(232, fy + 12, 'COMPACT', 'ANTON', 17, K, ls=3)
    s.t(232, fy + 84, 'FULL', 'ANTON', 74, 'none', extra=f' stroke="{K}" stroke-width="2"')
    s.t(376, fy + 84, 'stack', 'ANTON', 74, K)
    para = wrap('Full stack developers work across several layers, but the front end is where it all becomes real. It is taught that clean code is the spirit of the craft, and sometimes it is shown that a developer is very dependent on coffee while shipping.', 'A8', 11, 270)
    for i, ln in enumerate(para):
        s.t(600, fy + 22 + i * 14.5, ln, 'A8', 11, K)
    # yin-yang (front end / back end)
    yx, yy = 920, fy + 56
    s.add(f'<g transform="translate({yx} {yy})"><g class="spin"><circle r="32" fill="{K}"/><path d="M0-32a32 32 0 0 1 0 64a16 16 0 0 1 0-32a16 16 0 0 0 0-32z" fill="{P}"/>'
          f'<circle cy="-16" r="5" fill="{K}"/><circle cy="16" r="5" fill="{P}"/><circle r="32" fill="none" stroke="{K}" stroke-width="3"/></g></g>')
    s.add('</g>')
    s.add(f'<rect x="1" y="1" width="{W_ - 2}" height="{H_ - 2}" fill="none" stroke="{K}" stroke-width="2"/>')
    s.save('tw-cover.svg')


# ================================================================ 2. RELEASE SHEET (about)
def odometer(s, x, y, size, value, delay, f='ANTON', fill=K):
    """Stat number: the digits fade in one after another (no vertical roll)."""
    cx = x
    for j, ch in enumerate(value):
        s.used[f].update(ch)
        s.add(f'<text x="{cx:g}" y="{y:g}" font-family="{f}" font-size="{size}" fill="{fill}" class="fi" '
              f'style="animation-delay:{delay + j * .12:.2f}s">{ch}</text>')
        cx += tw('0', f, size)


def release():
    W_, H_ = 1000, 720
    s = Svg(W_, H_, 'About - Akshay Kisku, full stack developer',
            "Yellow release-sheet panel. I'm Akshay Kisku, a full stack developer from Kolkata, India. I build scalable, "
            'performant and impactful web experiences, from React and Next.js interfaces to Node.js, Express and Django back '
            "ends, and I'm going deeper into AI, machine learning and computer vision. 27 tools, 7 layers, 3 featured projects, "
            'always learning.')
    s.css.append("""
@keyframes wipe{from{transform:scaleX(0)}to{transform:scaleX(1)}}.wipe{transform-box:fill-box;transform-origin:0 50%;animation:wipe 1.2s cubic-bezier(.87,0,.13,1) both}
@keyframes fl{0%,100%{opacity:1}50%{opacity:.15}}.f1{animation:fl 2.2s steps(1) infinite}.f2{animation:fl 3.1s steps(1) .7s infinite}.f3{animation:fl 2.7s steps(1) 1.3s infinite}
""")
    s.add(f'<rect width="{W_}" height="{H_}" fill="{K}"/>')
    x0, y0, x1, y1 = 24, 24, 976, 696
    pw, ph = x1 - x0, y1 - y0
    c = 28
    poly = (f'{x0},{y0 + c} {x0 + c},{y0} {x0 + pw * .62 - 30:.0f},{y0} {x0 + pw * .62:.0f},{y0 + 30} {x1 - c},{y0 + 30} '
            f'{x1},{y0 + 30 + c} {x1},{y1 - 64} {x1 - 64},{y1} {x0},{y1}')
    s.defs.append(f'<mask id="rm"><rect class="wipe" x="0" y="0" width="{W_}" height="{H_}" fill="#fff"/></mask>')
    s.add(f'<g mask="url(#rm)"><polygon points="{poly}" fill="{Y}"/>')
    s.add(plus(x0 + pw * .43, y0 + 18, K) + plus(x1 - 30, y0 + 62, K) + plus(x0 + pw * .43, y1 - 16, K))

    # left column
    lx = 58
    g, ww = word_svg('AK', lx, 70, 64, K)
    s.add(g)
    s.vt(lx + ww + 26, 66, '開発者', 'JP', 26, ls=2)
    s.mono_lines(lx, 170, ['AK-0213F / FULL STACK', 'KOLKATA, INDIA — 22.57°N 88.36°E'], 9.5, K, 15)
    rnd = random.Random('AKSHAYKISKU')
    cells = ''
    for yy in range(13):
        row = [rnd.random() > .48 for _ in range(7)]
        for xx in range(13):
            if row[xx if xx < 7 else 12 - xx]:
                cl = rnd.choice(['', '', '', 'f1', 'f2', 'f3'])
                cells += f'<rect x="{lx + xx * 9.6:.1f}" y="{212 + yy * 9.6:.1f}" width="8.6" height="8.6"' + (f' class="{cl}"' if cl else '') + '/>'
    s.add(f'<g fill="{K}" shape-rendering="crispEdges">{cells}</g>')
    cx, cy = lx, 360
    for i, ch in enumerate(['AK26', 'REACT', 'NEXT', 'NODE', 'DJANGO', 'AI/ML']):
        w = tw(ch, 'MONOB', 10.5) + 14
        if cx + w > 330:
            cx, cy = lx, cy + 28
        if i == 0:
            s.add(f'<rect x="{cx}" y="{cy}" width="{w}" height="22" fill="{K}"/>')
        else:
            s.add(f'<rect x="{cx + 1}" y="{cy + 1}" width="{w - 2}" height="20" fill="none" stroke="{K}" stroke-width="2"/>')
        s.t(cx + 7, cy + 15, ch, 'MONOB', 10.5, Y if i == 0 else K)
        cx += w + 6
    s.mono_lines(lx, 450, ['© 2026 AKSHAY KISKU', 'ALL RIGHTS RESERVED.'], 9.5, K, 15)
    s.t(lx, 486, 'フルスタック・デベロッパー', 'JP', 10)
    s.add(f'<rect x="352" y="56" width="2" height="560" fill="{K}"/>')

    # right column
    rx, rw = 384, 560
    s.t(rx, 122, '©2026', 'A8', 40)
    hs = 104
    while tw('DEVELOPER', 'A9', hs, -hs * .035) > rw - 40:
        hs -= 1
    for i, ln in enumerate(['FULL STACK', 'DEVELOPER']):
        by = 222 + i * hs * .88
        s.used['A9'].update(ln)
        s.add(f'<text x="{rx}" y="{by:.0f}" font-family="A9" font-size="{hs}" letter-spacing="{-hs * .035:.1f}" fill="{K}" '
              f'class="fi" style="animation-delay:{.7 + i * .15}s">{ln}</text>')
    dw = tw('DEVELOPER', 'A9', hs, -hs * .035)
    s.add(f'<rect x="{rx + dw + 4:.0f}" y="{222 + hs * .88 - 8:.0f}" width="{hs * .5:.0f}" height="{hs * .09:.0f}" fill="{K}" class="blink"/>')
    bio = ("I'm Akshay Kisku, a full stack developer from Kolkata, India. I build scalable, performant and impactful "
           "web experiences — from React and Next.js interfaces to Node.js, Express and Django back ends — and I'm going "
           "deeper into AI, machine learning and computer vision. Independent developer and student, always learning, "
           "open to collaborations.")
    by = 222 + hs * .88 + 52
    for i, ln in enumerate(wrap(bio, 'A5', 16, rw)):
        s.t(rx, by + i * 24, ln, 'A5', 16)
    sy = by + 6 * 24 + 12
    s.add(f'<rect x="{rx}" y="{sy}" width="{rw}" height="2" fill="{K}"/>')
    cw = rw / 4
    stats = [('27', 'TOOLS IN THE STACK'), ('07', 'LAYERS DEEP'), ('03', 'FEATURED PROJECTS'), (None, 'ALWAYS LEARNING')]
    for i, (v, lab) in enumerate(stats):
        cx = rx + i * cw
        if i:
            s.add(f'<rect x="{cx - 12}" y="{sy}" width="2" height="96" fill="{K}"/>')
        if v:
            odometer(s, cx, sy + 66, 60, v, 1.1 + i * .15)
        else:
            s.add(f'<g transform="translate({cx} {sy + 22})"><path d="M18 2a16 16 0 1 0 0 32c13 0 22-32 36-32a16 16 0 1 1 0 32C40 34 31 2 18 2z" fill="none" stroke="{K}" stroke-width="7"/></g>')
        s.t(cx, sy + 90, lab, 'MONO', 9)

    # bottom strip
    s.add(f'<rect x="{x0 + 32}" y="{y1 - 74}" width="{pw - 110}" height="2" fill="{K}"/>')
    s.add(barcode(x0 + 32, y1 - 58, 120, 26))
    bits = ['DESIGNED BY AK/STUDIO', 'ASSEMBLED IN KOLKATA', 'PART NO. AK-0213F / D / 26']
    xx = x0 + 172
    for b_ in bits:
        s.t(xx, y1 - 40, b_, 'MONO', 9.5)
        xx += tw(b_, 'MONO', 9.5) + 26
    s.t(x1 - 84, y1 - 40, 'GITHUB.COM/AKSHUKISKU', 'MONO', 9.5, anchor='end')
    s.add('</g>')
    s.save('tw-about.svg')


# ================================================================ 3. MARQUEE
def marquee():
    words = ['React.js', 'Next.js', 'Node.js', 'Django', 'TensorFlow', 'Tailwind CSS', 'MongoDB', 'OpenCV', 'TypeScript', 'Supabase']
    size, H_ = 50, 92
    s = Svg(1000, H_, 'Stack ticker', 'Scrolling ticker: ' + ', '.join(words) + '.')
    gap = 26; star = size * .62
    seq, x = '', 0
    for w in words:
        w = w.upper()
        s.used['ANTON'].update(w)
        seq += f'<text x="{x:.1f}" y="{H_ / 2 + size * .43:.1f}" font-family="ANTON" font-size="{size}">{esc(w)}</text>'
        x += tw(w, 'ANTON', size) + gap
        seq += icon('star', round(x, 1), round(H_ / 2 - star / 2, 1), star, K)
        x += star + gap
    L = x
    reps = math.ceil(1000 / L) + 1
    s.css.append(f'@keyframes mq{{to{{transform:translateX(-{L:.1f}px)}}}}.mq{{animation:mq {L / 70:.1f}s linear infinite}}')
    s.add(f'<rect width="1000" height="{H_}" fill="{Y}"/><rect y="0" width="1000" height="3" fill="{K}"/><rect y="{H_ - 3}" width="1000" height="3" fill="{K}"/>')
    s.add(f'<g class="mq" fill="{K}">' + ''.join(f'<g transform="translate({L * r:.1f} 0)">{seq}</g>' for r in range(reps)) + '</g>')
    s.save('tw-marquee.svg')


# ================================================================ 4. CAPABILITIES
def capabilities():
    W_ = 1000
    s = Svg(W_, 760, 'Capabilities',
            'Capabilities: full-stack web apps with React.js, Next.js, Node.js, Express.js and Django; frontend experiences '
            'with Tailwind CSS, Shadcn UI, Zustand and TanStack Query; APIs and data with REST, MongoDB, Supabase and '
            'Appwrite; AI and computer vision with TensorFlow, Keras, OpenCV and Python.')
    s.css.append('@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(6px)}}.nudge{animation:nudge 1.4s ease-in-out infinite}'
                 '@keyframes pin{0%,100%{transform:scale(1)}50%{transform:scale(.82)}}.pin{transform-box:fill-box;transform-origin:center;animation:pin 1.8s ease-in-out infinite}')
    s.add(f'<rect width="{W_}" height="760" fill="{K}"/>')
    dot_title(s, 32, 100, 'CAPABILITIES', 62)
    for i, ln in enumerate(['What I build, end to end —', 'four layers of the same product.']):
        s.t(968, 72 + i * 22, ln, 'A5', 15, M, 'end')
    cards = [('cross', 'spin', '[FS] + 01L', 'FULL-STACK WEB APPS', 'Products end to end with React.js, Next.js, Node.js, Express.js and Django.', 'REACT · NEXT · NODE'),
             ('in', 'pin', '[FE] + 02L', 'FRONTEND EXPERIENCES', 'Fast, polished interfaces with Tailwind CSS, Shadcn UI, Zustand and TanStack Query.', 'TAILWIND · SHADCN'),
             ('disc', 'spin', '[DB] + 03L', 'APIS + DATA', 'REST APIs wired to MongoDB, Supabase and Appwrite, with auth and storage.', 'REST · MONGO · BAAS'),
             ('orbit', 'spin', '[AI] + 04L', 'AI + COMPUTER VISION', 'Machine learning and vision pipelines with TensorFlow, Keras, OpenCV and Python.', 'TF · KERAS · OPENCV')]
    cw, ch, gx, gy = 468, 280, 0, 0
    ox, oy = 32, 140
    s.add(f'<rect x="{ox}" y="{oy}" width="{cw * 2}" height="{ch * 2}" fill="none" stroke="{LN}"/>'
          f'<rect x="{ox + cw}" y="{oy}" width="1" height="{ch * 2}" fill="{LN}"/><rect x="{ox}" y="{oy + ch}" width="{cw * 2}" height="1" fill="{LN}"/>')
    for i, (ic, anim, tag, h, p, foot) in enumerate(cards):
        x = ox + (i % 2) * cw; y = oy + (i // 2) * ch
        s.add(f'<g class="up" style="animation-delay:{.5 + i * .12:.2f}s">')
        s.add(icon(ic, x + 28, y + 30, 64, Y, anim))
        s.t(x + cw - 28, y + 46, tag, 'MONO', 10.5, M, 'end')
        s.t(x + 28, y + 140, h, 'A9', 25, W)
        for j, ln in enumerate(wrap(p, 'A5', 16, cw - 70)):
            s.t(x + 28, y + 172 + j * 23, ln, 'A5', 16, P2)
        s.add(f'<rect x="{x + 28}" y="{y + ch - 48}" width="{cw - 56}" height="1" fill="{LN}"/>')
        s.t(x + 28, y + ch - 22, foot, 'MONO', 10.5, M)
        s.add(f'<g transform="translate({x + cw - 44} {y + ch - 22})"><g class="nudge">')
        s.add(f'<path d="M-2 -5h14M7 -10l6 5-6 5" fill="none" stroke="{Y}" stroke-width="2.5"/>')
        s.add('</g></g></g>')
    s.h = oy + ch * 2 + 40
    s.save('tw-capabilities.svg')


# ================================================================ 5. STACK SPECIMEN
def stack():
    STACK = [('LANG', [('JS', 'JavaScript'), ('TS', 'TypeScript'), ('Py', 'Python')]),
             ('FRONT', [('Ht', 'HTML'), ('Cs', 'CSS'), ('Re', 'React.js'), ('Nx', 'Next.js'), ('Tw', 'Tailwind CSS'), ('Sh', 'Shadcn UI')]),
             ('BACK', [('No', 'Node.js'), ('Ex', 'Express.js'), ('Dj', 'Django'), ('Ra', 'REST APIs')]),
             ('DATA', [('Mg', 'MongoDB'), ('Sb', 'Supabase'), ('Aw', 'Appwrite')]),
             ('STATE', [('Zu', 'Zustand'), ('Rx', 'Redux Toolkit'), ('Tq', 'TanStack Query')]),
             ('AI', [('Tf', 'TensorFlow'), ('Ke', 'Keras'), ('Cv', 'OpenCV')]),
             ('TOOL', [('Gt', 'Git'), ('Gh', 'GitHub'), ('Vs', 'VS Code'), ('Pm', 'Postman'), ('Fg', 'Figma')])]
    items = [(g, n, l) for l, its in STACK for g, n in its]
    cols, cw, ch = 6, 156, 124
    ox, oy = 32, 140
    rows = math.ceil((len(items) + 3) / cols)
    H_ = oy + rows * ch + 34
    s = Svg(1000, H_, 'Stack', 'The stack as a type specimen grid, 27 tools across 7 layers: ' + ', '.join(n for _, n, _ in items) + '.')
    n = len(items); step = .42; cyc = n * step
    on = 100 / n
    s.css.append(f'@keyframes hl{{0%{{opacity:0}}1%,{on * 1.6:.2f}%{{opacity:1}}{on * 2.2:.2f}%,100%{{opacity:0}}}}'
                 f'.hl{{opacity:0;animation:hl {cyc:.2f}s linear infinite}}'
                 '@keyframes pop{from{opacity:0;transform:scale(.85)}to{opacity:1;transform:none}}.pop{transform-box:fill-box;transform-origin:center;animation:pop .5s ease-out both}')
    s.add(f'<rect width="1000" height="{H_}" fill="{K}"/>')
    dot_title(s, 32, 100, 'STACK', 62)
    for i, ln in enumerate(['The full set, laid out like a type', f'specimen: {n} tools across {len(STACK)} layers.']):
        s.t(968, 72 + i * 22, ln, 'A5', 15, M, 'end')

    def cell(x, y, big, name, layer, fg, sub):
        out = []
        s.used['ANTON'].update(big)
        out.append(f'<text x="{x + 14}" y="{y + 66}" font-family="ANTON" font-size="58" fill="{fg}">{esc(big)}</text>')
        words_ = name.split()
        while tw(f'[{" ".join(words_)}]', 'MONO', 9) > cw - 28 - tw('+ ' + layer, 'MONO', 9) - 12 and len(words_) > 1:
            words_.pop()
        nm = f'[{" ".join(words_)}]'
        s.used['MONO'].update(nm + '+ ' + layer)
        out.append(f'<text x="{x + 14}" y="{y + ch - 14}" font-family="MONO" font-size="9" fill="{sub}">{esc(nm)}</text>')
        out.append(f'<text x="{x + cw - 12}" y="{y + ch - 14}" font-family="MONO" font-size="9" fill="{sub}" text-anchor="end">+ {esc(layer)}</text>')
        return ''.join(out)

    grid = f'<rect x="{ox}" y="{oy}" width="{cols * cw}" height="{rows * ch}" fill="none" stroke="{LN}"/>'
    for c in range(1, cols):
        grid += f'<rect x="{ox + c * cw}" y="{oy}" width="1" height="{rows * ch}" fill="{LN}"/>'
    for r in range(1, rows):
        grid += f'<rect x="{ox}" y="{oy + r * ch}" width="{cols * cw}" height="1" fill="{LN}"/>'
    s.add(grid)
    for i, (g, name, layer) in enumerate(items):
        x = ox + (i % cols) * cw; y = oy + (i // cols) * ch
        s.add(f'<g class="pop" style="animation-delay:{.4 + i * .03:.2f}s">{cell(x, y, g, name, layer, W, M)}</g>')
        s.add(f'<g class="hl" style="animation-delay:{1.4 + i * step:.2f}s"><rect x="{x + 1}" y="{y + 1}" width="{cw - 1}" height="{ch - 1}" fill="{Y}"/>'
              f'{cell(x, y, g, name, layer, K, K)}</g>')
    # legend cells fill the last row
    extra = [('27', 'TOOLS'), ('07', 'LAYERS')]
    for j, (v, lab) in enumerate(extra):
        i = n + j
        x = ox + (i % cols) * cw; y = oy + (i // cols) * ch
        s.add(f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 1}" height="{ch - 1}" fill="{K3}"/>')
        s.t(x + 14, y + 66, v, 'ANTON', 58, Y)
        s.t(x + 14, y + ch - 14, lab, 'MONO', 9, M)
    i = n + 2
    x = ox + (i % cols) * cw; y = oy + (i // cols) * ch
    s.add(icon('target', x + cw / 2 - 30, y + ch / 2 - 30, 60, Y, 'spin'))
    s.save('tw-stack.svg')


# ================================================================ 6. PROJECTS (auto-sliding rail)
ART = {
    0: lambda: ('<rect width="500" height="440" fill="#0f0f10"/>'
                + ''.join(f'<g transform="translate({x} {y})"><circle r="2" fill="{Y}" class="twk" style="animation-delay:{d}s"/></g>'
                          for x, y, d in [(60, 60, 0), (430, 90, .6), (380, 360, 1.2), (100, 330, .3), (250, 40, .9), (470, 250, 1.5)])
                + f'<g transform="translate(250 220)"><g class="spin" style="animation-duration:16s"><ellipse rx="210" ry="66" fill="none" stroke="{W}" stroke-width="2" opacity=".5"/><circle cx="210" cy="0" r="9" fill="{Y}"/></g>'
                f'<g class="spin" style="animation-duration:24s;animation-direction:reverse"><circle r="150" fill="none" stroke="{W}" stroke-width="2" stroke-dasharray="4 10" opacity=".55"/><circle cx="0" cy="-150" r="7" fill="{W}"/><circle cx="0" cy="150" r="7" fill="{W}"/></g>'
                f'<circle r="58" fill="{Y}"/></g>' + icon('star', 226, 196, 48, K, 'twk')),
    1: lambda: (f'<rect width="500" height="440" fill="#e3e1da"/>'
                f'<g fill="none" stroke="{K}" stroke-width="3"><path d="M110 70v-30h30M360 40h30v30M390 330v30h-30M140 360h-30v-30"/></g>'
                f'<g transform="translate(250 200)"><ellipse rx="92" ry="120" fill="{K}"/><path d="M0-120A92 120 0 0 1 0 120z" fill="{Y}"/>'
                f'<g fill="#e3e1da"><rect x="-58" y="-34" width="34" height="12"/><rect x="24" y="-34" width="34" height="12"/><rect x="-6" y="0" width="12" height="34"/><rect x="-38" y="58" width="76" height="10"/></g></g>'
                f'<g class="scanp"><rect x="100" y="70" width="300" height="4" fill="#ff3b30"/></g>'
                f'<path d="M0 395 Q40 345 80 395 T160 395 T240 395 T320 395 T400 395 T480 395 T560 395" fill="none" stroke="{K}" stroke-width="2.5"/>'
                f'<rect x="388" y="120" width="96" height="30" fill="{K}"/><rect x="388" y="160" width="96" height="30" fill="#ff3b30"/>'),
    2: lambda: (f'<rect width="500" height="440" fill="{Y}"/>'
                + ''.join(f'<g transform="translate({30 + x * 26} {70 + y * 34})"><circle r="{3 + (x * 7 + y * 3) % 5}" fill="{K}" opacity="{.25 + ((x + y) % 4) * .18:.2f}" class="pls" style="animation-delay:{(abs(x - 5) + abs(y - 4)) * .09:.2f}s"/></g>'
                          for y in range(9) for x in range(9))
                + f'<g transform="translate(370 150)"><path d="M0 120C-90 60-80-50 40-110 70 0 70 70 0 120z" fill="{K}"/><path d="M0 120C10 40 25-30 40-110" stroke="{Y}" stroke-width="6" fill="none"/><path d="M8 60l-34-18M18 20l-30-22M28-30l-22-24" stroke="{Y}" stroke-width="4"/></g>'
                f'<g fill="none" stroke="{K}" stroke-width="3"><path d="M290 60v-26h26M450 34h26v26M476 360v26h-26M316 386h-26v-26"/></g>'),
}


def projects():
    W_, H_ = 1000, 640
    s = Svg(W_, H_, 'Projects',
            'Three projects on an auto-sliding rail. StartupSphere+: a startup ecosystem platform connecting founders, investors '
            'and mentors, with role-based dashboards. Deepfake AI Detection: detects deepfake media with Python, Django, '
            'TensorFlow / Keras and computer vision. AGRI-VISION: crop and plant disease management with prediction workflows '
            'and role-based admin.')
    projs = [('AK-SS / 01', 'PLATFORM', 'STARTUPSPHERE+', 'A startup ecosystem platform that connects founders, investors and mentors in one place, with role-based dashboards and startup management features.',
              [('TYPE', 'Web platform'), ('USERS', 'Founders, investors, mentors'), ('CORE', 'Role-based dashboards')], 'FOUNDERS · INVESTORS · MENTORS', 'SPHERE+', W),
             ('AK-DF / 02', 'AI / ML', 'DEEPFAKE AI DETECTION', 'Detects deepfake media using Python, Django, TensorFlow / Keras and computer vision: a model behind a web app that tells real from synthetic.',
              [('MODEL', 'TensorFlow / Keras'), ('VISION', 'Computer vision pipeline'), ('WEB', 'Python, Django')], 'SCAN // REAL OR SYNTHETIC?', None, K),
             ('AK-AV / 03', 'AGRITECH', 'AGRI-VISION', 'Crop and plant disease management with prediction workflows and role-based admin functionality, keeping records in one place.',
              [('FOCUS', 'Crop and plant disease'), ('CORE', 'Prediction workflows'), ('ACCESS', 'Role-based admin')], 'CROP HEALTH // PREDICT', 'AGRI-VISION', K)]
    CW, CH = 936, 440
    hold, slide = 4.2, .8
    per = hold + slide
    total = per * 3
    kf = []
    for i in range(3):
        a = per * i / total * 100; b = (per * i + hold) / total * 100
        kf.append(f'{a:.2f}%,{b:.2f}%{{transform:translateX(-{CW * i}px)}}')
    kf.append(f'100%{{transform:translateX(-{CW * 3}px)}}')
    s.css.append('@keyframes rail{' + ''.join(kf) + '}' + f'.rail{{animation:rail {total:.1f}s cubic-bezier(.76,0,.24,1) infinite}}'
                 '@keyframes scp{0%,100%{transform:translateY(0)}50%{transform:translateY(256px)}}.scanp{animation:scp 2.4s ease-in-out infinite}'
                 '@keyframes pl{0%,100%{transform:scale(1)}50%{transform:scale(.35)}}.pls{transform-box:fill-box;transform-origin:center;animation:pl 1.4s ease-in-out infinite}')
    # progress segments: one per slide, filled while it is on screen
    for i in range(3):
        a = per * i / total * 100; b = (per * (i + 1)) / total * 100
        s.css.append(f'@keyframes pg{i}{{0%,{a:.2f}%{{transform:scaleX(0)}}{b - .01:.2f}%{{transform:scaleX(1)}}{b:.2f}%,100%{{transform:scaleX(0)}}}}'
                     f'.pg{i}{{transform-box:fill-box;transform-origin:0 50%;animation:pg{i} {total:.1f}s linear infinite}}')
    s.add(f'<rect width="{W_}" height="{H_}" fill="{K}"/>')
    dot_title(s, 32, 96, 'PROJECTS', 62)
    for i, ln in enumerate(['Three releases from the workshop:', 'a platform, an AI model and an agritech tool.']):
        s.t(968, 68 + i * 22, ln, 'A5', 15, M, 'end')
    ox, oy = 32, 128
    s.defs.append(f'<clipPath id="win"><rect x="{ox}" y="{oy}" width="{CW}" height="{CH}"/></clipPath>')

    def card(i):
        code, kind, title, desc, dl, cap, big, capcol = projs[i]
        o = [f'<rect width="{CW}" height="{CH}" fill="{K2}" stroke="{LN}"/>']
        o.append(f'<svg width="500" height="{CH}" viewBox="0 0 500 440" overflow="hidden">{ART[i]()}</svg>')
        o.append(f'<text x="22" y="34" font-family="MONO" font-size="11" fill="{capcol}">{esc(cap)}</text>')
        s.used['MONO'].update(cap)
        if big:
            s.used['ANTON'].update(big)
            o.append(f'<text x="22" y="414" font-family="ANTON" font-size="44" fill="{Y if i == 0 else K}">{esc(big)}</text>')
        if i == 1:
            s.used['MONOB'].update('REAL  ?FAKE  ?')
            o.append(f'<text x="398" y="140" font-family="MONOB" font-size="13" fill="{Y}">REAL  ?</text>'
                     f'<text x="398" y="180" font-family="MONOB" font-size="13" fill="{K}" class="blink">FAKE  ?</text>')
        o.append(f'<rect x="500" y="0" width="1" height="{CH}" fill="{LN}"/>')
        ix = 526
        for txt_, xx, anc, f, sz, col in [(code, ix, 'start', 'MONO', 10.5, M), (kind, CW - 24, 'end', 'MONO', 10.5, M)]:
            s.used[f].update(txt_)
            o.append(f'<text x="{xx}" y="40" font-family="{f}" font-size="{sz}" fill="{col}"' + (' text-anchor="end"' if anc == 'end' else '') + f'>{esc(txt_)}</text>')
        ts = 44
        while tw(title, 'A9', ts, -ts * .03) > CW - ix - 24:
            ts -= 1
        s.used['A9'].update(title)
        o.append(f'<text x="{ix}" y="{60 + ts * .9:.0f}" font-family="A9" font-size="{ts}" letter-spacing="{-ts * .03:.1f}" fill="{W}">{esc(title)}</text>')
        y = 60 + ts * .9 + 34
        for ln in wrap(desc, 'A5', 15, CW - ix - 28):
            s.used['A5'].update(ln)
            o.append(f'<text x="{ix}" y="{y:.0f}" font-family="A5" font-size="15" fill="{P2}">{esc(ln)}</text>')
            y += 22
        y += 10
        o.append(f'<rect x="{ix}" y="{y:.0f}" width="{CW - ix - 24}" height="1" fill="{LN}"/>')
        y += 24
        for k_, v_ in dl:
            s.used['MONO'].update(k_ + v_.upper())
            o.append(f'<text x="{ix}" y="{y:.0f}" font-family="MONO" font-size="10.5" fill="{M}">{esc(k_)}</text>'
                     f'<text x="{ix + 70}" y="{y:.0f}" font-family="MONO" font-size="10.5" fill="{W}">{esc(v_.upper())}</text>')
            y += 20
        fy = CH - 66
        o.append(f'<rect x="{ix}" y="{fy}" width="{CW - ix - 24}" height="44" fill="{Y}"/>')
        o.append(barcode(ix + 12, fy + 10, 80, 24))
        rel = f'RELEASE 0{i + 1}'
        s.used['MONO'].update(rel)
        s.used['MONOB'].update('VIEW ON GITHUB >')
        o.append(f'<text x="{ix + 108}" y="{fy + 27}" font-family="MONO" font-size="10.5" fill="{K}">{rel}</text>'
                 f'<rect x="{CW - 24 - 150}" y="{fy + 8}" width="140" height="28" fill="none" stroke="{K}" stroke-width="2"/>'
                 f'<text x="{CW - 24 - 80}" y="{fy + 26}" font-family="MONOB" font-size="10.5" fill="{K}" text-anchor="middle">VIEW ON GITHUB &gt;</text>')
        return ''.join(o)

    s.add(f'<g clip-path="url(#win)"><g transform="translate({ox} {oy})"><g class="rail">'
          + ''.join(f'<g transform="translate({CW * k} 0)">{card(k % 3)}</g>' for k in range(4)) + '</g></g></g>')
    s.add(plus(ox + 14, oy + 14, M) + plus(ox + CW - 14, oy + CH - 14, M))
    py = oy + CH + 26
    segw = (CW - 2 * 12) / 3
    for i in range(3):
        x = ox + i * (segw + 12)
        s.add(f'<rect x="{x:.0f}" y="{py}" width="{segw:.0f}" height="3" fill="{LN}"/>'
              f'<rect x="{x:.0f}" y="{py}" width="{segw:.0f}" height="3" fill="{Y}" class="pg{i}"/>')
        s.t(x, py + 24, f'0{i + 1} — {projs[i][2]}', 'MONO', 10, M)
    s.h = py + 44
    s.save('tw-projects.svg')


# ================================================================ 7. CONTACT + FOOTER
def contact():
    W_ = 1000
    s = Svg(W_, 900, "Let's build",
            "Contact panel: Let's build. github.com/akshukisku. Got an idea, a project or a bug to squash? Say hi on GitHub. "
            'Base: Kolkata, India. Status: independent / student. Open to collabs and new projects. Footer: AKSHAY KISKU wordmark.')
    s.css.append('@keyframes popi{from{transform:scale(0)}to{transform:scale(1)}}.popi{transform-box:fill-box;transform-origin:center;animation:popi .6s cubic-bezier(.34,1.56,.64,1) both}')
    s.add(f'<rect width="{W_}" height="900" fill="{K}"/>')
    x0, y0, x1, y1 = 24, 24, 976, 560
    c = 64
    s.add(f'<polygon points="{x0},{y0} {x1 - c},{y0} {x1},{y0 + c} {x1},{y1} {x0 + c},{y1} {x0},{y1 - c}" fill="{Y}"/>')
    s.add(f'<rect x="64" y="66" width="10" height="10" fill="{K}"/>')
    s.t(82, 76, 'AK_0213F — CONTACT', 'MONO', 11)
    s.t(x1 - c - 16, 76, '一緒に作ろう', 'JP', 13, anchor='end')
    # icon cluster
    ics = [('flower', 'spin'), ('star', 'twk'), ('target', 'spin'), ('globe', 'spin'), ('orbit', 'spin'), ('in', '')]
    for i, (n_, a_) in enumerate(ics):
        x = 640 + (i % 3) * 96; y = 110 + (i // 3) * 96
        s.add(f'<g transform="translate({x} {y})"><g class="popi" style="animation-delay:{.6 + i * .08:.2f}s">{icon(n_, 0, 0, 72, K, a_)}</g></g>')
    hs = 150
    for i, ln in enumerate(["LET'S", 'BUILD']):
        by = 220 + i * hs * .86
        x = 62; g = ''
        for j, chh in enumerate(ln):
            s.used['A9'].update(chh)
            g += f'<text x="{x:.1f}" y="{by:.0f}" font-family="A9" font-size="{hs}" fill="{K}" class="fi" style="animation-delay:{.3 + i * .18 + j * .05:.2f}s">{esc(chh)}</text>'
            x += tw(chh, 'A9', hs, -hs * .045)
        s.add(g)
        if i == 1:
            s.add(f'<rect x="{x + 8:.0f}" y="{by - 8:.0f}" width="{hs * .45:.0f}" height="{hs * .09:.0f}" fill="{K}" class="blink"/>')
    by = 220 + hs * .86 + 50
    bw = tw('GITHUB.COM/AKSHUKISKU', 'A8', 17) + 92
    s.add(f'<rect x="64" y="{by:.0f}" width="{bw:.0f}" height="62" fill="{K}"/>')
    s.add(icon('target', 88, by + 19, 24, Y, 'spin'))
    s.t(126, by + 37, 'GITHUB.COM/AKSHUKISKU', 'A8', 17, Y)
    s.t(64 + bw + 24, by + 27, 'GOT AN IDEA, A PROJECT OR A BUG', 'MONO', 11)
    s.t(64 + bw + 24, by + 45, 'TO SQUASH? SAY HI ON GITHUB.', 'MONO', 11)
    my = by + 100
    s.add(f'<rect x="64" y="{my:.0f}" width="{x1 - 64 - 64}" height="2" fill="{K}"/>')
    for i, (k_, v_) in enumerate([('BASE', 'KOLKATA, INDIA'), ('STATUS', 'INDEPENDENT / STUDENT'), ('OPEN TO', 'COLLABS + NEW PROJECTS')]):
        x = 64 + i * 290
        s.t(x, my + 28, k_, 'MONO', 10.5)
        s.t(x, my + 52, v_, 'A8', 17)
    y1 = my + 92
    # redraw panel height to fit content
    s.p[1] = f'<polygon points="{x0},{y0} {x1 - c},{y0} {x1},{y0 + c} {x1},{y1} {x0 + c},{y1} {x0},{y1 - c}" fill="{Y}"/>'
    # footer
    fy = y1 + 50
    s.add(f'<rect x="0" y="{fy - 24}" width="{W_}" height="1" fill="{LN}"/>')
    g, ww = word_svg('AKSHAY KISKU', 32, fy, 936 / 166.0 * 10, W, stagger=.9)
    s.add(g)
    fy2 = fy + 936 / 166 * 10 + 40
    s.add(barcode(32, fy2 - 18, 120, 26, M))
    xx = 176
    for t_ in ['© 2026 AKSHAY KISKU', 'AK/STUDIO — KOLKATA', 'MADE FOR THE WEB']:
        s.t(xx, fy2, t_, 'MONO', 10.5, M)
        xx += tw(t_, 'MONO', 10.5) + 28
    s.t(968, fy2, 'THANKS FOR READING', 'MONO', 10.5, M, 'end')
    s.h = int(fy2 + 30)
    s.save('tw-contact.svg')


# ================================================================ small pieces
def title_bar():
    s = Svg(1000, 96, 'Contributions', 'Section title: contributions, a snake eating my commits.')
    s.add(f'<rect width="1000" height="96" fill="{K}"/>')
    dot_title(s, 32, 66, 'CONTRIBUTIONS', 44)
    s.t(968, 52, 'A SNAKE EATS MY COMMITS — REFRESHED EVERY 12H', 'MONO', 10.5, M, 'end')
    s.add(f'<rect x="32" y="86" width="936" height="1" fill="{LN}"/>')
    s.save('tw-snake-title.svg')


def island():
    """Dynamic-Island style notch: idle pill -> springs open into a profile card -> compact -> idle (SMIL, 10 s loop)."""
    s = Svg(1000, 100, 'Akshay Kisku', 'An animated notch in the style of the iPhone Dynamic Island: a small pill that expands into a card '
            'reading Akshay Kisku, Full Stack Developer, Kolkata, with a live audio-bars indicator, then shrinks back.')
    cut = Image.open(PHOTO).convert('RGBA').crop((200, 60, 760, 620))
    ph = Image.new('RGB', cut.size, (0x2e, 0x2e, 0x2e)); ph.paste(cut, (0, 0), cut)
    ph = ph.resize((120, 120), Image.LANCZOS)
    b = io.BytesIO(); ph.save(b, 'JPEG', quality=82, optimize=True)
    s.defs.append(f'<clipPath id="ac"><circle cx="60" cy="60" r="60"/></clipPath><g id="av"><image href="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}" width="120" height="120" clip-path="url(#ac)"/></g>')
    D, KT = '10s', '0;.10;.18;.22;.60;.68;.88;.96;1'
    SP = ';'.join(['.32 .72 0 1'] * 8)

    def an(attr, vals):
        return (f'<animate attributeName="{attr}" dur="{D}" begin="0s" repeatCount="indefinite" calcMode="spline" '
                f'keyTimes="{KT}" keySplines="{SP}" values="{";".join(str(v) for v in vals)}"/>')

    def fade(times, vals):  # opacity keyframes with their own key times
        return (f'<animate attributeName="opacity" dur="{D}" begin="0s" repeatCount="indefinite" keyTimes="{times}" values="{vals}"/>')

    wv = [120, 120, 450, 420, 420, 230, 230, 120, 120]
    hv = [34, 34, 68, 64, 64, 44, 44, 34, 34]
    xv = [500 - w / 2 for w in wv]
    s.add(f'<rect x="{xv[0]:g}" y="14" width="{wv[0]}" height="{hv[0]}" rx="{hv[0] / 2:g}" fill="#000" stroke="#2a2a2a" stroke-width="1">'
          + an('x', [f'{v:g}' for v in xv]) + an('width', wv) + an('height', hv) + an('rx', [h / 2 for h in hv]) + '</rect>')
    # idle: camera lens
    s.add('<g opacity="1">' + fade('0;.10;.14;.92;.96;1', '1;1;0;0;1;1') +
          '<circle cx="538" cy="31" r="6" fill="#0c0c14" stroke="#1d1d2b" stroke-width="1.5"/><circle cx="537" cy="30" r="1.6" fill="#2b3a6b"/></g>')

    def bars(x0, y0, h, g):
        out = ''
        for i, (d, mx) in enumerate([(.9, 1), (.7, .55), (1.1, .8), (.8, .45), (1.0, .9)]):
            bx = x0 + i * 7
            out += (f'<rect x="{bx}" y="{y0 - h * .2:g}" width="4" height="{h * .2:g}" rx="2" fill="#30d158">'
                    f'<animate attributeName="height" values="{h * .2:g};{h * mx:g};{h * .25:g};{h * mx * .8:g};{h * .2:g}" dur="{d}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="y" values="{y0 - h * .2:g};{y0 - h * mx:g};{y0 - h * .25:g};{y0 - h * mx * .8:g};{y0 - h * .2:g}" dur="{d}s" repeatCount="indefinite"/></rect>')
        return out

    # expanded content
    s.add('<g opacity="0">' + fade('0;.17;.23;.58;.62;1', '0;0;1;1;0;0'))
    s.add('<g transform="translate(306 22) scale(.4)"><use href="#av"/></g>')
    s.t(364, 44, 'Akshay Kisku', 'A9', 16, W)
    s.t(364, 62, 'Full Stack Developer · Kolkata', 'A5', 11.5, '#9a9a9a')
    s.add(bars(656, 62, 28, 0))
    s.add('</g>')
    # compact content
    s.add('<g opacity="0">' + fade('0;.66;.70;.86;.90;1', '0;0;1;1;0;0'))
    s.add('<g transform="translate(398 20) scale(.27)"><use href="#av"/></g>')
    s.add(bars(570, 52, 20, 0))
    s.add('</g>')
    s.save('tw-island.svg')


def buttons():
    for name, label, fill, fg, ic in [('tw-btn-live.svg', 'VIEW LIVE PORTFOLIO', Y, K, 'star'),
                                      ('tw-btn-github.svg', 'GITHUB @AKSHUKISKU', K, Y, 'target')]:
        w = tw(label, 'A8', 16) + 118
        s = Svg(int(w) + 8, 72, label.title(), f'Button: {label.lower()}.')
        s.css.append('@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(5px)}}.nudge{animation:nudge 1.2s ease-in-out infinite}')
        c = 16
        s.add(f'<polygon points="4,4 {w - c},4 {w},{4 + c} {w},68 {4 + c},68 4,{68 - c}" fill="{fill}" stroke="{Y}" stroke-width="2"/>')
        s.add(icon(ic, 24, 24, 24, fg, 'spin' if ic == 'target' else 'twk'))
        s.t(62, 42, label, 'A8', 16, fg)
        s.add(f'<g transform="translate({w - 40} 43)"><g class="nudge">')
        s.add(f'<path d="M-4 -6h18M8 -12l7 6-7 6" fill="none" stroke="{fg}" stroke-width="3"/>')
        s.add('</g></g>')
        s.save(name)


if __name__ == '__main__':
    cover(); release(); marquee(); capabilities(); stack(); projects(); contact(); title_bar(); buttons(); island()
