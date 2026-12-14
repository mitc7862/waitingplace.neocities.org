"""Look up plant category, duration and native/invasive status for each species.

Usage (from repo root):
  python3 -I data/scripts/traits.py data/build/inat_species.json data/raw/inat-observations.csv \
      data/raw/usda/plantlst.txt data/raw/calipc/inventory.html data/raw/cache data/build/traits.json

Sources:
  USDA PLANTS  growth habit, duration, native status (lower 48)
  iNaturalist  establishment means in California (place 14), and synonyms used
               to find the USDA / Cal-IPC entry when names differ
  Cal-IPC      California Invasive Plant Inventory rating
Every web response is cached in the cache dir, so re-runs are offline.
"""
import csv, hashlib, html, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import usda_names

inat_json, obs_csv, plantlst, calipc_html, cache, out = sys.argv[1:7]
os.makedirs(cache, exist_ok=True)
UA = {"User-Agent": "plant-index-data-cleanup/1.0"}


def get_json(url, key):
    path = os.path.join(cache, re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    for attempt in range(4):
        try:
            data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40))
            break
        except Exception:
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(url)
    json.dump(data, open(path, "w", encoding="utf-8"))
    time.sleep(1.1)  # stay under 60 requests/minute
    return data


def strip_ranks(n):
    return " ".join(w for w in n.split() if w not in ("subsp.", "var.", "ssp."))


plants = json.load(open(inat_json, encoding="utf-8"))

# --- iNat taxon ids (species level) -------------------------------------
ids = {}
for r in csv.DictReader(open(obs_csv, encoding="utf-8")):
    ids.setdefault(r["scientific_name"], int(r["taxon_id"]))
for p in plants:
    n = p["scientific_name"]
    if n not in ids:  # only infraspecific taxa were observed
        res = get_json("https://api.inaturalist.org/v1/taxa?" + urllib.parse.urlencode(
            {"q": n, "per_page": 5}), "inat_q_" + n)["results"]
        ids[n] = next(t["id"] for t in res if t["name"] == n)

# --- iNat details: synonyms + California establishment --------------------
inat = {}
names = [p["scientific_name"] for p in plants]
for i in range(0, len(names), 30):
    chunk = names[i:i + 30]
    q = ",".join(str(ids[n]) for n in chunk)
    # cache key from the ids themselves, so adding a species doesn't reuse a stale batch
    key = "inat_taxa_" + hashlib.sha1(q.encode()).hexdigest()[:16]
    res = get_json(f"https://api.inaturalist.org/v1/taxa/{q}?preferred_place_id=14&all_names=true",
                   key)["results"]
    by_id = {t["id"]: t for t in res}
    for n in chunk:
        t = by_id[ids[n]]
        syn = [x["name"] for x in t.get("names", []) if x["lexicon"] == "scientific-names"
               and x["name"] != n]
        em = (t.get("establishment_means") or {})
        place = (em.get("place") or {}).get("name")
        inat[n] = {"id": t["id"], "synonyms": syn,
                   "ca_establishment": em.get("establishment_means") if place == "California" else None}

# --- USDA ----------------------------------------------------------------
idx = usda_names.load(plantlst)
idx_bare = {strip_ranks(k): v for k, v in idx.items()}
family = {}
for r in csv.DictReader(open(plantlst, encoding="utf-8", errors="replace")):
    if not r["Synonym Symbol"]:
        family[r["Symbol"]] = r["Family"]


def usda_lookup(n):
    for cand, via in [(n, "name")] + [(s, "synonym") for s in inat[n]["synonyms"]]:
        hit = idx.get(cand) or idx_bare.get(strip_ranks(cand))
        if hit:
            return hit, (via if cand == n else f"iNat synonym {cand}")
    return None, None


# --- Cal-IPC ---------------------------------------------------------------
cal = {}
page = open(calipc_html, encoding="utf-8").read()
for row in re.findall(r"<tr data-watch.*?</tr>", page, re.S):
    latin = re.search(r'<span class="latin">(.*?)</span>', row, re.S)
    score = re.search(r'<span class="score">(.*?)</span>', row, re.S)
    if latin and score:
        nm = html.unescape(re.sub(r"<[^>]+>", "", latin.group(1))).strip()
        cal[strip_ranks(nm.replace("ssp.", "subsp."))] = html.unescape(score.group(1)).strip()


def calipc_lookup(n, usda_name):
    for cand in [n, usda_name or ""] + inat[n]["synonyms"]:
        c = strip_ranks(cand)
        if c in cal:
            return cal[c], cand
    # inventory sometimes lists only a subspecies or a genus-level group
    for k, v in cal.items():
        if k.startswith(n + " "):
            return v, k
    return None, None


# --- Derive the three fields ---------------------------------------------
SUCCULENT_GENERA = {"Agave", "Yucca", "Hesperoyucca", "Nolina", "Dudleya", "Crassula", "Sedum"}
HABIT = {"Tree": "tree", "Shrub": "shrub", "Subshrub": "subshrub", "Forb/herb": "herb",
         "Graminoid": "grass", "Vine": "vine", "Lichenous": "lichen", "Nonvascular": "nonvascular"}
ORDER = ["tree", "shrub", "subshrub", "vine", "herb", "grass"]

# Filled by hand where the sources have no data. Each says why.
MANUAL_TRAITS = {
    "Hypertelis umbellata": ("herb", "annual", None,
        "USDA files it under Mollugo cerviana (MOCE): introduced annual forb"),
    "Neltuma chilensis": ("tree", "perennial", None,
        "USDA lists it (as Prosopis chilensis, PRCH2) with no traits; South American tree"),
    "Opuntia azurea": ("cactus", "perennial", "non-native",
        "not in USDA; Chihuahuan Desert species, not native to California (cultivated here)"),
    "Searsia lancea": ("tree", "perennial", None,
        "USDA lists it as 'excluded' with no traits; South African tree"),
    "Washingtonia × filibusta": ("tree", "perennial", "non-native",
        "not in USDA; garden hybrid of W. filifera × W. robusta (both palms are trees)"),
}

result = {}
for p in plants:
    n = p["scientific_name"]
    hit, via = usda_lookup(n)
    prof = get_json(f"https://plantsservices.sc.egov.usda.gov/api/PlantProfile?symbol={hit[0]}",
                    "usda_" + hit[0]) if hit else {}
    fam = family.get(hit[0]) if hit else None
    habits = sorted({HABIT.get(h, h.lower()) for h in prof.get("GrowthHabits") or []},
                    key=lambda h: ORDER.index(h) if h in ORDER else 99)
    durations = [d.lower() for d in prof.get("Durations") or []]
    l48 = next((s["Type"].lower() for s in prof.get("NativeStatuses") or []
                if s["Region"] == "L48"), None)

    genus = n.split()[0]
    if fam == "Cactaceae":
        category = "cactus"
    elif genus in SUCCULENT_GENERA:
        category = "succulent"
    else:
        category = " / ".join(habits) or None

    ca = inat[n]["ca_establishment"]  # native / endemic / introduced / None
    rating, cal_name = calipc_lookup(n, hit[2] if hit else None)
    if rating and rating != "Watch":
        status = "invasive"
    elif ca in ("native", "endemic"):
        status = "native"
    elif ca == "introduced":
        status = "non-native"
    elif l48:  # fall back to USDA when iNat has no California record
        status = "native" if l48.startswith("native") else "non-native"
    else:
        status = None
    usda_native = None if l48 is None else l48.startswith("native")
    conflict = (ca is not None and usda_native is not None and
                (ca in ("native", "endemic")) != usda_native)

    duration = " / ".join(durations) or None
    manual = MANUAL_TRAITS.get(n)
    if manual:
        category = category or manual[0]
        duration = duration or manual[1]
        status = status or manual[2]

    result[n] = {
        "plant_category": category,
        "duration": duration,
        "native_status": status,
        # used by calscape.py to match older names; not copied into plants.json
        "inat_synonyms": inat[n]["synonyms"],
        "sources": {
            "manual_note": manual[3] if manual else None,
            "usda_symbol": hit[0] if hit else None,
            "usda_name": hit[2] if hit else None,
            "usda_matched_via": via,
            "usda_family": fam,
            "usda_growth_habits": prof.get("GrowthHabits"),
            "usda_durations": prof.get("Durations"),
            "usda_l48_status": l48,
            "inat_ca_establishment": ca,
            "calipc_rating": rating,
            "calipc_name": cal_name,
            "status_conflict": conflict,
        },
    }

json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
from collections import Counter
print("no USDA match:", [n for n, r in result.items() if not r["sources"]["usda_symbol"]])
print("category:", Counter(r["plant_category"] for r in result.values()).most_common())
print("duration:", Counter(r["duration"] for r in result.values()).most_common())
print("status:", Counter(r["native_status"] for r in result.values()).most_common())
print("Cal-IPC listed:", {n: r["sources"]["calipc_rating"] for n, r in result.items() if r["sources"]["calipc_rating"]})
print("iNat CA vs USDA L48 conflicts:", [(n, r["sources"]["inat_ca_establishment"], r["sources"]["usda_l48_status"])
                                         for n, r in result.items() if r["sources"]["status_conflict"]])
