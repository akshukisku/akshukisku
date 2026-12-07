"""Generate the dark glassmorphism profile panels for github.com/akshukisku.

Each panel is a self-contained SVG with its own glowing background, frosted
glass cards (translucent fills, gradient rims, inner highlights) and Poppins
subset and embedded as WOFF2. Animations are CSS only, so they play in
GitHub's <img> rendering.
"""
import base64, io, os, sys, html, math
from fontTools.ttLib import TTFont
from fontTools import subset

FONTDIR = os.environ.get('FONTDIR', 'fonts')  # folder with the unpacked @fontsource/poppins package
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
os.makedirs(OUT, exist_ok=True)

WEIGHTS = (300, 400, 500, 600, 700)
FONTS = {w: f'{FONTDIR}/poppins/package/files/poppins-latin-{w}-normal.woff2' for w in WEIGHTS}
_tt = {w: TTFont(p) for w, p in FONTS.items()}

WHITE = '#ffffff'; SOFT = '#e6e0ff'; MUTED = '#b9b2dd'; DIM = '#8d86b8'
VIOLET = '#a66bff'; LILAC = '#c9a6ff'; BLUE = '#5b6cff'; MAGENTA = '#d04dff'


def esc(s):
    return html.escape(s, quote=True)


def tw(s, weight=400, size=16, ls=0):
    f = _tt[weight]; cmap = f.getBestCmap(); hm = f['hmtx']; upm = f['head'].unitsPerEm
    w = 0
    for ch in s:
        g = cmap.get(ord(ch))
        if g is None:
            raise ValueError(f'missing glyph {ch!r}')
        w += hm[g][0]
    return w / upm * size + ls * len(s)


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h, self.title, self.desc = w, h, title, desc
        self.parts, self.defs, self.css = [], [], []
        self.used = {w: set() for w in WEIGHTS}
        self._id = 0

    def uid(self, p):
        self._id += 1
        return f'{p}{self._id}'

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, weight=400, size=16, fill=SOFT, anchor='start', ls=0, extra=''):
        tw(s, weight, size)
        self.used[weight].update(s)
        a = '' if anchor == 'start' else f' text-anchor="{anchor}"'
        l = f' letter-spacing="{ls}"' if ls else ''
        self.add(f'<text x="{x:g}" y="{y:g}" font-family="P{weight}" font-size="{size}" fill="{fill}"{a}{l}{extra}>{esc(s)}</text>')

    def justify(self, x, y, width, lines, weight=300, size=15, lh=22, fill=SOFT):
        """Justified paragraph: every line but the last is stretched to width."""
        for i, ln in enumerate(lines):
            words = ln.split()
            self.used[weight].update(ln)
            if i == len(lines) - 1 or len(words) == 1:
                self.text(x, y + i * lh, ln, weight, size, fill)
                continue
            total = sum(tw(w_, weight, size) for w_ in words)
            gap = (width - total) / (len(words) - 1)
            cx = x; spans = []
            for w_ in words:
                spans.append(f'<tspan x="{cx:.1f}">{esc(w_)}</tspan>')
                cx += tw(w_, weight, size) + gap
            self.add(f'<text y="{y + i*lh:g}" font-family="P{weight}" font-size="{size}" fill="{fill}">{"".join(spans)}</text>')

    def font_css(self):
        out = []
        for w, chars in self.used.items():
            if not chars:
                continue
            o = subset.Options(); o.flavor = 'woff2'; o.layout_features = ['kern']; o.name_IDs = []
            f = TTFont(FONTS[w]); sub = subset.Subsetter(o); sub.populate(text=''.join(sorted(chars | {' '}))); sub.subset(f)
            b = io.BytesIO(); f.flavor = 'woff2'; f.save(b)
            out.append(f"@font-face{{font-family:'P{w}';src:url(data:font/woff2;base64,{base64.b64encode(b.getvalue()).decode()}) format('woff2')}}")
        return ''.join(out)

    def save(self, name):
        css = self.font_css() + 'text{white-space:pre}' + ''.join(self.css) + \
            '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
        s = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
             f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="t d"><title id="t">{esc(self.title)}</title>'
             f'<desc id="d">{esc(self.desc)}</desc><defs><style>{css}</style>{"".join(self.defs)}</defs>{"".join(self.parts)}</svg>')
        open(os.path.join(OUT, name), 'w').write(s)
        print(f'{name}: {len(s)/1024:.1f} KB')


ANIM = """
@keyframes drift1{0%,100%{transform:translate(0,0)}50%{transform:translate(40px,25px)}}
@keyframes drift2{0%,100%{transform:translate(0,0)}50%{transform:translate(-50px,-20px)}}
.b1{animation:drift1 14s ease-in-out infinite}.b2{animation:drift2 18s ease-in-out infinite}
@keyframes twinkle{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.35;transform:scale(.6)}}
.spark{animation:twinkle 3s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes shine{0%{transform:translateX(-300px)}60%,100%{transform:translateX(1300px)}}.shine{animation:shine 7s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.9}50%{opacity:.35}}.pulse{animation:pulse 2.4s ease-in-out infinite}
@keyframes ring{0%{r:7;opacity:.8}100%{r:16;opacity:0}}.ring{animation:ring 2.4s ease-out infinite}
"""


# ---------------------------------------------------------------- building blocks
def background(s, blobs):
    """Near-black violet base with blurred colour blobs: the 'light' glass refracts."""
    g = s.uid('bg'); f = s.uid('blur')
    s.defs.append(f'<linearGradient id="{g}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#14062e"/>'
                  f'<stop offset=".5" stop-color="#0b0618"/><stop offset="1" stop-color="#0d0b3a"/></linearGradient>'
                  f'<filter id="{f}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="70"/></filter>')
    s.add(f'<rect width="{s.w}" height="{s.h}" fill="url(#{g})"/>')
    out = ''
    for i, (cx, cy, r, col, op) in enumerate(blobs):
        out += f'<g class="b{i % 2 + 1}"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}" opacity="{op}"/></g>'
    s.add(f'<g filter="url(#{f})">{out}</g>')
    # fine grain so large flat areas don't band
    n = s.uid('n')
    s.defs.append(f'<filter id="{n}"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" stitchTiles="stitch"/>'
                  f'<feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .05 0"/></filter>')
    s.add(f'<rect width="{s.w}" height="{s.h}" filter="url(#{n})"/>')


def glass(s, x, y, w, h, r=26, strength=1.0, path=None):
    """A frosted card: translucent fill, bright top-left rim fading out, soft drop glow."""
    fill = s.uid('gf'); rim = s.uid('gr'); sh = s.uid('gs')
    s.defs.append(f'<linearGradient id="{fill}" x1="0" y1="0" x2="1" y2="1">'
                  f'<stop offset="0" stop-color="#fff" stop-opacity="{.13*strength:.3f}"/>'
                  f'<stop offset=".55" stop-color="#b9a6ff" stop-opacity="{.06*strength:.3f}"/>'
                  f'<stop offset="1" stop-color="#fff" stop-opacity="{.03*strength:.3f}"/></linearGradient>'
                  f'<linearGradient id="{rim}" x1="0" y1="0" x2="1" y2="1">'
                  f'<stop offset="0" stop-color="#fff" stop-opacity=".75"/><stop offset=".35" stop-color="{LILAC}" stop-opacity=".35"/>'
                  f'<stop offset=".7" stop-color="{VIOLET}" stop-opacity=".18"/><stop offset="1" stop-color="{VIOLET}" stop-opacity=".7"/></linearGradient>'
                  f'<filter id="{sh}" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur stdDeviation="18"/></filter>')
    shape = path or f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>'
    def styled(attrs):
        return shape.replace('/>', f' {attrs}/>', 1)
    s.add(f'<g opacity=".55" filter="url(#{sh})">{styled(f"fill=\"#05020f\" transform=\"translate(0 14)\"")}</g>')
    s.add(styled(f'fill="url(#{fill})"'))
    s.add(styled(f'fill="none" stroke="url(#{rim})" stroke-width="1.6"'))


def pill(s, x, y, w, h, label=None, weight=400, size=16, icon=None, strength=1.4, fill_col=SOFT):
    glass(s, x, y, w, h, h / 2, strength)
    if label:
        if icon:
            s.add(icon(x + 34, y + h / 2))
            s.text(x + 62 + (w - 62 - 24) / 2, y + h / 2 + size * .36, label, weight, size, fill_col, 'middle', 0.5)
        else:
            s.text(x + w / 2, y + h / 2 + size * .36, label, weight, size, fill_col, 'middle', 0.5)


def dots(s, x, y, n=3, r=10, gap=12):
    for i in range(n):
        s.add(f'<circle cx="{x + i*(2*r+gap)}" cy="{y}" r="{r}" fill="#fff" fill-opacity=".55"/>'
              f'<circle cx="{x + i*(2*r+gap)}" cy="{y}" r="{r}" fill="none" stroke="#fff" stroke-opacity=".6"/>')


def dot_grid(s, x, y, cols=5, rows=3, step=6):
    s.add(''.join(f'<circle cx="{x + c*step}" cy="{y + r*step}" r="1.1" fill="{MUTED}"/>' for r in range(rows) for c in range(cols)))


def sparkle(s, x, y, r=14, delay=0):
    d = f'M{x} {y-r}C{x+1.5} {y-3} {x+3} {y-1.5} {x+r} {y}C{x+3} {y+1.5} {x+1.5} {y+3} {x} {y+r}C{x-1.5} {y+3} {x-3} {y+1.5} {x-r} {y}C{x-3} {y-1.5} {x-1.5} {y-3} {x} {y-r}Z'
    g = s.uid('sg')
    s.defs.append(f'<radialGradient id="{g}"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="{LILAC}" stop-opacity="0"/></radialGradient>')
    s.add(f'<circle cx="{x}" cy="{y}" r="{r*1.6}" fill="url(#{g})" opacity=".5"/>'
          f'<path d="{d}" fill="#fff" class="spark" style="animation-delay:{delay}s"/>')


def globe_icon(cx, cy, r=13, col='#fff'):
    return (f'<g fill="none" stroke="{col}" stroke-width="1.8"><circle cx="{cx}" cy="{cy}" r="{r}"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{r*.45}" ry="{r}"/><path d="M{cx-r} {cy}H{cx+r}M{cx-r*.85} {cy-r*.5}H{cx+r*.85}M{cx-r*.85} {cy+r*.5}H{cx+r*.85}"/></g>')


def pin_icon(cx, cy, col='#fff'):
    return (f'<g fill="none" stroke="{col}" stroke-width="1.8"><path d="M{cx} {cy+13}c-7-8-10-12-10-17a10 10 0 0 1 20 0c0 5-3 9-10 17z"/>'
            f'<circle cx="{cx}" cy="{cy-4}" r="3.5"/></g>')


def gh_icon(cx, cy, col='#fff'):
    # simple cat-free "code" glyph to avoid reproducing the GitHub mark
    return (f'<g fill="none" stroke="{col}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M{cx-6} {cy-8}l-8 8 8 8M{cx+6} {cy-8}l8 8-8 8M{cx+3} {cy-11}l-6 22"/></g>')


def bolt_icon(cx, cy, col='#fff'):
    return f'<path d="M{cx+2} {cy-13}l-10 15h8l-2 11 10-15h-8z" fill="none" stroke="{col}" stroke-width="1.8" stroke-linejoin="round"/>'


def fade_text(s, x, y, txt, weight, size, ls=0, anchor='start'):
    """Heading with the reference's soft fade at both ends."""
    g = s.uid('ft')
    w = tw(txt, weight, size, ls)
    x0 = x if anchor == 'start' else x - w / 2
    s.defs.append(f'<linearGradient id="{g}" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{x0 + w}" y2="0">'
                  f'<stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset=".12" stop-color="#fff"/>'
                  f'<stop offset=".85" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity=".35"/></linearGradient>')
    s.text(x, y, txt, weight, size, f'url(#{g})', anchor, ls)


def hr(s, x, y, w):
    g = s.uid('hr')
    s.defs.append(f'<linearGradient id="{g}" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                  f'<stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="1.5" fill="url(#{g})"/>')


# ================================================================ HERO / PROFILE CARD
def hero():
    W, H = 1000, 592
    s = Svg(W, H, 'AKSHAY - Full Stack Developer',
            'Dark glassmorphism profile card. AKSHAY, Full Stack Developer: building scalable, performant and impactful web '
            'experiences with React.js, Next.js, Node.js and Django, with a growing focus on AI, ML and computer vision. '
            'Based in Kolkata, India. github.com/akshukisku.')
    s.css.append(ANIM + """
@keyframes wave{0%,100%{transform:translateX(0)}50%{transform:translateX(-14px)}}.wave{animation:wave 5s ease-in-out infinite}
@keyframes wave2{0%,100%{transform:translateX(0)}50%{transform:translateX(12px)}}.wave2{animation:wave2 6s ease-in-out infinite}
""")
    background(s, [(120, 120, 260, '#7a1fd6', .75), (900, 520, 300, '#2b2fd1', .7), (560, 330, 200, '#b12ad6', .35), (980, 60, 160, '#4b1fb0', .6)])

    s.text(42, 50, 'PORTFOLIO  |  2026', 400, 17, SOFT, ls=1)
    hr(s, 236, 44, 330)

    # the outer card with the reference's tabbed corner (top right) and stepped bottom edge
    x0, y0, x1, y1 = 30, 92, 970, 470
    tab_x, tab_top = 776, 34
    lx1, ly1 = 430, 560  # left column drops lower than the right part
    r = 26
    p = (f'<path d="M{x0+r} {y0}H{tab_x - 14}a14 14 0 0 0 14 -14V{tab_top + r}a{r} {r} 0 0 1 {r} -{r}H{x1 - r}a{r} {r} 0 0 1 {r} {r}'
         f'V{y1 - r}a{r} {r} 0 0 1 -{r} {r}H{lx1 + r}a{r} {r} 0 0 0 -{r} {r}V{ly1 - r}a{r} {r} 0 0 1 -{r} {r}'
         f'H{x0 + r}a{r} {r} 0 0 1 -{r} -{r}V{y0 + r}a{r} {r} 0 0 1 {r} -{r}Z"/>')
    glass(s, 0, 0, 0, 0, path=p)
    dots(s, 840, 66, 3, 11, 12)
    sparkle(s, 974, 172, 16)

    # avatar tile: monogram with the reference's liquid wave distortion instead of a photo
    ax, ay, aw, ah = 66, 124, 330, 402
    clip = s.uid('ac'); ag = s.uid('ag')
    s.defs.append(f'<clipPath id="{clip}"><rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="18"/></clipPath>'
                  f'<linearGradient id="{ag}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a2a6e"/>'
                  f'<stop offset=".55" stop-color="#6b3fb8"/><stop offset="1" stop-color="#c06bf0"/></linearGradient>')
    tile = f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" fill="url(#{ag})"/>'
    waves = ''
    for i in range(9):
        yy = ay + 230 + i * 20
        amp = 10 + i * 2
        d = f'M{ax - 40} {yy}' + ''.join(f'q{30} {-amp if k % 2 == 0 else amp} 60 0' for k in range(9))
        op = .10 + i * .045
        waves += f'<path d="{d}" fill="none" stroke="#f0c8ff" stroke-opacity="{op:.2f}" stroke-width="{6 + i}"/>'
    s.add(f'<g clip-path="url(#{clip})">{tile}<g class="wave">{waves}</g>')
    mono_g = s.uid('mg')
    s.defs.append(f'<linearGradient id="{mono_g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#e2b8ff" stop-opacity=".55"/></linearGradient>')
    s.used[700].update('AK')
    for i, dx in enumerate((-6, 0, 6)):
        op = .25 if i != 1 else 1
        cls = 'wave2' if i == 0 else ('wave' if i == 2 else '')
        col = '#ff6bd6' if i == 0 else ('#6bd4ff' if i == 2 else f'url(#{mono_g})')
        s.add(f'<g class="{cls}"><text x="{ax + aw/2 + dx}" y="{ay + 250}" font-family="P700" font-size="150" fill="{col}" '
              f'fill-opacity="{op}" text-anchor="middle" letter-spacing="-4">AK</text></g>')
    s.add('</g>')
    s.add(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="18" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="2"/>')
    s.text(ax + aw/2, ay + ah - 30, '< akshukisku />', 500, 17, WHITE, 'middle', 1, ' fill-opacity=".85"')

    # role pill + search circle
    pill(s, 446, 118, 380, 50, 'FULL STACK DEVELOPER', 400, 17)
    glass(s, 850, 116, 54, 54, 27, 1.6)
    s.add(f'<g fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"><circle cx="874" cy="140" r="9"/><path d="M881 147l7 7"/></g>')

    fade_text(s, 446, 262, 'AKSHAY', 700, 68, ls=2)
    bio = ['Full Stack Developer building scalable, performant',
           'and impactful web experiences. Skilled in React.js,',
           'Next.js, Node.js and Django on the front and back',
           'end, with a growing focus on AI, machine learning and',
           'computer vision. Independent developer and student.']
    s.justify(446, 308, 480, bio, 300, 16.5, 25, SOFT)

    pill(s, 470, 486, 470, 56, 'GITHUB.COM/AKSHUKISKU', 400, 18, icon=globe_icon)

    # subtle shine sweeping across the card
    sh = s.uid('shine'); cp = s.uid('cp')
    s.defs.append(f'<linearGradient id="{sh}" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                  f'<stop offset=".5" stop-color="#fff" stop-opacity=".07"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                  f'<clipPath id="{cp}">{p.replace("/>", " />")}</clipPath>')
    s.add(f'<g clip-path="url(#{cp})"><g class="shine"><rect x="-200" y="0" width="160" height="{H}" fill="url(#{sh})" transform="skewX(-20)"/></g></g>')
    s.save('glass-hero.svg')


# ================================================================ TIMELINES (what I build / projects)
def timeline(s, x, y, items, w):
    step = 132
    line_g = s.uid('tl')
    s.defs.append(f'<linearGradient id="{line_g}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".7"/>'
                  f'<stop offset="1" stop-color="#fff" stop-opacity=".15"/></linearGradient>')
    s.add(f'<rect x="{x - 1}" y="{y + 12}" width="2" height="{step * (len(items) - 1)}" fill="url(#{line_g})"/>')
    for i, (title, sub, right, lines) in enumerate(items):
        cy = y + i * step
        s.add(f'<circle cx="{x}" cy="{cy}" r="7" fill="none" stroke="{LILAC}" class="ring" style="animation-delay:{i*.8}s"/>')
        s.add(f'<circle cx="{x}" cy="{cy}" r="11" fill="#2a1d55" stroke="#fff" stroke-opacity=".75" stroke-width="1.5"/>'
              f'<circle cx="{x}" cy="{cy}" r="6" fill="#fff"/>')
        tx = x + 40
        s.text(tx, cy + 6, title, 600, 19, WHITE)
        s.text(tx, cy + 34, sub, 400, 15.5, SOFT)
        if right:
            s.text(x + w, cy + 34, right, 400, 15.5, LILAC, 'end')
        for j, ln in enumerate(lines):
            s.text(tx, cy + 66 + j * 21, ln, 300, 15, MUTED)


def work():
    W, H = 1000, 560
    s = Svg(W, H, 'What I build and projects',
            'Two glass timelines. What I build: full-stack web apps with React.js, Next.js and Node.js; frontend experiences with '
            'Tailwind CSS and Shadcn UI; AI and computer vision with TensorFlow, Keras and OpenCV. Projects: StartupSphere+, a '
            'startup ecosystem platform; Deepfake AI Detection; AGRI-VISION, crop and plant disease management.')
    s.css.append(ANIM)
    background(s, [(60, 480, 260, '#5a17b8', .7), (940, 80, 280, '#2730c9', .7), (520, 280, 180, '#9a24c9', .3)])
    glass(s, 30, 26, 940, 508, 28)
    fade_text(s, 70, 92, 'WHAT I BUILD', 700, 27, ls=1)
    fade_text(s, 530, 92, 'PROJECTS', 700, 27, ls=1)
    dot_grid(s, 700, 74)
    dots(s, 846, 82, 3, 9, 10)
    hr(s, 60, 122, 880)
    left = [('Full-Stack Web Apps', 'React.js  ·  Next.js  ·  Node.js', '', ['End-to-end apps with Express.js', 'and Django back ends.']),
            ('Frontend Experiences', 'Tailwind CSS  ·  Shadcn UI', '', ['Fast, polished UIs with Zustand', 'and TanStack Query.']),
            ('AI + Computer Vision', 'TensorFlow  ·  Keras  ·  OpenCV', '', ['ML models and vision pipelines', 'written in Python.'])]
    right = [('StartupSphere+', 'Platform', 'Dashboards', ['Ecosystem for founders, investors', 'and mentors, with role dashboards.']),
             ('Deepfake AI Detection', 'AI / ML', 'Django', ['Detects deepfake media with', 'TensorFlow/Keras and vision.']),
             ('AGRI-VISION', 'AgriTech', 'Prediction', ['Crop and plant disease care with', 'prediction and admin workflows.'])]
    timeline(s, 80, 168, left, 380)
    timeline(s, 540, 168, right, 390)
    sparkle(s, 960, 30, 12, 1.2)
    s.save('glass-work.svg')


# ================================================================ SKILLS
def skills():
    groups = [('Languages', ['JavaScript', 'TypeScript', 'Python']),
              ('Frontend', ['HTML5 & CSS3', 'React.js', 'Next.js', 'Tailwind CSS', 'Shadcn UI']),
              ('Backend', ['Node.js', 'Express.js', 'Django', 'REST APIs']),
              ('Data', ['MongoDB', 'Supabase', 'Appwrite']),
              ('State', ['Zustand', 'Redux Toolkit', 'TanStack Query']),
              ('AI / ML', ['TensorFlow', 'Keras', 'OpenCV']),
              ('Tools', ['Git', 'GitHub', 'VS Code', 'Postman', 'Figma'])]
    # flow all chips, left to right, wrapping inside the card
    chips = [c for _, cs in groups for c in cs]
    size, ph, h, gapx, gapy = 16, 26, 46, 14, 16
    x0, maxx = 62, 938
    rows, cur, cx = [], [], x0
    for c in chips:
        w = tw(c, 400, size) + 2 * ph
        if cx + w > maxx and cur:
            rows.append(cur); cur, cx = [], x0
        cur.append((c, w)); cx += w + gapx
    rows.append(cur)
    W = 1000
    H = 170 + len(rows) * (h + gapy) + 30
    s = Svg(W, H, 'Skills', 'Skills as glass pills: ' + ', '.join(chips) + '.')
    s.css.append(ANIM)
    background(s, [(880, H - 40, 260, '#2b2fd1', .75), (80, 40, 220, '#7a1fd6', .65)])
    glass(s, 30, 22, 940, H - 52, 28)
    fade_text(s, 62, 88, 'SKILLS', 700, 27, ls=1)
    dot_grid(s, 182, 70)
    dots(s, 846, 78, 3, 9, 10)
    hr(s, 60, 118, 880)
    y = 148
    for row in rows:
        # centre each row
        rw = sum(w for _, w in row) + gapx * (len(row) - 1)
        x = (W - rw) / 2
        for c, w in row:
            pill(s, x, y, w, h, c, 400, size, strength=1.5)
            x += w + gapx
        y += h + gapy
    s.save('glass-skills.svg')


# ================================================================ CONTACT
def contact():
    W, H = 1000, 300
    s = Svg(W, H, "Let's connect", "Glass contact card: let's build something together. GitHub @akshukisku, Kolkata, India, open to collaborations.")
    s.css.append(ANIM)
    background(s, [(160, 260, 240, '#6a1bd0', .7), (860, 60, 260, '#2b2fd1', .7)])
    glass(s, 30, 22, 940, 248, 28)
    fade_text(s, W / 2, 96, "LET'S BUILD SOMETHING", 700, 30, ls=1, anchor='middle')
    s.text(W / 2, 130, 'Got an idea, a project or a bug to squash? Say hi.', 300, 17, SOFT, 'middle')
    pills = [('@akshukisku', gh_icon), ('Kolkata, India', pin_icon), ('Open to collabs', bolt_icon)]
    ws = [tw(t, 400, 17) + 110 for t, _ in pills]
    x = (W - sum(ws) - 2 * 22) / 2
    for (t, ic), w in zip(pills, ws):
        pill(s, x, 168, w, 56, t, 400, 17, icon=ic, strength=1.5)
        x += w + 22
    sparkle(s, 70, 60, 13); sparkle(s, 930, 236, 10, 1.5)
    dots(s, 852, 64, 3, 7, 8)
    s.save('glass-contact.svg')


def snake_title():
    W, H = 1000, 96
    s = Svg(W, H, 'Contribution graph', 'Glass title bar for the contribution graph below.')
    s.css.append(ANIM)
    background(s, [(200, 50, 160, '#7a1fd6', .6), (820, 50, 160, '#2b2fd1', .6)])
    glass(s, 30, 16, 940, 64, 32, 1.3)
    s.text(66, 56, 'CONTRIBUTIONS', 600, 19, WHITE, ls=2)
    s.text(232 + 22, 56, 'a snake eats my commits, refreshed every 12 hours', 300, 16, MUTED)
    dots(s, 870, 48, 3, 8, 9)
    s.save('glass-snake-title.svg')


def button():
    W, H = 330, 80
    s = Svg(W, H, 'GitHub @akshukisku', 'Glass button: follow @akshukisku on GitHub.')
    s.css.append(ANIM)
    s.defs.append(f'<clipPath id="bc"><rect x="10" y="12" width="{W-20}" height="{H-24}" rx="{(H-24)/2}"/></clipPath>')
    s.add('<g clip-path="url(#bc)">')
    background(s, [(60, 40, 90, '#7a1fd6', .9), (280, 40, 90, '#2b2fd1', .9)])
    s.add('</g>')
    pill(s, 10, 12, W - 20, H - 24, 'FOLLOW @AKSHUKISKU', 500, 16, icon=gh_icon, strength=1.8, fill_col=WHITE)
    s.save('glass-btn-github.svg')


if __name__ == '__main__':
    hero(); work(); skills(); snake_title(); contact(); button()
