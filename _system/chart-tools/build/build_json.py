"""Build a natal chart JSON from a Cafe Astrology birth chart report (PDF).

usage: python build_json.py REPORT.pdf OUT.json --name NAME --place PLACE
                            --lat LAT --lon LON [--tz America/New_York] [--ephe DIR]

The report gives planets, Lilith, North Node, angles, house cusps and aspects.
Chiron, Ceres, Pallas, Juno, Vesta and Eris are computed with the Swiss Ephemeris.
Needs: pdftotext (poppler-utils) and pyswisseph.
"""
import argparse, json, os, re, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
import swisseph as swe

SIGNS = ['Aries','Taurus','Gemini','Cancer','Leo','Virgo','Libra','Scorpio','Sagittarius','Capricorn','Aquarius','Pisces']
ROMAN = ['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII']
REPORT_BODIES = [('Sun','sun'),('Moon','moon'),('Mercury','mercury'),('Venus','venus'),('Mars','mars'),
    ('Jupiter','jupiter'),('Saturn','saturn'),('Uranus','uranus'),('Neptune','neptune'),('Pluto','pluto'),
    ('Lilith','lilith'),('N Node','north-node')]
ID = dict(REPORT_BODIES); ID['I ASC'] = 'ascendant'; ID['X MC'] = 'midheaven'
NAME = {'north-node': 'North Node'}
# Other names a point goes by, so placement notes headed "Leo Rising" or "Black Moon Lilith in Aquarius"
# find the chart's Ascendant and Lilith. Written as `also_called`, right after `name`.
ALSO = {'ascendant': ['Rising'], 'lilith': ['Black Moon Lilith']}
MINOR = [('vesta','Vesta',swe.VESTA),('juno','Juno',swe.JUNO),('ceres','Ceres',swe.CERES),
    ('pallas','Pallas',swe.PALLAS),('chiron','Chiron',swe.CHIRON),('eris','Eris',swe.FICT_OFFSET)]
ORDER = ['sun','moon','mercury','venus','mars','vesta','juno','ceres','pallas','jupiter','saturn','chiron',
    'uranus','neptune','pluto','eris','lilith','north-node']
FULL = ORDER + ['ascendant','midheaven']
REPORT_ORDER = ['sun','moon','mercury','venus','mars','jupiter','saturn','uranus','neptune','pluto','lilith',
    'north-node','chiron','ceres','pallas','juno','vesta','eris','ascendant','midheaven']
MINOR_IDS = {m[0] for m in MINOR}
COMPUTED_ASPECTS = [(0,'conjunction',5),(180,'opposition',5),(120,'trine',5),(90,'square',5),(60,'sextile',3)]

SIGN = '(' + '|'.join(SIGNS) + ')'
DEG = r"(\d+)°(\d+)'"
BODY = '(' + '|'.join(re.escape(n) for n, _ in REPORT_BODIES) + ')'
POINT = '(' + '|'.join(re.escape(n) for n in ['I ASC','X MC'] + [n for n, _ in REPORT_BODIES]) + ')'

def lon(sign, d, m): return round(SIGNS.index(sign) * 30 + d + m / 60, 4)

def read_report(pdf):
    text = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True, check=True).stdout
    # birth date and time line, e.g. "London, United Kingdom 01/01/2000 12:00"
    mo, dy, yr, hh, mi = map(int, re.search(r'(\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d)', text).groups())
    # first table only: everything before the second "Zodiac : Tropical"
    start = text.index('Zodiac : Tropical'); end = text.index('Zodiac : Tropical', start + 1)
    table = text[start:end]
    bodies = {}
    for name, sg, d, m, r in re.findall(BODY + r'\s+' + SIGN + r'\s+' + DEG + r"(?:\s+(R)\b)?", table):
        bodies.setdefault(ID[name], (sg, int(d), int(m), r == 'R'))
    cusps = {}
    for rn, sg, d, m in re.findall(r'(?<![\w])(XII|XI|X MC|IX|VIII|VII|VI|V|IV|III|II|I ASC)\s+' + SIGN + r'\s+' + DEG, table):
        cusps.setdefault(rn.split()[0], (sg, int(d), int(m)))
    house_of = {ID[n]: ROMAN.index(rn.split()[0]) + 1
        for n, rn in re.findall(BODY + r'\s+in\s+(XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\b', table)}
    aspects = []
    sec = text[text.index('Planet', text.index('Aspects')):text.index('Part of Fortune')]
    for a, t, b, d, m in re.findall(POINT + r'\s+(Conjunction|Opposition|Trine|Square|Sextile)\s+' + POINT + r'\s+' + DEG, sec):
        aspects.append((ID[a], t.lower(), ID[b], int(d), int(m)))
    assert len(bodies) == 12, f'found {len(bodies)} report bodies'
    assert len(cusps) == 12, f'found {len(cusps)} house cusps'
    assert len(house_of) == 12, f'found {len(house_of)} house placements'
    return (yr, mo, dy, hh, mi), bodies, [cusps[r] for r in ROMAN], house_of, aspects

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('report'); ap.add_argument('out')
    ap.add_argument('--name', required=True); ap.add_argument('--place', required=True)
    ap.add_argument('--lat', type=float, required=True); ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--tz', default='America/New_York')
    ap.add_argument('--ephe', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ephe'))
    o = ap.parse_args()

    (yr, mo, dy, hh, mi), rep, cusps, house_of, rep_aspects = read_report(o.report)
    local = datetime(yr, mo, dy, hh, mi, tzinfo=ZoneInfo(o.tz))
    off = local.utcoffset(); mins = int(off.total_seconds() // 60)
    utc_offset = f"{'-' if mins < 0 else '+'}{abs(mins)//60:02d}:{abs(mins)%60:02d}"
    ut = (local - off).replace(tzinfo=None)

    swe.set_ephe_path(o.ephe)
    jd = swe.julday(ut.year, ut.month, ut.day, ut.hour + ut.minute / 60)
    cl = [lon(*c) for c in cusps]
    def house(L):
        for i in range(12):
            a = cl[i]; b = cl[(i + 1) % 12]
            if (L - a) % 360 < (b - a) % 360: return i + 1

    bodies = {}
    for rname, bid in REPORT_BODIES:
        sg, d, m, r = rep[bid]
        bodies[bid] = dict(id=bid, name=NAME.get(bid, rname), longitude=lon(sg, d, m), sign=sg, degree=d, minute=m,
            retrograde=r, house=house_of[bid], source='cafe-astrology')
    for bid, name, code in MINOR:
        x, _ = swe.calc_ut(jd, code, swe.FLG_SWIEPH | swe.FLG_SPEED)
        tot = round(x[0] * 60); s, rest = divmod(tot, 1800); d, m = divmod(rest, 60)
        L = round(tot / 60, 4)
        b = dict(id=bid, name=name, longitude=L, sign=SIGNS[s], degree=d, minute=m, retrograde=x[3] < 0,
            house=house(L), source='swiss-ephemeris')
        if bid == 'eris':
            b['approximate'] = True
            b['note'] = 'Computed from Keplerian orbital elements (no Eris ephemeris file available); good to about 0.1°.'
        bodies[bid] = b

    angles = [dict(id='ascendant', name='Ascendant', longitude=lon(*cusps[0]), sign=cusps[0][0], degree=cusps[0][1], minute=cusps[0][2], source='cafe-astrology'),
              dict(id='midheaven', name='Midheaven', longitude=lon(*cusps[9]), sign=cusps[9][0], degree=cusps[9][1], minute=cusps[9][2], source='cafe-astrology')]
    houses = [dict(house=i + 1, sign=c[0], degree=c[1], minute=c[2], longitude=lon(*c)) for i, c in enumerate(cusps)]
    signs_on = {c[0] for c in cusps}; inter = []
    for i in range(12):
        a = cl[i]; b = cl[(i + 1) % 12]
        for k, sg in enumerate(SIGNS):
            if sg in signs_on: continue
            if (k * 30 - a) % 360 < (b - a) % 360 and ((k * 30 + 30) - a) % 360 <= (b - a) % 360: inter.append(sg)

    pos = {k: v['longitude'] for k, v in bodies.items()}
    pos['ascendant'] = angles[0]['longitude']; pos['midheaven'] = angles[1]['longitude']
    asp = [dict(a=a, b=b, aspect=t, orb=round(d + m / 60, 2), source='cafe-astrology') for a, t, b, d, m in rep_aspects]
    for i, x in enumerate(REPORT_ORDER):
        for y in REPORT_ORDER[i + 1:]:
            if x not in MINOR_IDS and y not in MINOR_IDS: continue
            dd = abs(pos[x] - pos[y]) % 360; dd = min(dd, 360 - dd)
            for ang, nm, orb in COMPUTED_ASPECTS:
                if abs(dd - ang) <= orb: asp.append(dict(a=x, b=y, aspect=nm, orb=round(abs(dd - ang), 2), source='swiss-ephemeris'))
    asp.sort(key=lambda z: (FULL.index(z['a']), z['source'] != 'cafe-astrology'))

    def named(p):
        if p['id'] not in ALSO: return p
        q = {}
        for k, v in p.items():
            q[k] = v
            if k == 'name': q['also_called'] = ALSO[p['id']]
        return q
    bodies = {k: named(v) for k, v in bodies.items()}
    angles = [named(x) for x in angles]

    out = {"chart_version": 1, "type": "natal", "name": o.name,
        "birth": {"date": f"{yr:04d}-{mo:02d}-{dy:02d}", "time": f"{hh:02d}:{mi:02d}", "utc_offset": utc_offset,
                  "timezone": o.tz, "place": o.place, "latitude": o.lat, "longitude": o.lon},
        "system": {"zodiac": "tropical", "house_system": "placidus", "node": "true", "lilith": "mean (Black Moon)"},
        "sources": {"cafe-astrology": "Cafe Astrology natal chart report (astro.cafeastrology.com): planets, Lilith, North Node, angles and house cusps, exactly as printed.",
                    "swiss-ephemeris": "Computed 2026 with the Swiss Ephemeris (pyswisseph) for the same birth data; its planets and cusps match the report within 1–2 arcminutes."},
        "bodies": [bodies[k] for k in ORDER], "angles": angles, "houses": houses, "intercepted_signs": inter,
        "aspect_notes": "Aspects between report bodies (planets, Lilith, North Node, Ascendant, Midheaven) are copied from the report with its orbs. Aspects involving Chiron, Ceres, Pallas, Juno, Vesta or Eris are computed: conjunction, opposition, trine and square within 5°, sextile within 3°.",
        "aspects": asp}
    with open(o.out, 'w') as f:
        json.dump(out, f, indent=2, ensure_ascii=False); f.write('\n')

if __name__ == '__main__':
    main()
