"""Flatten iNaturalist observations to one record per species.

Usage: python3 -I inat_flatten.py <obs.csv> <inat_photos.json> <out.json> [extra_species.json]
inat_photos.json: every photo per observation with its own licence, plus
    iNat default photos for species with no licensed local photo (inat_photos.py).
extra_species.json: hand-added species not in the export (same fields).

The export's `license` column is the observation's licence, not the photo's,
so photo choice and licence come from inat_photos.json instead.
"""
import csv, json, sys
from collections import defaultdict

src, photos_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
extra_path = sys.argv[4] if len(sys.argv) > 4 else None
rows = list(csv.DictReader(open(src, encoding="utf-8")))
photo_data = json.load(open(photos_path, encoding="utf-8"))
photos, taxon_defaults = photo_data["observations"], photo_data["taxon_defaults"]

# Image licence preference: open licences first (usable on the site with
# attribution), blank = all rights reserved, last.
LICENSE_RANK = {"CC0": 0, "CC-BY": 1, "CC-BY-SA": 2, "CC-BY-NC": 3,
                "CC-BY-NC-SA": 4, "CC-BY-ND": 5, "CC-BY-NC-ND": 6, None: 9}

# Licence label and deed for credits. iNat's current licences are version 4.0.
LICENSES = {
    "CC0": ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    "PD": ("Public domain", "https://creativecommons.org/publicdomain/mark/1.0/"),
    "CC-BY": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "CC-BY-SA": ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    "CC-BY-ND": ("CC BY-ND 4.0", "https://creativecommons.org/licenses/by-nd/4.0/"),
    "CC-BY-NC": ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
    "CC-BY-NC-SA": ("CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"),
    "CC-BY-NC-ND": ("CC BY-NC-ND 4.0", "https://creativecommons.org/licenses/by-nc-nd/4.0/"),
}


def image_block(ph, source):
    """Everything needed to show and credit a photo; None if it may not be used."""
    if not ph or not ph["license"]:
        return None  # all rights reserved, or no photo
    label, deed = LICENSES[ph["license"]]
    return {
        "url": ph["url"],
        "photographer": ph["photographer"],
        "license": ph["license"],
        "license_label": label,
        "license_url": deed,
        "credit": f"Photo: {ph['photographer']}, {label}, via iNaturalist",
        "inat_attribution": ph["attribution"],  # iNat's own wording
        "photo_page": f"https://www.inaturalist.org/photos/{ph['photo_id']}",
        # morongo_valley_observation | inat_default_photo (taken elsewhere) | manual
        "source": source,
    }


def species_key(name):
    """Collapse subspecies/varieties to binomial; keep hybrids (×) intact."""
    p = name.split()
    if len(p) == 1:
        return None  # genus only, not a species
    if p[1] == "×":
        return " ".join(p[:3])
    return " ".join(p[:2])


def score(r):
    return (
        0 if r["description"].strip() else 1,                 # has a description
        0 if len(r["scientific_name"].split()) == 2 else 1,  # species-level ID
        -int(r["id"]),                                        # most recent
    )


def candidates(rs):
    """Every (observation, photo position, photo) for a species."""
    for r in rs:
        for i, ph in enumerate(photos.get(r["id"], [])):
            yield r, i, ph


def pick(rs):
    # most open photo licence first, then the observation ranking above,
    # then the observation's first photo (usually the observer's best)
    return min(candidates(rs), key=lambda c: (LICENSE_RANK.get(c[2]["license"], 8),
                                              score(c[0]), c[1]))


groups, dropped = defaultdict(list), []
for r in rows:
    k = species_key(r["scientific_name"])
    (groups[k].append(r) if k else dropped.append(r))

records = []
for sp, rs in sorted(groups.items()):
    best, _, photo = pick(rs)
    # Common name: prefer the species-level taxon's name, else best obs.
    species_rows = [r for r in rs if r["scientific_name"] == sp and r["common_name"]]
    common = (species_rows[0]["common_name"] if species_rows
              else next((r["common_name"] for r in sorted(rs, key=score) if r["common_name"]), ""))
    records.append({
        "scientific_name": sp,
        "common_name": common,
        "description": best["description"].strip(),
        # null when no photo may be used; replace with your own photo later
        "image": (image_block(photo, "morongo_valley_observation")
                  or image_block(taxon_defaults.get(sp), "inat_default_photo")),
        "observation_url": best["url"].replace("http://", "https://"),
        "inat_taxa": sorted({r["scientific_name"] for r in rs}),
        "observation_count": len(rs),
    })

if extra_path:
    have = {r["scientific_name"] for r in records}
    for e in json.load(open(extra_path, encoding="utf-8")):
        if e["scientific_name"] in have:
            print(f"extra species already observed, skipped: {e['scientific_name']}")
            continue
        records.append({**e, "source": "manual"})
    records.sort(key=lambda r: r["scientific_name"])

json.dump(records, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
from collections import Counter
print("image source:", Counter((r["image"] or {}).get("source") for r in records))
print("no usable photo:", [r["scientific_name"] for r in records if not r["image"]])
print(f"{len(rows)} obs -> {len(records)} species; dropped genus-only: "
      f"{sorted({r['scientific_name'] for r in dropped})} ({len(dropped)} obs)")
