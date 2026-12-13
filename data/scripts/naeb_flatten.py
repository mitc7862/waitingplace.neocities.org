"""Flatten NAEB Cahuilla use-detail pages to one record per species.

Usage: python3 -I naeb_flatten.py <detail_dir> <out.json>
"""
import html, json, os, re, sys
from collections import OrderedDict

ddir, out = sys.argv[1], sys.argv[2]
FIELDS = ["Scientific name", "Common names", "Family", "Native American Tribe",
          "Use category", "Use sub-category", "Notes"]


def field(text, name):
    m = re.search(re.escape(name) + r":\s*(.*?)<br\s*/?>", text, re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


uses = []
for f in sorted(os.listdir(ddir), key=lambda s: int(s.split(".")[0])):
    t = open(os.path.join(ddir, f), encoding="utf-8").read()
    u = {k: field(t, k) for k in FIELDS}
    u["id"] = int(f.split(".")[0])
    uses.append(u)

bad = [u["id"] for u in uses if u["Native American Tribe"] != "Cahuilla"]
assert not bad, f"non-Cahuilla or unparsed pages: {bad}"

CATS = ["Drug", "Dye", "Fiber", "Food", "Other"]
species = OrderedDict()
for u in uses:
    sp = species.setdefault(u["Scientific name"], {
        "naeb_scientific_name": u["Scientific name"],
        "common_names": [], "family": u["Family"],
        "uses": {c.lower(): [] for c in CATS}, "notes": [], "naeb_use_ids": []})
    for cn in re.split(r",\s*", u["Common names"]):
        if cn and cn not in sp["common_names"]:
            sp["common_names"].append(cn)
    cat = u["Use category"].lower()
    assert cat in sp["uses"], (u["id"], cat)
    if u["Use sub-category"] not in sp["uses"][cat]:
        sp["uses"][cat].append(u["Use sub-category"])
    if u["Notes"] and u["Notes"] not in sp["notes"]:
        sp["notes"].append(u["Notes"])
    sp["naeb_use_ids"].append(u["id"])

json.dump(list(species.values()), open(out, "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"{len(uses)} uses -> {len(species)} species")
