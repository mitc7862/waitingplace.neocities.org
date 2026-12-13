"""Fetch every photo, with its own licence and attribution, for each observation.

Usage: python3 -I inat_photos.py <inat-observations.csv> <cache_dir> <photos.json>

The observation export's `license` column is the licence of the observation
record, not of its photos, so it can't be used to decide whether a photo may be
shown. This asks the iNat API for each observation's photos (200 per request,
cached). For species where every local photo is "all rights reserved", it also
looks up iNaturalist's default photo for the species (usually taken elsewhere).

Writes:
  {"observations": {obs_id: [photo, ...]},
   "taxon_defaults": {species: photo or null}}
where photo = {photo_id, url, license, attribution, photographer}.
`license` is upper case (CC0, CC-BY, CC-BY-NC, PD, ...) or null for all rights
reserved.
"""
import csv, json, os, re, sys, time, urllib.parse, urllib.request
from collections import defaultdict

obs_csv, cache, out = sys.argv[1:4]
os.makedirs(cache, exist_ok=True)
rows = list(csv.DictReader(open(obs_csv, encoding="utf-8")))
ids = sorted({int(r["id"]) for r in rows})
last = [0.0]


def get_json(url, key, trim=None):
    """Fetch url, caching the response (or trim(response)) under key."""
    path = os.path.join(cache, re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    wait = 1.1 - (time.time() - last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": "plant-index-builder"})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    last[0] = time.time()
    if trim:
        data = trim(data)
    json.dump(data, open(path, "w", encoding="utf-8"))
    return data


def trim_observations(data):
    """Full observation records are ~300 KB per request; keep only what's used."""
    return {"results": [{
        "id": o["id"],
        "user": {k: o["user"].get(k) for k in ("login", "name")},
        "photos": [{k: ph.get(k) for k in ("id", "url", "license_code", "attribution")}
                   for ph in o.get("photos", [])],
    } for o in data["results"]]}


def species_key(name):
    """Same rule as inat_flatten.py: binomial, hybrids (×) kept, genus-only None."""
    p = name.split()
    if len(p) == 1:
        return None
    return " ".join(p[:3]) if p[1] == "×" else " ".join(p[:2])


def photo(ph, photographer):
    return {
        "photo_id": ph["id"],
        "url": ph["url"].replace("/square.", "/medium."),
        "license": (ph.get("license_code") or "").upper() or None,
        "attribution": ph.get("attribution"),
        "photographer": photographer,
    }


observations = {}
for i in range(0, len(ids), 200):
    chunk = ids[i:i + 200]
    data = get_json("https://api.inaturalist.org/v1/observations?per_page=200&id="
                    + ",".join(map(str, chunk)),
                    f"inat_obs_photos_{chunk[0]}_{chunk[-1]}_{len(chunk)}", trim_observations)
    for o in data["results"]:
        # photos on an observation are uploaded by the observer
        who = o["user"].get("name") or o["user"]["login"]
        observations[str(o["id"])] = [photo(ph, who) for ph in o.get("photos", [])]

# Species with no licensed photo in any local observation -> iNat default photo.
by_species = defaultdict(list)
for r in rows:
    k = species_key(r["scientific_name"])
    if k:
        by_species[k].append(r["id"])
taxon_defaults = {}
for sp, obs in sorted(by_species.items()):
    if any(p["license"] for o in obs for p in observations.get(o, [])):
        continue
    res = get_json("https://api.inaturalist.org/v1/taxa?per_page=5&q=" + urllib.parse.quote(sp),
                   "inat_q_" + sp)["results"]
    t = next((t for t in res if t["name"] == sp), None)
    dp = (t or {}).get("default_photo")
    taxon_defaults[sp] = dict(photo(dp, dp.get("attribution_name")), taxon_id=t["id"]) if dp else None

json.dump({"observations": observations, "taxon_defaults": taxon_defaults},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
missing = [i for i in ids if str(i) not in observations]
print(f"observations: {len(ids)}; returned by API: {len(observations)}; missing (deleted/private): {len(missing)}")
from collections import Counter
print("photo licences:", Counter(p["license"] for ps in observations.values() for p in ps).most_common())
ok = sorted(s for s, p in taxon_defaults.items() if p and p["license"])
print(f"species with no licensed local photo: {len(taxon_defaults)}; licensed default photo: {len(ok)}; "
      f"none: {sorted(s for s in taxon_defaults if s not in ok)}")
