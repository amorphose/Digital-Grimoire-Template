import re, json, math
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

def clean(s): return re.sub(r'<metadata>.*?</metadata>','',s,flags=re.S)
def elements(s):
    """ordered list of (tag, attrs dict, raw) for path/rect/circle/line"""
    out=[]
    for m in re.finditer(r'<(path|rect|circle|line)\s([^>]*?)/?>',s):
        a=dict(re.findall(r'([\w:-]+)="([^"]*)"',m.group(2)))
        out.append((m.group(1),a,m.group(0)))
    return out

TOK=re.compile(r'[MLHVQCZSTAmlhvqcsztaZ]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?')
def translate(d,dx,dy):
    toks=TOK.findall(d); out=[]; cmd=None; i=0; idx=0
    for t in toks:
        if t.isalpha():
            if t.islower() and t not in 'z': raise ValueError('relative cmd '+t)
            cmd=t; idx=0; out.append(t); continue
        v=float(t)
        if cmd=='H': v+=dx
        elif cmd=='V': v+=dy
        else: v+= dx if idx%2==0 else dy
        idx+=1
        out.append(repr(round(v,6)).rstrip('0').rstrip('.') if False else f"{v:.4f}".rstrip('0').rstrip('.'))
    # join: numbers separated by space, commands attached
    s=''; prev_num=False
    for t in out:
        isnum=not t.isalpha()
        if isnum and prev_num: s+=' '
        s+=t; prev_num=isnum
    return s

class Font:
    def __init__(self,path):
        self.f=TTFont(path); self.gs=self.f.getGlyphSet(); self.cmap=self.f.getBestCmap(); self.upm=self.f['head'].unitsPerEm
    def layout(self,text):
        x=0; items=[]
        for ch in text:
            g=self.cmap[ord(ch)]; items.append((g,x)); x+=self.gs[g].width
        return items,x
    def bounds(self,text):
        items,adv=self.layout(text); bb=None
        for g,x in items:
            bp=BoundsPen(self.gs); self.gs[g].draw(bp)
            if bp.bounds:
                a,b,c,d=bp.bounds; a+=x;c+=x
                bb=(a,b,c,d) if bb is None else (min(bb[0],a),min(bb[1],b),max(bb[2],c),max(bb[3],d))
        return bb,adv
    def path(self,text,size,cx=None,cy=None,anchor='bbox',x=None,baseline=None):
        """anchor='bbox': center bbox at (cx,cy). anchor='middle': advance-centered at x, baseline y."""
        sc=size/self.upm
        bb,adv=self.bounds(text)
        if anchor=='bbox':
            ox=cx-(bb[0]+bb[2])/2*sc; oy=cy+(bb[1]+bb[3])/2*sc
        elif anchor=='middle':
            ox=x-adv*sc/2; oy=baseline
        elif anchor=='start':
            ox=x; oy=baseline
        sp=SVGPathPen(self.gs, ntos=lambda v: f"{v:.4f}".rstrip('0').rstrip('.'))
        items,_=self.layout(text)
        for g,gx in items:
            tp=TransformPen(sp,(sc,0,0,-sc,ox+gx*sc,oy))
            self.gs[g].draw(tp)
        return sp.getCommands()
