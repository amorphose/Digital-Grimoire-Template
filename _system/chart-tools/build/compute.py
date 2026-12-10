"""Print Swiss Ephemeris positions for a birth time, to check a report's numbers.

usage: python compute.py 2000-01-01 12:00 51.5074 -0.1278 [--tz Europe/London] [--ephe DIR]
"""
import argparse, os
from datetime import datetime
from zoneinfo import ZoneInfo
import swisseph as swe

SIGNS = ['Ari','Tau','Gem','Can','Leo','Vir','Lib','Sco','Sag','Cap','Aqu','Pis']
BODIES = {'sun':0,'moon':1,'mercury':2,'venus':3,'mars':4,'jupiter':5,'saturn':6,'uranus':7,'neptune':8,'pluto':9,
    'chiron':swe.CHIRON,'ceres':swe.CERES,'pallas':swe.PALLAS,'juno':swe.JUNO,'vesta':swe.VESTA,'eris':swe.FICT_OFFSET,
    'lilith':swe.MEAN_APOG,'north-node':swe.TRUE_NODE}

def fmt(l):
    tot = round(l * 60); s, rest = divmod(tot, 1800); d, m = divmod(rest, 60)
    return f"{d}°{m:02d}' {SIGNS[s % 12]}"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('date'); ap.add_argument('time'); ap.add_argument('lat', type=float); ap.add_argument('lon', type=float)
ap.add_argument('--tz', default='America/New_York')
ap.add_argument('--ephe', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ephe'))
o = ap.parse_args()
local = datetime.fromisoformat(f'{o.date}T{o.time}').replace(tzinfo=ZoneInfo(o.tz))
ut = (local - local.utcoffset()).replace(tzinfo=None)
swe.set_ephe_path(o.ephe)
jd = swe.julday(ut.year, ut.month, ut.day, ut.hour + ut.minute / 60)
for k, b in BODIES.items():
    r, _ = swe.calc_ut(jd, b, swe.FLG_SWIEPH | swe.FLG_SPEED)
    print(f"{k:11} {fmt(r[0]):14} {'R' if r[3] < 0 else ''}")
cusps, ascmc = swe.houses(jd, o.lat, o.lon, b'P')
print('ASC', fmt(ascmc[0]), ' MC', fmt(ascmc[1]))
for i, c in enumerate(cusps, 1): print(f'house {i:2}', fmt(c))
