#!/bin/sh
# Download the NAEB Cahuilla uses list and every use detail page.
# Usage: sh data/scripts/naeb_fetch.sh   (from the repo root; ~8 minutes)
set -e
D=data/raw/naeb
mkdir -p "$D/detail"
curl -sSL -A "Mozilla/5.0" -o "$D/tribe-24.html" "http://naeb.brit.org/uses/tribes/24/"
for id in $(grep -o '/uses/[0-9]*/' "$D/tribe-24.html" | grep -o '[0-9]*' | sort -un); do
  f="$D/detail/$id.html"
  [ -s "$f" ] && continue
  curl -sSL -A "Mozilla/5.0" --max-time 30 -o "$f" "http://naeb.brit.org/uses/$id/"
  sleep 0.6  # be polite to the server
done
ls "$D/detail" | wc -l
