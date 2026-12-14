#!/bin/sh
# Rebuild src/_data/plants.json from the sources in data/raw/.
# Run from the repo root: sh data/build.sh
# Web lookups are cached in data/raw/cache/, so after the first run this is offline
# and takes a few seconds. Intermediate files and review copies go to data/build/.
set -e
cd "$(dirname "$0")/.."
mkdir -p data/build

# NAEB pages are git-ignored; download them only if they're missing (~8 min).
[ -d data/raw/naeb/detail ] || sh data/scripts/naeb_fetch.sh

python3 -I data/scripts/inat_photos.py data/raw/inat-observations.csv data/raw/cache data/build/inat_photos.json
python3 -I data/scripts/inat_flatten.py data/raw/inat-observations.csv data/build/inat_photos.json \
    data/build/inat_species.json data/extra_species.json
python3 -I data/scripts/naeb_flatten.py data/raw/naeb/detail data/build/naeb_species.json
python3 -I data/scripts/naeb_resolve.py data/build/naeb_species.json data/build/naeb_resolved.json data/raw/cache
python3 -I data/scripts/traits.py data/build/inat_species.json data/raw/inat-observations.csv \
    data/raw/usda/plantlst.txt data/raw/calipc/inventory.html data/raw/cache data/build/traits.json
python3 -I data/scripts/calscape.py data/raw/calscape/calscape-native-2026-12-13.csv \
    data/build/inat_species.json data/build/traits.json data/build/calscape.json
python3 -I data/scripts/join.py data/build/inat_species.json data/build/naeb_resolved.json \
    data/build/traits.json data/garden.csv data/build src/_data/plants.json data/build/calscape.json \
    data/common_names.csv
