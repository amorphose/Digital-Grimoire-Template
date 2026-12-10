# Chart tools

Two separate jobs that meet at the chart JSON: `build/` turns a Cafe Astrology birth chart report into a chart JSON, and `draw/` turns a chart JSON into the wheel and aspect-grid images. Not part of the grimoire's content. Run the commands below from the top folder of the repo.

## build/: report to JSON

```
python _system/chart-tools/build/build_json.py REPORT.pdf astrology/charts/.others/alex-natal.json --name Alex --place "London, England, United Kingdom" --lat 51.5074 --lon -0.1278 --tz Europe/London
```

Reads the planets, Lilith, North Node, angles, house cusps, retrograde marks and aspects from the report's tables. Computes Chiron, Ceres, Pallas, Juno, Vesta and Eris with the Swiss Ephemeris, and their aspects (5° majors, 3° sextiles). `--tz` defaults to `America/New_York`; the UTC offset is worked out from it. Charts go in `astrology/charts/` (the main chart) or `astrology/charts/.others/` as `<name>-natal.json` (everyone else's).

The Ascendant and Lilith also get `also_called` ("Rising", "Black Moon Lilith"), the names placement notes use for them ("Leo Rising", "Black Moon Lilith in Aquarius"), so the decoder can find each point's notes. To add another name, extend `ALSO` in build_json.py.

`compute.py` prints every position for a birth time, to double-check a report:

```
python _system/chart-tools/build/compute.py 2000-01-01 12:00 51.5074 -0.1278 --tz Europe/London
```

`build/ephe/` holds the Swiss Ephemeris files (`seas_18`, `sepl_18`, `semo_18`, from github.com/aloistr/swisseph) and `seorbel.txt`, Eris's orbital elements from JPL. Eris has no ephemeris file, so it is approximate (about 0.1°).

## draw/: JSON to images

```
sh _system/chart-tools/draw/draw.sh astrology/charts/.others/alex-natal.json out/
```

Writes `alex-chart.svg` and `alex-aspect.svg`. For the main chart, `natal-chart.json`, it writes `natal-chart.svg` and `aspect-grid.svg`, the names `astrology/charts/images/` uses, so you can point it straight at that folder. `wheel.py` and `grid.py` take their glyph shapes, colors and keys from `style.json`, so they don't depend on any chart in the repo. `lib.py` holds shared helpers. `draw.sh` runs both in order.

## Setup

- Python 3.9+ with `pip install -r _system/chart-tools/requirements.txt`
- `pdftotext` (poppler-utils), for reading the report
- DejaVu Sans at `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`, for the chart glyphs
