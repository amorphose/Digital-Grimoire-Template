import sys, json, math, os
from lib import *
chart_json, out = sys.argv[1:3]
W=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'style.json')))['wheel']
C=json.load(open(chart_json))
head=W['svg']; style=W['style']
# each glyph: (class, outline, center of its outline[, nudge from its slot])
signs=[(s['class'],s['d'],tuple(s['center']),tuple(s['offset'])) for s in W['signs']]
glyph={k:(g['class'],g['d'],tuple(g['center'])) for k,g in W['bodies'].items()}
retro=(W['retrograde']['d'],tuple(W['retrograde']['center']))

DJ=Font('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
CX=CY=410.0
def txt(t,size,cx,cy): return DJ.path(t,size,anchor='middle',x=cx,baseline=cy+1493/2048*size/2)
asc=C['angles'][0]['longitude']; mc=C['angles'][1]['longitude']
def ang(L): return (180+(L-asc))%360
def P(r,a): t=math.radians(a); return CX+r*math.cos(t), CY-r*math.sin(t)
def line(cls,r1,a1,r2,a2,extra=''):
    x1,y1=P(r1,a1);x2,y2=P(r2,a2)
    return f'<line class="{cls}"{extra} x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}"/>'
def place(entry,cx,cy):
    cls,d,(ox,oy)=entry[:3]
    if len(entry)>3: cx+=entry[3][0]; cy+=entry[3][1]
    return f'<path class="{cls}" d="{translate(d,cx-ox,cy-oy)}"/>'
o=[head,style,'<rect class="bg" width="820" height="820" rx="18"/>',
 '<circle class="band" cx="410.0" cy="410.0" r="395"/>','<circle class="bg" cx="410.0" cy="410.0" r="345"/>',
 '<circle class="ln" cx="410.0" cy="410.0" r="395" stroke-width="1.3"/>','<circle class="ln" cx="410.0" cy="410.0" r="345" stroke-width="1.3"/>',
 '<circle class="th" cx="410.0" cy="410.0" r="318" stroke-width="1.3"/>','<circle class="ln" cx="410.0" cy="410.0" r="170" stroke-width="1.3"/>']
for i in range(12):
    o.append(line('ln',345,ang(i*30),395,ang(i*30),' stroke-width="1.1"'))
    o.append(place(signs[i],*P(370,ang(i*30+15))))
for dgr in range(360):
    o.append(line('th',345,ang(dgr),338 if dgr%5==0 else 341.5,ang(dgr)))
ROM=['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII']
cus=[h['longitude'] for h in C['houses']]
for i in range(12):
    a=ang(cus[i])
    o.append(line('ax',170,a,395,a) if i in(0,3,6,9) else line('cusp',170,a,345,a))
    nxt=cus[(i+1)%12]; mid=cus[i]+((nxt-cus[i])%360)/2
    o.append(f'<path class="dim" d="{txt(ROM[i],12,*P(187,ang(mid)))}"/>')
# spread display angles: the four angle lines are walls, and glyphs stay in the
# sector (between two angles) where the body really is
B=sorted(C['bodies'],key=lambda b:b['longitude'])
tru=[ang(b['longitude']) for b in B]
n=len(B); MIN=9.5
AXES=sorted([180.0,0.0,ang(mc)%360,(ang(mc)+180)%360])
def wall(a): return 2.5+2.0*abs(math.sin(math.radians(a)))
disp={}
for s_i in range(4):
    A0=AXES[s_i]; span=(AXES[(s_i+1)%4]-A0)%360
    lo=wall(A0); hi=span-wall(AXES[(s_i+1)%4])
    idx=sorted([i for i in range(n) if (tru[i]-A0)%360<span],key=lambda i:(tru[i]-A0)%360)
    if not idx: continue
    vals=[(tru[i]-A0)%360 for i in idx]
    def pos_of(cl):
        m=sum(vals[k] for k in cl)/len(cl); w=(len(cl)-1)*MIN
        ps=[m-w/2+j*MIN for j in range(len(cl))]
        if ps[-1]>hi: ps=[x-(ps[-1]-hi) for x in ps]
        if ps[0]<lo: ps=[x+(lo-ps[0]) for x in ps]
        if ps[-1]>hi and len(cl)>1:
            st=(hi-lo)/(len(cl)-1); ps=[lo+j*st for j in range(len(cl))]
        return ps
    clusters=[[k] for k in range(len(idx))]
    changed=True
    while changed:
        changed=False
        for c in range(len(clusters)-1):
            pa=pos_of(clusters[c]); pb=pos_of(clusters[c+1])
            if pb[0]-pa[-1] < MIN-1e-9:
                clusters[c]=clusters[c]+clusters[c+1]; del clusters[c+1]; changed=True; break
    for cl in clusters:
        for k,p in zip(cl,pos_of(cl)): disp[idx[k]]=(A0+p)%360
for i,b in enumerate(B):
    t=tru[i]; d=disp[i]
    o.append(line('tick',318,t,309,t))
    o.append(line('th',309,t,305,d))
    o.append(place(glyph[b['id']],*P(290,d)))
    degree_text=f"{b['degree']}°{b['minute']:02d}'"
    o.append(f'<path class="ink" d="{txt(degree_text,10.5,*P(254,d))}"/>')
    if b['retrograde']:
        rx,ry=P(226,d); o.append(f'<path class="dim" d="{translate(retro[0],rx-retro[1][0],ry-retro[1][1])}"/>')
# aspect lines: report aspects, no conjunctions
cls={'opposition':'opp','square':'hard','trine':'soft','sextile':'sext'}
L={b['id']:b['longitude'] for b in C['bodies']}; L['ascendant']=asc; L['midheaven']=mc
for a in C['aspects']:
    if a['source']!='cafe-astrology' or a['aspect']=='conjunction': continue
    o.append(line(cls[a['aspect']],170,ang(L[a['a']]),170,ang(L[a['b']])))
for lab,a in (('AC',180-5),('DC',0-5),('MC',ang(mc)+5),('IC',ang(mc)+180+5)):
    o.append(f'<path class="ink" d="{txt(lab,11,*P(331,a))}"/>')
o.append('</svg>')
open(out,'w').write('\n'.join(o)+'\n')
print('display',[(B[i]['id'],round(tru[i],2),round(disp[i],2)) for i in range(n)])
