"""Build assets/lookbook.svg: the techwear 'Look 01' photo panel for the GitHub README.

Photo is composited onto the studio-grey backdrop and embedded as JPEG; Archivo and
JetBrains Mono are subset and embedded; the wordmark uses the custom techno glyphs.
Usage: FONTDIR=<unpacked @fontsource folders> python3 tools/build_lookbook.py <photo.png> assets
"""
import base64, io, os, sys, html
from PIL import Image, ImageFilter
from fontTools.ttLib import TTFont
from fontTools import subset
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'portfolio', 'tools'))
from glyphs import word

FONTDIR = os.environ.get('FONTDIR', 'fonts')
PHOTO, OUT = sys.argv[1], sys.argv[2]
FONTS = {'ARC': f'{FONTDIR}/fontsource-archivo/package/files/archivo-latin-900-normal.woff2',
         'MONO': f'{FONTDIR}/fontsource-jetbrains-mono/package/files/jetbrains-mono-latin-500-normal.woff2',
         'MONOB': f'{FONTDIR}/fontsource-jetbrains-mono/package/files/jetbrains-mono-latin-700-normal.woff2'}
K, Y, P, W, M = '#0b0b0b', '#efe31b', '#ebe9e2', '#f6f5f0', '#b9b7b0'
used = {k: set() for k in FONTS}
parts = []


def t(x, y, s, f='MONO', size=14, fill=K, anchor='start', extra=''):
    used[f].update(s)
    a = '' if anchor == 'start' else f' text-anchor="{anchor}"'
    parts.append(f'<text x="{x}" y="{y}" font-family="{f}" font-size="{size}" fill="{fill}"{a}{extra}>{html.escape(s)}</text>')


def plus(x, y, col=W):
    parts.append(f'<path d="M{x-8} {y}h16M{x} {y-8}v16" stroke="{col}" stroke-width="2.5" class="pl"/>')


def barcode(x, y, w, h, col=K):
    pat = [2, 1, 1, 2, 3, 1, 1, 1, 2, 2, 1, 3, 1, 1, 2, 1]
    cx, i, out = x, 0, ''
    while cx < x + w:
        bw = pat[i % len(pat)]
        if i % 2 == 0:
            out += f'<rect x="{cx}" y="{y}" width="{bw * 1.5}" height="{h}"/>'
        cx += bw * 1.5 + 1.5; i += 1
    parts.append(f'<g fill="{col}">{out}</g>')


# ---- photo plate 1000 x 1000
SW, SH = 1000, 1000
bg = Image.new('RGB', (SW, SH))
top, bot = (222, 220, 213), (201, 198, 189)
for yy in range(SH):
    c = tuple(int(top[i] + (bot[i] - top[i]) * yy / SH) for i in range(3))
    bg.paste(c, (0, yy, SW, yy + 1))
ph = Image.open(PHOTO).convert('RGBA')
ph_h = 1080; ph_w = int(ph.width * ph_h / ph.height)
ph = ph.resize((ph_w, ph_h), Image.LANCZOS)
r, g, b, a = ph.split()
ph = Image.merge('RGBA', (*Image.merge('RGB', (r, g, b)).filter(ImageFilter.UnsharpMask(2, 50, 2)).split(), a))
fade = Image.new('L', (ph_w, ph_h), 255)
edge = int(ph_w * .09)
for xx in range(edge):
    v = int(255 * xx / edge)
    fade.paste(v, (xx, 0, xx + 1, ph_h)); fade.paste(v, (ph_w - 1 - xx, 0, ph_w - xx, ph_h))
from PIL import ImageChops
ph.putalpha(ImageChops.multiply(ph.getchannel('A'), fade))
bg.paste(ph, ((SW - ph_w) // 2, 30), ph)
buf = io.BytesIO(); bg.save(buf, 'JPEG', quality=84, optimize=True, progressive=True)
img64 = base64.b64encode(buf.getvalue()).decode()

TOP, BOT = 64, 128
H = TOP + SH + BOT
parts.append(f'<rect width="1000" height="{H}" fill="{K}"/>')
# top bar
parts.append(f'<rect x="0" y="0" width="1000" height="{TOP}" fill="#141414"/>')
t(24, 39, '[W] AK/STUDIO', size=14, fill=M); t(172, 39, 'SHOT NO. AK-0001 / D / 26', size=14, fill=M)
t(976, 39, 'DESIGNED BY AKSHAY KISKU   [WORLD WIDE] CONNECTION', size=14, fill=M, anchor='end')
# photo
parts.append(f'<g clip-path="url(#sc)"><image href="data:image/jpeg;base64,{img64}" x="0" y="{TOP}" width="{SW}" height="{SH}" class="ph"/>'
             f'<rect class="scan" x="0" y="{TOP}" width="1000" height="3" fill="{Y}" opacity=".85"/></g>')
for x, y in ((36, TOP + 36), (964, TOP + 36), (36, TOP + SH - 36), (964, TOP + SH - 36)):
    plus(x, y)
for (x, lines, anchor) in ((64, ['LOOK 01', 'DEVELOPER_'], 'start'), (936, ['BLACK JACKET', 'GLASSES ON'], 'end')):
    wbox = 130
    bx = x if anchor == 'start' else x - wbox
    parts.append(f'<rect x="{bx}" y="{TOP + 20}" width="{wbox}" height="48" fill="{P}"/>')
    for i, ln in enumerate(lines):
        t(bx + (10 if anchor == 'start' else wbox - 10), TOP + 40 + i * 18, ln, 'MONOB', 13, K, anchor)
# wordmark across the chest
d, ww = word('AKSHAY KISKU')
sc = 760 / ww
parts.append(f'<g class="wm" transform="translate({500 - 380 - 10} {TOP + 600}) skewX(-12) scale({sc})">'
             f'<path d="{d}" fill="#000" opacity=".5" transform="translate(.35 .35)"/><path d="{d}" fill="{W}"/></g>')
# bottom strip
by = TOP + SH
parts.append(f'<rect x="0" y="{by}" width="1000" height="{BOT}" fill="{Y}"/>')
parts.append(f'<rect x="24" y="{by + 34}" width="14" height="14" fill="{K}"/>')
t(46, by + 48, 'AK_0213F', 'ARC', 20)
t(196, by + 47, '©2026 AK/STUDIO', size=15)
barcode(370, by + 24, 150, 34)
t(546, by + 47, 'FULL STACK · KOLKATA', size=15)
parts.append(f'<rect x="862" y="{by + 24}" width="114" height="36" fill="{K}"/>')
t(919, by + 48, 'READY', 'MONOB', 16, Y, 'middle', ' class="rd"')
parts.append(f'<rect x="24" y="{by + 80}" width="952" height="1.5" fill="{K}"/>')
t(24, by + 108, 'REACT · NEXT.JS · NODE.JS · DJANGO · AI / ML', size=13)
t(976, by + 108, 'GITHUB.COM/AKSHUKISKU', 'MONOB', 13, K, 'end')

css = ''
for k, chars in used.items():
    o = subset.Options(); o.flavor = 'woff2'; o.name_IDs = []
    f = TTFont(FONTS[k]); s = subset.Subsetter(o); s.populate(text=''.join(chars | {' '})); s.subset(f)
    b = io.BytesIO(); f.flavor = 'woff2'; f.save(b)
    css += f"@font-face{{font-family:'{k}';src:url(data:font/woff2;base64,{base64.b64encode(b.getvalue()).decode()}) format('woff2')}}"
css += ('text{white-space:pre}'
        '@keyframes scan{0%{transform:translateY(0)}100%{transform:translateY(' + str(SH - 3) + 'px)}}.scan{animation:scan 4s linear infinite}'
        '@keyframes bl{50%{opacity:0}}.rd{animation:bl 1.2s steps(1) infinite}.pl{animation:bl 2.4s steps(1) infinite}'
        '@media (prefers-reduced-motion:reduce){*{animation:none!important}}')
svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {H}" width="1000" height="{H}" role="img" aria-labelledby="t d">'
       f'<title id="t">Akshay Kisku - Look 01</title><desc id="d">Techwear lookbook card: Akshay Kisku smiling in glasses and a black hooded jacket, '
       f'with the AKSHAY KISKU wordmark across the chest and a yellow spec strip: full stack developer, Kolkata.</desc>'
       f'<defs><style>{css}</style><clipPath id="sc"><rect x="0" y="{TOP}" width="1000" height="{SH}"/></clipPath></defs>{"".join(parts)}</svg>')
open(os.path.join(OUT, 'lookbook.svg'), 'w').write(svg)
print(f'lookbook.svg {len(svg) / 1024:.0f} KB')
