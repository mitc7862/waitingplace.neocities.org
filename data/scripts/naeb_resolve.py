"""Canonicalise NAEB names and resolve them against iNaturalist's taxonomy.

Usage: python3 -I naeb_resolve.py <naeb_species.json> <out.json> [cache_dir]
With a cache dir, each search result is saved there and reused, so re-runs
need no network.
Writes each record with: canonical_name, rank, inat_taxon (current name,
rank, id, matched synonym) or null.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

src, out = sys.argv[1], sys.argv[2]
cache = sys.argv[3] if len(sys.argv) > 3 else None
if cache:
    os.makedirs(cache, exist_ok=True)
last = [0.0]
data = json.load(open(src, encoding="utf-8"))

INFRA = {"ssp.": "subsp.", "var.": "var."}


def canonical(name):
    """'Prosopis glandulosa var. torreyana (L. Benson) M.C. Johnston'
    -> ('Prosopis glandulosa var. torreyana', 'variety')."""
    toks = name.replace("?", "×").split()
    genus = toks[0]
    if len(toks) < 2 or toks[1] == "sp.":
        return genus, "genus"
    parts, i = [genus], 1
    if toks[1] == "×":
        parts.append("×"); i = 2
    parts.append(toks[i]); i += 1
    rank = "hybrid" if "×" in parts else "species"
    # keep the deepest infraspecific rank (ssp. x var. y -> var. y)
    while i < len(toks) - 1:
        if toks[i] in INFRA:
            parts = parts[:3 if parts[1] == "×" else 2] + [INFRA[toks[i]], toks[i + 1]]
            rank = "subspecies" if toks[i] == "ssp." else "variety"
            i += 2
        else:
            i += 1
    return " ".join(parts), rank


def inat_lookup(q, rank_hint):
    q = q.replace(" subsp.", "").replace(" var.", "")
    url = "https://api.inaturalist.org/v1/taxa?" + urllib.parse.urlencode(
        {"q": q, "per_page": 10})
    path = cache and os.path.join(cache, "naeb_q_" + re.sub(r"[^A-Za-z0-9._-]", "_", q) + ".json")
    if path and os.path.exists(path):
        res = json.load(open(path, encoding="utf-8"))
    else:
        time.sleep(max(0, 1.1 - (time.time() - last[0])))  # iNat asks for <= 60 req/min
        req = urllib.request.Request(url, headers={"User-Agent": "plant-index-data-cleanup/1.0"})
        res = None
        for attempt in range(3):
            try:
                res = json.load(urllib.request.urlopen(req, timeout=30))["results"]
                break
            except Exception:  # network hiccup / rate limit
                time.sleep(5 * (attempt + 1))
        last[0] = time.time()
        if res is None:
            res = []
        elif path:  # cache only successful lookups, trimmed to the fields used
            res = [{k: t.get(k) for k in ("name", "rank", "id", "matched_term", "iconic_taxon_name")}
                   for t in res]
            json.dump(res, open(path, "w", encoding="utf-8"))
    target = q.lower()
    plants = [t for t in res if t.get("iconic_taxon_name") == "Plantae"]

    def pack(t, how):
        return {"inat_name": t["name"], "inat_rank": t["rank"], "inat_id": t["id"],
                "matched_term": t.get("matched_term"), "match": how}
    # exact (current name or synonym), then prefix (e.g. autonym 'X y y')
    for t in plants:
        if target in (t["name"].lower(), (t.get("matched_term") or "").lower()):
            return pack(t, "exact")
    for t in plants:
        mt = (t.get("matched_term") or "").lower()
        if mt.startswith(target + " ") or t["name"].lower().startswith(target + " "):
            return pack(t, "prefix")
    return None


for i, r in enumerate(data):
    r["canonical_name"], r["rank"] = canonical(r["naeb_scientific_name"])
    r["inat_taxon"] = inat_lookup(r["canonical_name"], r["rank"])
    # an infraspecific name not found -> try the species
    if r["inat_taxon"] is None and r["rank"] in ("subspecies", "variety"):
        sp = " ".join(r["canonical_name"].split()[:2])
        r["inat_taxon"] = inat_lookup(sp, "species")
        if r["inat_taxon"]:
            r["inat_taxon"]["via_species"] = sp
    print(i, r["canonical_name"], "->", (r["inat_taxon"] or {}).get("inat_name"), flush=True)

json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
