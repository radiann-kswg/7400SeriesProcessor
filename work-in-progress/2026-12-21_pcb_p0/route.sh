#!/bin/bash
# Freerouting で自動配線する（Linux。Java 21 と xvfb-run が要る）: route.sh <in.dsn> <out.ses> [passes]
# P0 の acc・rsel は Freerouting 1.9.0 で配線した。2.x は未配線を残したまま SES を書き出し、
# そのネットを SES から落とすことがあった（統計の incomplete_count は 0 のまま）。
JAR="${FREEROUTING_JAR:-/tmp/fr/fr-1.9.0.jar}"
xvfb-run -a java -jar "$JAR" -de "$1" -do "$2" -mp "${3:-100}" 2>&1 | grep -E "routing was|optimization was"
