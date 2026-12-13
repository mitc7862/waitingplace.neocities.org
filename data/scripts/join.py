"""Join flattened iNat species with resolved NAEB Cahuilla uses.

Usage: python3 -I join.py <inat_species.json> <naeb_resolved.json> <traits.json> \
           <garden.csv> <outdir> <plants.json> <calscape.json>
Writes <plants.json> (for Eleventy), and plants.csv + naeb_unmatched.json in <outdir>.
"""
import csv, json, os, sys
from collections import defaultdict

inat = json.load(open(sys.argv[1], encoding="utf-8"))
naeb = json.load(open(sys.argv[2], encoding="utf-8"))
traits = json.load(open(sys.argv[3], encoding="utf-8"))
garden = {r["scientific_name"]: r for r in csv.DictReader(open(sys.argv[4], encoding="utf-8"))}
outdir, plants_json = sys.argv[5], sys.argv[6]
calscape = json.load(open(sys.argv[7], encoding="utf-8"))  # null for species not in Calscape
CATS = ["drug", "dye", "fiber", "food", "other"]


def species_of(name):
    p = name.split()
    return " ".join(p[:3]) if len(p) > 2 and p[1] == "×" else " ".join(p[:2])


# Hand-checked overrides: NAEB name -> iNat species. See data/README.md.
MANUAL = {
    # NAEB follows USDA's old lumping of S. mexicana into S. nigra ssp.
    # canadensis; iNat maps that to the eastern elderberry. The Cahuilla
    # plant is the local blue elderberry.
    "Sambucus nigra ssp. canadensis (L.) R. Bolli": "Sambucus cerulea",
}

by_species = defaultdict(list)
by_genus = defaultdict(list)
genus_only, unresolved, manual_used = [], [], set()
for r in naeb:
    t = r["inat_taxon"]
    if r["naeb_scientific_name"] in MANUAL:
        r["manual_match"] = MANUAL[r["naeb_scientific_name"]]
        by_species[r["manual_match"]].append(r); continue
    if r["rank"] == "genus":
        genus_only.append(r); by_genus[r["canonical_name"]].append(r); continue
    if not t:
        unresolved.append(r); continue
    by_species[species_of(t["inat_name"])].append(r)


def merge(recs):
    uses = {c: [] for c in CATS}
    common, notes, src_names = [], [], []
    for r in recs:
        src_names.append(r["naeb_scientific_name"])
        for c in CATS:
            uses[c] += [s for s in r["uses"][c] if s not in uses[c]]
        common += [c for c in r["common_names"] if c not in common]
        notes += [n for n in r["notes"] if n not in notes]
    return {"naeb_common_names": common,
            "use_categories": [c for c in CATS if uses[c]],
            "uses": uses, "notes": notes, "naeb_names": src_names}

inat_names = {p["scientific_name"] for p in inat}
plants = []
for p in inat:
    recs = by_species.get(p["scientific_name"], [])
    cah = None
    if recs:
        cah = merge(recs)
        cah["cahuilla_name"] = None  # NAEB does not record native-language names
        cah["name_changed"] = any(species_of(r["canonical_name"]) != p["scientific_name"]
                                  for r in recs)
        cah["manual_match"] = any("manual_match" in r for r in recs)
    g = by_genus.get(p["scientific_name"].split()[0])
    # Genus-level uses: NAEB records "Genus sp." -- not specific to this species.
    cah_genus = merge(g) if g else None
    n = p["scientific_name"]
    t, gd = traits[n], garden.get(n, {})
    plants.append({
        "scientific_name": n, "common_name": p["common_name"],
        "plant_category": t["plant_category"],
        "duration": t["duration"],
        "native_status": t["native_status"],
        "calipc_rating": t["sources"]["calipc_rating"],
        # false = not identified in the garden (yet)
        "in_garden": gd.get("in_garden") == "true",
        "origin": [o.strip() for o in gd.get("origin", "").split(";") if o.strip()],
        **{k: v for k, v in p.items() if k not in ("scientific_name", "common_name")},
        "cahuilla": cah, "cahuilla_genus_level": cah_genus,
        "calscape": calscape.get(n),
        "trait_sources": t["sources"],
    })

json.dump(plants, open(plants_json, "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

with open(os.path.join(outdir, "plants.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["scientific_name", "common_name", "plant_category", "duration", "native_status",
                "calipc_rating", "in_garden", "origin",
                "description", "image_url", "image_license", "image_credit", "image_source",
                "observation_url", "naeb_common_names", "cahuilla_name", "use_categories"]
               + [f"{c}_uses" for c in CATS] + ["naeb_names", "genus_level_use_categories",
                                                 "genus_level_uses", "genus_level_naeb_name"]
               + ["calscape_url", "flower_colors", "flowering_season", "height_in_min", "height_in_max",
                  "pollinators_supported", "attracts_wildlife", "communities", "sun", "water",
                  "soil_drainage", "summer_irrigation", "ease_of_care", "rarity"])
    def calscape_cells(k):
        if not k:
            return [""] * 14
        j = lambda key: "; ".join(k[key])
        h = k["height_in"] or {}
        return [k["calscape_url"], j("flower_colors"), j("flowering_season"),
                h.get("min", ""), h.get("max", ""), k["pollinators_supported"],
                j("attracts_wildlife"), j("communities"), j("sun"), j("water"),
                j("soil_drainage"), j("summer_irrigation"), k["ease_of_care"] or "", k["rarity"] or ""]

    for p in plants:
        c = p["cahuilla"] or {}
        img = p["image"] or {}
        u = c.get("uses", {})
        g = p["cahuilla_genus_level"] or {}
        w.writerow([p["scientific_name"], p["common_name"], p["plant_category"], p["duration"],
                    p["native_status"], p["calipc_rating"] or "",
                    "true" if p["in_garden"] else "false", "; ".join(p["origin"]),
                    p["description"], img.get("url", ""), img.get("license", ""),
                    img.get("credit", ""), img.get("source", ""), p["observation_url"],
                    "; ".join(c.get("naeb_common_names", [])), c.get("cahuilla_name") or "",
                    "; ".join(c.get("use_categories", []))]
                   + ["; ".join(u.get(k, [])) for k in CATS]
                   + ["; ".join(c.get("naeb_names", [])),
                      "; ".join(g.get("use_categories", [])),
                      "; ".join(f"{k}: {s}" for k in CATS for s in g.get("uses", {}).get(k, [])),
                      "; ".join(g.get("naeb_names", []))]
                   + calscape_cells(p["calscape"]))

unmatched = [r for sp, rs in by_species.items() if sp not in inat_names for r in rs] + unresolved
inat_genera = {p["scientific_name"].split()[0] for p in inat}
unmatched += [r for r in genus_only if r["canonical_name"] not in inat_genera]
json.dump(unmatched, open(os.path.join(outdir, "naeb_unmatched.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

m = [p for p in plants if p["cahuilla"]]
g = [p for p in plants if p["cahuilla_genus_level"]]
print(f"iNat species: {len(plants)}; with species-level Cahuilla uses: {len(m)} "
      f"({sum(p['cahuilla']['name_changed'] for p in m)} via renamed taxa, "
      f"{sum(p['cahuilla']['manual_match'] for p in m)} manual)")
print(f"with genus-level uses: {len(g)} ({sum(1 for p in g if not p['cahuilla'])} of them have no species-level uses); "
      f"any Cahuilla uses: {sum(1 for p in plants if p['cahuilla'] or p['cahuilla_genus_level'])}")
print(f"with Calscape data: {sum(1 for p in plants if p['calscape'])}; "
      f"in garden with Calscape data: {sum(1 for p in plants if p['calscape'] and p['in_garden'])}")
print(f"NAEB records not matched to an observed species/genus: {len(unmatched)} "
      f"(unresolved in iNat taxonomy: {len(unresolved)})")
