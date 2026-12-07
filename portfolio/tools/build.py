import re, urllib.parse
from glyphs import word
t=open('template.html').read()
def svg(s, cls='wm'):
    d,w=word(s)
    # one path per letter-part so GSAP can stagger them
    parts=re.findall(r'M[^Z]*Z',d)
    return f'<svg class="{cls}" viewBox="-0.5 -0.5 {w+1} 11" aria-hidden="true">'+''.join(f'<path d="{p}"/>' for p in parts)+'</svg>'
t=t.replace('{{WM_FULL}}',svg('AKSHAY KISKU')).replace('{{WM_AK}}',svg('AK'))
jp=''.join(sorted({c for c in t if ord(c)>0x2e80}))
t=t.replace('{{JP_TEXT}}',urllib.parse.quote(jp))
open('../index.html','w').write(t)
print(len(t), jp)
