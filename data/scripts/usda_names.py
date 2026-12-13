"""Shared helper: map plant names to USDA PLANTS accepted symbols.

Reads the USDA complete checklist (plantlst.txt). Every accepted name and
every synonym maps to the accepted symbol.
"""
import csv

RANKS = {"ssp.": "subsp.", "var.": "var.", "subsp.": "subsp."}


def canonical(name_with_author):
    """'Prosopis glandulosa Torr. var. torreyana (L.D. Benson) M.C. Johnst.'
    -> 'Prosopis glandulosa var. torreyana'; hybrids keep the ×."""
    t = name_with_author.replace("×", "× ").replace("  ", " ").split()
    if len(t) < 2:
        return t[0] if t else ""
    out = [t[0]]
    i = 1
    if t[1] == "×":
        out.append("×"); i = 2
    if i < len(t):
        out.append(t[i])
    i += 1
    while i < len(t) - 1:
        if t[i] in RANKS:
            out = out[:3 if out[1] == "×" else 2] + [RANKS[t[i]], t[i + 1]]
            i += 2
        else:
            i += 1
    return " ".join(out)


def load(path):
    """Return {canonical name: (accepted symbol, is_synonym, accepted name)}."""
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    accepted = {r["Symbol"]: canonical(r["Scientific Name with Author"])
                for r in rows if not r["Synonym Symbol"]}
    index = {}
    for r in rows:
        name = canonical(r["Scientific Name with Author"])
        syn = bool(r["Synonym Symbol"])
        # an accepted name always wins over the same string as a synonym
        if name not in index or (index[name][1] and not syn):
            index[name] = (r["Symbol"], syn, accepted.get(r["Symbol"], name))
    return index
