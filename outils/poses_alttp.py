# By DexterZoo
"""Table des poses de Link d'A Link to the Past (GBA, Europe), lue dans la ROM."""
import json, re, struct

FEUILLE = 0x2A7F9C
OFFS, IDX, CORPS, SRC_TETE, SRC_CORPS = 0x16C8E4, 0x16AF6C, 0x16A94C, 0x2A629C, 0x2A6506
NJ, NR2 = 303, 511


def table(rom):
    """j -> dict(tete=(case, hv) ou None, corps=(case, hv) ou None, x, y)"""
    nom = lambda v: ((v & 0x7FFF) // 32 // 32 * 2, (v & 0x7FFF) // 32 % 32)
    t = []
    for j in range(NJ):
        y, x, f = struct.unpack_from("<bbB", rom, CORPS + 3 * j)
        th, tb = (struct.unpack_from("<H", rom, a + 2 * j)[0] - 0x8000 for a in (SRC_TETE, SRC_CORPS))
        t.append({"tete": None if f >> 4 == 15 else (th, f >> 6 & 1, f >> 7), "corps": None if f & 15 == 15 else (tb, f >> 2 & 1, f >> 3 & 1), "x": x, "y": y})
    return t


def case(off):
    """Decalage dans la feuille -> nom de case SpriteSomething (rangees de 16 tuiles)."""
    n = off // 32; l, c = n // 16, n % 16
    if l % 2 or c % 2: return f"?{off:x}"
    l //= 2; return (chr(65 + l) if l < 26 else "A" + chr(39 + l)) + str(c // 2)


def r2_vers_j(rom): return list(struct.unpack_from(f"<{NR2}H", rom, IDX))


def rangees(rom):
    """(dir, yt) -> premier r2, avec sa longueur ; dir : 0 haut, 1 bas, 2 gauche, 3 droite"""
    v = struct.unpack_from("<160H", rom, OFFS); r = {}
    for i, a in enumerate(v): r[i // 40, i % 40] = a
    return r


def cles(rom):
    d = {}
    for j, p in enumerate(table(rom)):
        t = (case(p["tete"][0]), p["tete"][1], p["tete"][2], p["x"], p["y"]) if p["tete"] else None
        c = (case(p["corps"][0]), p["corps"][1], p["corps"][2]) if p["corps"] else None
        d.setdefault((t, c), []).append(j)
    return d


def actions(chemin, rom):
    """j -> liste de (action, direction, numero) d'apres SpriteSomething"""
    k = cles(rom); r = {}; perdus = []
    for a, ds in json.load(open(chemin, encoding="utf-8")).items():
        if a[0] == "$": continue
        for d, ps in ds.items():
            for n, p in enumerate(ps):
                t = [q for q in p["tiles"] if re.fullmatch(r"[A-Z]{1,2}\d", q["image"]) and "crop" not in q or q.get("crop") == [0, 0, 16, 8] and q["pos"][1] >= 14]
                ok = False
                for h in t:
                    for b in t:
                        if h is b: continue
                        f = lambda q: (int("h" in q.get("flip", "")), int("v" in q.get("flip", "")))
                        x, y = h["pos"][0] - b["pos"][0], h["pos"][1] - b["pos"][1] + 8
                        for j in k.get(((h["image"], *f(h), x, y), (b["image"], *f(b))), []):
                            r.setdefault(j, []).append((a, d, n)); ok = True
                if not ok: perdus.append((a, d, n, [(q["image"], q.get("flip"), q["pos"]) for q in t]))
    return r, perdus


if __name__ == "__main__":
    import sys
    rom = open(sys.argv[1], "rb").read(); r, perdus = actions(sys.argv[2], rom); t = table(rom)
    r2 = r2_vers_j(rom); g = rangees(rom); lig = sorted(set(g.values())); par = {}
    for (d, yt), a in g.items():
        b = next((x for x in lig if x > a), NR2)
        for i in range(a, b): par.setdefault(r2[i], set()).add((yt, "haut bas gauche droite".split()[d], i - a))
    print(len(r), "poses reconnues sur", NJ, "; utilisees par le code :", len(par))
    for j in range(NJ):
        if j not in r:
            p = t[j]; print(j, "tete", p["tete"] and case(p["tete"][0]) + "h" * p["tete"][1] + "v" * p["tete"][2], (p["x"], p["y"]), "corps", p["corps"] and case(p["corps"][0]) + "h" * p["corps"][1] + "v" * p["corps"][2], sorted(par.get(j, []))[:4])
    vus = set()
    for a, d, n, q in perdus:
        if (a, str(q)) not in vus: vus.add((a, str(q))); print("perdu", a, d, n, q)
