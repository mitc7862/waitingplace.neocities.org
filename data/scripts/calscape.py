"""Pick Calscape (CNPS) garden data for each species.

Usage: python3 -I calscape.py <calscape.csv> <inat_species.json> <traits.json> <out.json>

The Calscape export lists California natives only, so non-native species get
null. Matching order for each of our species:
  1. a species-level Calscape row with the same name
  2. a species-level row under one of the iNat synonyms, or whose
     "Obsolete Names" column lists our name
  3. a subspecies/variety row of the same species (the typical one, e.g.
     "X y var. y", if present, otherwise the most complete), when Calscape
     has no species-level row
Writes {scientific_name: record or null}.
"""
import csv, json, re, sys

cs_csv, inat_json, traits_json, out = sys.argv[1:5]
rows = list(csv.DictReader(open(cs_csv, encoding="utf-8")))
plants = json.load(open(inat_json, encoding="utf-8"))
traits = json.load(open(traits_json, encoding="utf-8"))

RANKS = {"ssp.", "subsp.", "var.", "f."}


def norm(n):
    return re.sub(r"\s+", " ", n.replace("subsp.", "ssp.")).strip()


def binom(n):
    return " ".join(n.split()[:2])


species_rows, infra_rows, obsolete = {}, {}, {}
for r in rows:
    n = norm(r["Botanical Name"])
    parts = n.split()
    if len(parts) == 2:
        species_rows[n] = r
    elif len(parts) == 4 and parts[2] in RANKS:
        infra_rows.setdefault(binom(n), []).append(r)
    # rows like "Astragalus lentiginosus variabilis" (no rank word) are empty stubs; skipped
    for o in (r["Obsolete Names"] or "").split("|"):
        if o.strip():
            obsolete.setdefault(binom(norm(o)), r)


def blank(v):
    return (v or "").strip() in ("", "0", "0.0000", "-", "NA", "Not documented")


def filled(r):
    return sum(not blank(v) for v in r.values())


def find(n):
    if n in species_rows:
        return species_rows[n], "name"
    for s in traits[n].get("inat_synonyms", []):
        s = norm(s)
        if len(s.split()) == 2 and s in species_rows:
            return species_rows[s], f"iNat synonym {s}"
    if n in obsolete:
        return obsolete[n], "Calscape obsolete name"
    cands = infra_rows.get(n)
    if cands:
        epithet = n.split()[1]
        typical = [r for r in cands if norm(r["Botanical Name"]).split()[-1] == epithet]
        r = typical[0] if typical else max(cands, key=filled)
        return r, "subspecies/variety row"
    return None, None


# Canonical orders for multi-value fields, so "Partial Shade, Full Sun" and
# "Full Sun, Partial Shade" come out the same.
ORDER = {
    "season": ["Winter", "Spring", "Summer", "Fall"],
    "sun": ["Full Sun", "Partial Shade", "Deep Shade"],
    "water": ["Extremely Low", "Very Low", "Low", "Moderate", "High"],
    "drainage": ["Fast", "Medium", "Slow", "Standing"],
}


def split(v, order=None):
    v = (v or "").strip()
    if v.startswith("["):  # a few cells hold JSON lists, e.g. ["Upright","Rounded"]
        items = json.loads(v)
    else:
        items = [x.strip() for x in v.split(",")]
    items = list(dict.fromkeys(x for x in items if x and not blank(x)))
    if order:
        items.sort(key=lambda x: order.index(x) if x in order else len(order))
    return items


def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() else f


def record(r, via):
    hmin, hmax = num(r["Height (min)"]), num(r["Height (max)"])
    pol = num(r["Pollinators Supported"])
    ease = split(r["Ease of Care"])
    return {
        "calscape_name": r["Botanical Name"].strip(),
        "matched_via": via,
        "calscape_url": r["Plant Url"].strip() or None,
        "jepson_url": r["Jepson Link"].strip() or None,
        # e.g. ["Shrub"], ["Perennial herb", "Succulent"]; join.py uses it for plant_category
        "plant_type": split(r["Plant Type"]),
        "flower_colors": split(r["Flower Color"]),
        "flowering_season": split(r["Flowering Season"], ORDER["season"]),
        # inches; Calscape uses 0 for "unknown"
        "height_in": {"min": hmin, "max": hmax} if hmax else None,
        # Calscape's "Pollinators Supported" count, kept as given (0 included)
        "pollinators_supported": pol,
        "attracts_wildlife": split(r["Attracts Wildlife"]),
        "communities": split(r["Communities (simplified)"]),
        "sun": split(r["Sun"], ORDER["sun"]),
        "water": split(r["Water Requirement"], ORDER["water"]),
        "soil_drainage": split(r["Soil Drainage"], ORDER["drainage"]),
        "summer_irrigation": split(r["Summer Irrigation"]),
        "ease_of_care": ease[0].lower() if ease else None,
        "rarity": r["Rarity"].strip() or None,
    }


result, via_count = {}, {}
for p in plants:
    n = p["scientific_name"]
    r, via = find(n)
    result[n] = record(r, via) if r else None
    if via:
        key = via if via in ("name", "subspecies/variety row") else "synonym"
        via_count[key] = via_count.get(key, 0) + 1

json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("matched:", sum(1 for v in result.values() if v), "of", len(result), via_count)
for n, v in result.items():
    if v and v["matched_via"] != "name":
        print(f"  {n} -> {v['calscape_name']}  ({v['matched_via']})")
native_missing = [n for n, v in result.items()
                  if not v and traits[n]["native_status"] == "native"]
print(f"natives not in this Calscape export ({len(native_missing)}):", native_missing)
