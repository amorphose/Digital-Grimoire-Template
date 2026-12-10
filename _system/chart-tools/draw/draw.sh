#!/bin/sh
# Draw a chart's wheel and aspect grid SVGs from its JSON, in the style kept in style.json.
# usage: sh draw.sh NAME-natal.json OUT_DIR     (writes NAME-chart.svg and NAME-aspect.svg)
#        sh draw.sh natal-chart.json OUT_DIR     (the main chart: writes natal-chart.svg and aspect-grid.svg)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
JSON="$1"; OUT="$2"; mkdir -p "$OUT"
NAME=$(basename "$JSON" .json)
if [ "$NAME" = "natal-chart" ]; then   # the main chart: the names astrology/charts/images/ uses
  WHEEL=natal-chart.svg; GRID=aspect-grid.svg
else
  NAME=${NAME%-natal}; WHEEL=$NAME-chart.svg; GRID=$NAME-aspect.svg
fi
python "$HERE/wheel.py" "$JSON" "$OUT/$WHEEL" > /dev/null
python "$HERE/grid.py" "$JSON" "$OUT/$GRID"
echo "wrote $OUT/$WHEEL and $OUT/$GRID"
