# By DexterZoo
"""Remplace Link dans A Link to the Past (GBA, Europe) par celui de Minish Cap, couleurs d'origine.

Usage : python -I injecter_link_fidele.py <alttp_eu.gba> <minishcap_eu.gba> <dossier assets> <poses.json> <sortie.gba> <dossier apercus>
Principe : chaque pose d'ALTTP est un assemblage de cases 16x16. On pose dessus le dessin complet
de Minish Cap, puis on le decoupe selon les memes cases. Aucune ROM d'origine n'est modifiee.
"""
import hashlib, json, os, re, struct, sys, zlib

SRC, MC, ASSETS, POSES, DST, VUES = sys.argv[1:7]
rom = bytearray(open(SRC, "rb").read()); origine = bytes(rom); mc = open(MC, "rb").read()
assert hashlib.sha1(rom).hexdigest() == "3bb7f97ada7d60d8d334b271084effd1db853b32"
assert hashlib.sha1(mc).hexdigest() == "cff199b36ff173fb6faf152653d1bccf87c26fb7"
FEUILLE, PALETTES = 0x2A7F9C, 0x4395A8
MC_PAL = {"verte": 0x5A23D0 + 0x1C0, "bleue": 0x5A23D0 + 0x200, "rouge": 0x5A23D0 + 0x1E0}  # normale, Nayru, Din

# Le jeu remplace la couleur 13 quand Link a des gants : on y met les manches et non le visage.
PERM = list(range(16)); PERM[7], PERM[13] = 13, 7
# Cases sans equivalent : couleur ALTTP -> couleur Minish Cap la plus proche
RESTE = [0, 14, 9, 11, 13, 15, 8, 1, 9, 3, 4, 4, 5, 12, 10, 6]
LAPIN = {"Z5", "Z7"} | {f"AA{i}" for i in range(7)}       # garde sa propre palette
EFFETS = {"J5", "P0", "J0", "J1", "J2", "L0", "Z6b"}       # eau, poussiere

# (action, direction) -> {numero de pose : (planche Minish Cap, image)} ; l'ordre donne la priorite
P = [
 ("Stand", {"down": {0: (1, 0)}, "up": {0: (1, 2)}, "right": {0: (1, 1)}}),
 ("Walk", {"down": dict(enumerate([(1, 7), (1, 8), (1, 10), (1, 11)])),
           "up": dict(enumerate([(1, 27), (1, 28), (1, 30), (1, 31), (1, 32), (1, 33), (1, 35), (1, 36)])),
           "right": dict(enumerate([(1, 1), (1, 18), (1, 19), (1, 21), (1, 22), (1, 23), (1, 24), (1, 26)]))}),
 ("Push", {"down": {0: (3, 3), 1: (3, 4), 2: (3, 5)}, "right": {0: (3, 20), 1: (3, 21), 2: (3, 22)}}),
 ("Attack", {"down": {0: (1, 107), 2: (1, 108), 4: (1, 109), 5: (1, 110), 7: (1, 113)},
             "up": {0: (1, 131), 2: (1, 133), 4: (1, 134), 5: (1, 135), 7: (1, 137)},
             "right": {0: (1, 119), 2: (1, 120), 4: (1, 121), 5: (1, 122), 7: (1, 124)}}),
 ("Sword charge strafe", {"down": {0: (1, 142), 1: (1, 143), 2: (1, 144), 4: (1, 145), 5: (1, 146)},
                          "up": {0: (1, 152), 1: (1, 153), 2: (1, 154)}, "right": {0: (1, 147), 1: (1, 148), 2: (1, 150)}}),
 ("Tall grass", {"down": {1: (1, 9), 2: (1, 10)}, "up": {1: (1, 29), 2: (1, 30), 4: (1, 34)}, "right": {1: (1, 19), 2: (1, 21)}}),
 ("Carry", {"down": {0: (3, 55), 1: (3, 79), 2: (3, 80)}, "up": {0: (3, 73), 1: (3, 99), 2: (3, 101)}, "right": {0: (3, 64), 1: (3, 89), 2: (3, 91)}}),
 ("Grab", {"down": {0: (3, 1), 1: (3, 10)}, "up": {0: (3, 35), 1: (3, 43)}, "right": {1: (3, 26)}}),
 ("Lift", {"down": {0: (3, 51), 1: (3, 52)}, "up": {0: (3, 69), 1: (3, 70)}, "right": {0: (3, 60), 1: (3, 61)}}),
 ("Spin attack", {"right": {0: (1, 172, 0), 1: (1, 172, 0), 5: (1, 166, 0), 9: (1, 170, 0)}}),
 ("Bow", {"down": {3: (2, 5)}, "up": {3: (2, 17)}, "right": {3: (2, 11)}}),
 ("Bonk", {"down": {0: (3, 160)}, "up": {0: (3, 180)}, "right": {0: (3, 170)}}),
 ("Rod", {"down": {0: (3, 57), 1: (1, 113)}, "up": {0: (3, 74), 2: (1, 134)}, "right": {0: (3, 65), 2: (1, 122)}}),
 ("Boomerang", {"down": {0: (1, 108)}, "up": {0: (3, 74), 1: (1, 134)}, "right": {0: (3, 65)}}),
 ("Poke", {"down": {0: (1, 107), 1: (3, 4)}, "up": {1: (1, 134), 2: (1, 137)}, "right": {0: (1, 119), 1: (1, 121), 2: (1, 124)}}),
 ("Walk upstairs (2F)", {"middle": {3: (1, 18), 4: (1, 19), 5: (1, 21)}}),
 ("Walk upstairs (1F)", {"middle": {9: (1, 29), 10: (1, 30), 11: (1, 31)}}),
 ("Shovel", {"right": {0: (3, 67), 1: (3, 66), 2: (1, 126)}}),
 ("Cane", {"right": {0: (1, 119)}}),
 ("Item get", {"right": {0: (2, 228, 0)}}),
 ("Crystal get", {"right": {0: (1, 87, 0)}}),
 ("Read book", {"right": {0: (1, 2, 0)}}),
 ("Fall", {"right": {0: (1, 100, 0), 1: (1, 101, 0), 2: (1, 102, 0), 3: (1, 103, 0)}}),
 ("Death", {"right": {12: (2, 98, 0), 13: (2, 100, 0)}}),
 ("Zap", {"right": {0: (2, 131, 0)}}),
 ("Swim", {"down": {0: (2, 61), 1: (2, 63)}, "up": {0: (2, 77), 1: (2, 78), 3: (2, 79)}, "right": {0: (2, 69), 1: (2, 70), 3: (2, 71)}}),
 ("Dungeon map", {"right": {0: (1, 0, 0)}}),
]


def lire(p):
    d = open(p, "rb").read(); o, idat = 8, b""
    while o < len(d):
        n, t = struct.unpack(">I4s", d[o:o + 8]); x = d[o + 8:o + 8 + n]; o += 12 + n
        if t == b"IHDR": w, h = struct.unpack(">II", x[:8])
        if t == b"IDAT": idat += x
    r = zlib.decompress(idat); return [r[i * (w + 1) + 1:(i + 1) * (w + 1)] for i in range(h)]


planches = {}
def dessin(s, i, miroir):
    """Pixels du Link de Minish Cap, autour de son point d'appui. Seule sa palette compte (pas les gouttes)."""
    if s not in planches:
        b = os.path.join(ASSETS, "sprites", "link", f"{s:02d}_link"); planches[s] = json.load(open(b + ".json")), lire(b + ".png")
    j, px = planches[s]; w, h = j["cellule"]; ox, oy = j["origine"]; X, Y = i % j["colonnes"] * w, i // j["colonnes"] * h
    r = {}
    for y in range(h):
        for x in range(w):
            v = px[Y + y][X + x]
            if v and v >> 4 == 6: r[(ox - 1 - x if miroir else x - ox), y - oy] = PERM[v & 15]
    return r


def ligne_colonne(nom):
    l = nom[:-1]; n = ord(l) - 65 if len(l) == 1 else 26 + ord(l[1]) - 65
    return n * 16, int(nom[-1]) * 16


def adresse(x, y): return FEUILLE + (y // 8 * 16 + x // 8) * 32 + y % 8 * 4 + x % 8 // 2, x & 1
def pixel(d, x, y): a, k = adresse(x, y); return d[a] >> 4 * k & 15
def poser(x, y, v): a, k = adresse(x, y); rom[a] = rom[a] & (0xF0 >> 4 * k) | v << 4 * k


def surface(pose):
    """Pixels ecran -> liste de pixels de la feuille (le premier est au-dessus)."""
    r = {}
    for t in pose["tiles"]:
        if not re.fullmatch(r"[A-Z]{1,2}\d", t["image"]) or t["image"] in EFFETS: continue
        sy, sx = ligne_colonne(t["image"]); x0, y0, x1, y1 = t.get("crop", [0, 0, 16, 16]); f = t.get("flip", "")
        for y in range(y1 - y0):
            for x in range(x1 - x0):
                X = x1 - 1 - x if "h" in f else x0 + x; Y = y1 - 1 - y if "v" in f else y0 + y
                r.setdefault((t["pos"][0] + x, t["pos"][1] + y), []).append((sx + X, sy + Y))
    return r


def compose(d, surf):
    r = {}
    for p, l in surf.items():
        for q in l:
            v = pixel(d, *q)
            if v: r[p] = v; break
    return r


poses = json.load(open(POSES, encoding="utf-8")); prises, bilan, vues = set(), [], []
for action, dirs in P:
    for d, choix in dirs.items():
        for n, c in choix.items():
            surf = surface(poses[action][d][n]); im = dessin(c[0], c[1], c[2] if len(c) > 2 else d in ("right", "middle") and not (action == "Walk upstairs (1F)"))
            # meilleur calage : coller aux cases deja faites, perdre le moins de pixels possible
            best = None
            for dy in range(14, 27):
                for dx in range(2, 15):
                    s = -0.4 * abs(dx - 8) - 0.6 * abs(dy - 20)
                    for (x, y), v in im.items():
                        l = surf.get((x + dx, y + dy))
                        if l is None: s -= 1; continue
                        if l[0] in prises: s += 1 if pixel(rom, *l[0]) == v else -0.5
                    if best is None or s > best[0]: best = (s, dx, dy)
            _, dx, dy = best; vise = {(x + dx, y + dy): v for (x, y), v in im.items()}
            nouveaux = {q for l in surf.values() for q in l} - prises
            for p, l in surf.items():
                for q in l:
                    if q in nouveaux: poser(*q, vise.get(p, 0))
            prises |= nouveaux
            vu = compose(rom, surf)
            juste = sum(vu.get(p) == v for p, v in vise.items()); trop = sum(p not in vise for p in vu)
            bilan.append((juste / len(vise), action, d, n, trop, len(nouveaux) // 64)); vues.append((action, d, n, compose(origine, surf), vu, vise))

# cases restantes : recoloriees avec la palette de Minish Cap, sauf le lapin
lapin = {(x + a, y + b) for y, x in map(ligne_colonne, LAPIN) for a in range(16) for b in range(16)}
restes = set()
for y in range(512):
    for x in range(128):
        if (x, y) in prises or (x, y) in lapin: continue
        v = pixel(origine, x, y); poser(x, y, PERM[RESTE[v]])
        if v: restes.add((y // 16, x // 16))
for t, nom in enumerate(("verte", "bleue", "rouge")):
    c = struct.unpack_from("<16H", mc, MC_PAL[nom])
    for i in range(1, 16): struct.pack_into("<H", rom, PALETTES + 32 * t + 2 * PERM[i], c[i])

diff = [i for i in range(len(rom)) if rom[i] != origine[i]]
assert all(FEUILLE <= i < FEUILLE + 0x8000 or PALETTES + 2 <= i < PALETTES + 96 for i in diff) and len(rom) == len(origine)
open(DST, "wb").write(rom)
noms = lambda s: " ".join((chr(65 + l) if l < 26 else "A" + chr(39 + l)) + str(c) for l, c in sorted(s))
print(len(diff), "octets changes ; sha1", hashlib.sha1(rom).hexdigest())
print(f"{len(bilan)} poses, fidelite moyenne {100*sum(b[0] for b in bilan)/len(bilan):.1f} %")
print("pires :", *(f"{b[1]}/{b[2]}/{b[3]} {100*b[0]:.0f}% +{b[4]}px" for b in sorted(bilan)[:24]), sep="\n  ")
faites = {(y // 16, x // 16) for x, y in prises}
print("cases seulement recoloriees :", noms(restes - faites))

# apercus : original / resultat / ideal
f = lambda v: v << 3 | v >> 2
def palette(d, o): p = [(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in struct.unpack_from("<16H", d, o)]; p[0] = (72, 152, 72); return p
pal = palette(origine, PALETTES) + palette(rom, PALETTES) + palette(rom, PALETTES + 32) + palette(rom, PALETTES + 64)
def png(path, g, Z):
    W, H = len(g[0]) * Z, len(g) * Z; ch = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
    rows = b"".join((b"\0" + b"".join(bytes([v]) * Z for v in l)) * Z for l in g)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 3, 0, 0, 0)) + ch(b"PLTE", b"".join(map(bytes, pal))) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b""))
def planche(sel, path, Z, col):
    CW, CH = 30, 30; bandes = -(-len(sel) // col); g = [[0] * (CW * col) for _ in range(bandes * CH * 3)]
    for i, (_, _, _, a, b, c) in enumerate(sel):
        for k, (im, base) in enumerate(((a, 0), (b, 16), (c, 16))):
            for (x, y), v in im.items():
                X, Y = i % col * CW + 7 + x, (i // col * 3 + k) * CH + 4 + y
                if 0 <= X < CW * col and 0 <= Y < len(g): g[Y][X] = base + v
    png(path, g, Z)
os.makedirs(VUES, exist_ok=True)
planche(vues[:18], os.path.join(VUES, "marche.png"), 3, 18)
planche(vues, os.path.join(VUES, "toutes_poses.png"), 2, 20)
g = [[0] * 96 for _ in range(28)]
for i, (k, t) in enumerate(((0, 1), (1, 1), (2, 1), (0, 2), (0, 3))):
    for (x, y), v in vues[k][4].items():
        if 0 <= i * 19 + 2 + x < 96: g[y + 3][i * 19 + 2 + x] = t * 16 + v
png(os.path.join(VUES, "tuniques.png"), g, 8)
