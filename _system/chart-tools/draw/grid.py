import sys, json, os
from lib import *
chart_json, out = sys.argv[1:3]
G=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'style.json')))['grid']
C=json.load(open(chart_json))
head=G['svg']; style=G['style']
ORDER=G['order']
assert ORDER==[b['id'] for b in C['bodies']]+['ascendant','midheaven'], 'bodies must be in the usual order'
n=len(ORDER); X=[33+42*k for k in range(n)]; Y0=442
heads=G['heads']  # column glyphs, Sun to Midheaven
# each aspect glyph: (outline, center of its outline, nudge from the cell's center)
tmpl={c:(a['d'],tuple(a['center']),tuple(a['offset'])) for c,a in G['aspects'].items()}
tail=G['legend']  # key boxes and the orbs note, drawn as they are
BASE=float(sys.argv[3]) if len(sys.argv)>3 else 12.8
DJ=Font('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
cls={'conjunction':'conj','opposition':'opp','trine':'soft','square':'hard','sextile':'sext'}
asp={}
for a in C['aspects']:
    i,j=sorted((ORDER.index(a['a']),ORDER.index(a['b']))); asp[(i,j)]=a
o=[head,style,'<rect class="bg" width="864" height="475" rx="18"/>']
for j in range(n):
    o.extend(heads[j])
    for i in range(j):
        x=(X[i]+X[j])/2; y=Y0-21*(j-i)
        o.append(f'<path class="cell" d="M{x-21:.2f} {y:.2f}L{x:.2f} {y-21:.2f}L{x+21:.2f} {y:.2f}L{x:.2f} {y+21:.2f}Z"/>')
        if (i,j) in asp:
            a=asp[(i,j)]; c=cls[a['aspect']]; d,(ox,oy),(dx,dy)=tmpl[c]
            o.append(f'<path class="{c}" d="{translate(d,x+dx-ox,y+dy-oy)}"/>')
            mins=round(a['orb']*60); orb=f"{mins//60}°{mins%60:02d}'"
            o.append(f'<path class="dim" d="{DJ.path(orb,7.5,anchor="middle",x=x,baseline=y+BASE)}"/>')
o.extend(tail); o.append('</svg>')
open(out,'w').write('\n'.join(o)+'\n')
