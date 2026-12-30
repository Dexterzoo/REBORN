# By DexterZoo
"""Essai 5 : falaises et clotures de Minish Cap dans le monde de la Lumiere (ALTTP GBA, Europe).

Usage : python outils/essai5_falaises.py <essai4.gba> <sortie.gba> <dossier apercus>

Les tuiles gardent leur numero et leur contour (collisions). Dans ce contour, on pose la texture de Minish Cap :
face sud colonne par colonne, murs de cote et diagonales ligne par ligne. Chaque tuile prend le dessin qui revient
le plus souvent dans le monde.
"""
import collections, hashlib, os, struct, sys, zlib
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ICI, "outils"))
from lz import lz77, compresser
from monde_alttp import *
E4, DST, VUES = sys.argv[1:4]
rom = bytearray(open(E4, "rb").read()); m = Monde(bytes(rom)); B = 0x08000000


def lire(p):
    d = open(p, "rb").read(); o, idat = 8, b""
    while o < len(d):
        n, t = struct.unpack(">I4s", d[o:o + 8]); x = d[o + 8:o + 8 + n]; o += 12 + n
        if t == b"IHDR": w, h = struct.unpack(">II", x[:8])
        if t == b"PLTE": pal = [tuple(x[i:i + 3]) for i in range(0, len(x), 3)]
        if t == b"IDAT": idat += x
    r = zlib.decompress(idat); return [[pal[v] for v in r[i * (w + 1) + 1:(i + 1) * (w + 1)]] for i in range(h)]
CHAMP = lire(os.path.join(ICI, "assets", "decors", "03_hyrule_field", "01_south_hyrule_field.png"))

# roles des couleurs de la rangee 2 : 1 noir, 2 a 4 bruns, 5 herbe sombre, 6 sol, 7 chemin
ROLE = {(49, 33, 66): 1, (115, 66, 74): 2, (156, 99, 82): 3, (189, 140, 90): 4, (206, 181, 99): 4, (231, 214, 123): 4, (255, 247, 156): 4,
        (165, 231, 66): 5, (140, 206, 107): 5, (66, 140, 115): 5, (115, 214, 66): 5, (198, 239, 66): 6,
        (49, 33, 123): 1, (49, 74, 181): 1, (99, 222, 206): 5, (132, 247, 214): 5, (57, 181, 189): 5, (49, 132, 189): 1}
def role(x, y):
    c = CHAMP[y][x]
    return ROLE.get(c) or ROLE[min(ROLE, key=lambda k: sum((a - b) ** 2 for a, b in zip(k, c)))]
FACE = [[role(240 + x, 144 + y) for x in range(16)] for y in range(32)]          # face sud, 32 pixels de haut
COTE = [[role(47 - x, 240 + y) for x in range(16)] for y in range(16)]           # mur de cote, bas du relief a gauche
DOS = [[role(272 + x, 290 + y) for x in range(16)] for y in range(14)]           # bord nord, vu de derriere
pass

SUD = {0x40, 0x41, 0x42, 0x43, 0x50, 0x51, 0x52, 0x53, 0x5B, 0x5C, 0x5D, 0x60, 0x61, 0x62, 0x63, 0x6B, 0x6D, 0x78, 0x7B, 0x82, 0x92, 0x98, 0xA0, 0xA1, 0xA2, 0xA3, 0xB0, 0xB1, 0xB2, 0xB3, 0x93}
FLANC = {0x44, 0x45, 0x46, 0x4D, 0x4E, 0x4F, 0x54, 0x55, 0x56, 0x59, 0x64, 0x65, 0x66, 0x68, 0x69, 0x6A, 0x6C, 0x74, 0x75, 0x76, 0x7A, 0x7C}
NORD = {0x80, 0x81, 0x4C, 0x7D}
F = {1: bytearray(m.feuille(59)[:0x800]), 2: bytearray(m.feuille(60)[:0x800]), 6: bytearray(m.feuille(62)[:0x800])}; avant = {k: bytes(v) for k, v in F.items()}

L = [[0] * 512 for _ in range(512)]
for a in range(64):
    for y, l in enumerate(m.carte(0, a)): L[a // 8 * 64 + y][a % 8 * 64:a % 8 * 64 + 64] = l
genre = lambda x, y: (L[y][x] & 0x3FF) if 0 <= x < 512 and 0 <= y < 512 and L[y][x] >> 12 in (2, 3, 4) else -1
def pix(X, Y):
    e = L[Y >> 3][X >> 3]; t = e & 0x3FF; x, y = X & 7, Y & 7
    if e & 0x400: x = 7 - x
    if e & 0x800: y = 7 - y
    return avant[t >> 6][(t & 63) * 32 + y * 4 + x // 2] >> 4 * (x & 1) & 15
votes = collections.defaultdict(collections.Counter)
def voter(tx, ty, bloc):
    e = L[ty][tx]
    if e & 0x400: bloc = [l[::-1] for l in bloc]
    if e & 0x800: bloc = bloc[::-1]
    votes[e & 0x3FF][bytes(v for l in bloc for v in l)] += 1

def remplir_face(H, r, x):
    if H >= 32: k = r if r < 13 else 32 - (H - r) if r >= H - 19 else 9 + (r - 13) % 4
    else: k = r if r < H // 3 else 32 - (H - r)
    return FACE[k][x & 15]

BRUN = {1, 2, 3}
# --- faces sud : suites verticales de tuiles
for tx in range(512):
    ty = 0
    while ty < 512:
        if genre(tx, ty) not in SUD: ty += 1; continue
        n = 0
        while ty + n < 512 and genre(tx, ty + n) in SUD and (n == 0 or not genre(tx, ty + n) in (0x6D, 0x7B, 0x98, 0x93) or n < 2): n += 1
        cols = []
        for i in range(8):
            c = [pix(tx * 8 + i, ty * 8 + k) for k in range(n * 8)]; b = [k for k, v in enumerate(c) if v in BRUN]
            if b:
                t, f = b[0], b[-1]; H = f - t + 1
                if H > 52: b = []                                         # falaise a plusieurs etages : ne vote pas
            if b:
                c = [remplir_face(H, k - t, tx * 8 + i) if t <= k <= f else 6 if k < t else c[k] for k in range(n * 8)]
            cols.append(c)
        if n * 8 <= 72 and any(1 in c or 2 in c for c in cols):
            for k in range(n): voter(tx, ty + k, [[cols[i][k * 8 + j] for i in range(8)] for j in range(8)])
        ty += n
# --- flancs et diagonales : suites horizontales
for ty in range(512):
    tx = 0
    while tx < 512:
        if genre(tx, ty) not in FLANC: tx += 1; continue
        n = 0
        while tx + n < 512 and genre(tx + n, ty) in FLANC and n < 6: n += 1
        lig = []
        for j in range(8):
            l = [pix(tx * 8 + k, ty * 8 + j) for k in range(n * 8)]; b = [k for k, v in enumerate(l) if v in BRUN]
            if b:
                g, d = b[0], b[-1]; bas_gauche = sum(v == 1 for v in l[g:g + 6]) >= sum(v == 1 for v in l[d - 5:d + 1]); W = d - g + 1; q = []
                for k in range(n * 8):
                    r = k - g if bas_gauche else d - k
                    q.append(COTE[(ty * 8 + j) & 15][r] if 0 <= r < 16 else 6 if r >= 0 else l[k])
                l = q
            lig.append(l)
        for k in range(n): voter(tx + k, ty, [lig[j][k * 8:k * 8 + 8] for j in range(8)])
        tx += n
# --- bord nord
for ty in range(512):
    for tx in range(512):
        if genre(tx, ty) not in (0x80, 0x81): continue
        n = 1
        while n < 3 and ty + n < 512 and genre(tx, ty + n) in NORD: n += 1
        cols = []
        for i in range(8):
            c = [pix(tx * 8 + i, ty * 8 + k) for k in range(n * 8)]; b = [k for k, v in enumerate(c) if v in BRUN]
            if b: c = [c[k] if k < b[0] else DOS[k - b[0]][(tx * 8 + i) & 15] if k - b[0] < 14 else 6 for k in range(n * 8)]
            cols.append(c)
        for k in range(n): voter(tx, ty + k, [[cols[i][k * 8 + j] for i in range(8)] for j in range(8)])
for t, v in votes.items():
    b = v.most_common(1)[0][0]; o = (t & 63) * 32
    for k in range(32): F[t >> 6][o + k] = b[2 * k] | b[2 * k + 1] << 4
def ecrire(t, bloc):
    for k in range(32): F[t >> 6][(t & 63) * 32 + k] = bloc[k // 4][k % 4 * 2] | bloc[k // 4][k % 4 * 2 + 1] << 4
def lire_t(t): return [[F[t >> 6][(t & 63) * 32 + y * 4 + x // 2] >> 4 * (x & 1) & 15 for x in range(8)] for y in range(8)]
SOLU = [[6] * 8 for _ in range(8)]
# partie droite de la face sud : affectation directe, deux colonnes de 8 pixels
face = lambda y, x: [FACE[y + j][x:x + 8] for j in range(8)]; milieu = lambda x: [FACE[9 + j % 4][x:x + 8] for j in range(8)]; miroir = lambda b: [l[::-1] for l in b]
for tu, bl in {0x5C: face(0, 0), 0x40: face(8, 0), 0x41: face(8, 8), 0x51: miroir(milieu(0)), 0x50: miroir(milieu(8)), 0x60: face(16, 0), 0x61: face(16, 8), 0xB0: face(24, 0), 0xB1: face(24, 8), 0x6D: SOLU,
               0x80: [DOS[j][:8] for j in range(8)], 0x4C: [DOS[8 + j][:8] if j < 6 else [6] * 8 for j in range(8)]}.items(): ecrire(tu, bl)
# levre jaune du haut des falaises : devient le sol
for tu in (0x7A, 0x7C, 0x6C, 0x6A, 0x7D, 0x7B, 0x98, 0x97, 0x87, 0x5B, 0x5D, 0x42, 0x43, 0x78, 0x82, 0x92, 0x93, 0x47, 0x48, 0x86, 0x96, 0xA4, 0xB4): ecrire(tu, [[6 if v == 7 else v for v in l] for l in lire_t(tu)])
# parois empilees de la montagne : la tuile du milieu est pleine, sans sol visible
for tu in (0x65, 0x75, 0x45, 0x55): ecrire(tu, [[(3 if (x + y) % 5 else 4) if v in (5, 6, 7, 0) else v for x, v in enumerate(l)] for y, l in enumerate(lire_t(tu))])
# tuiles devenues unies : les cartes utilisent le sol, et leur place accueille les moities droites (sans miroir)
unies = [t for t in (0x7D, 0x6D, 0x98, 0x7C, 0x6A) if all(v == 6 for l in lire_t(t) for v in l)]; print("places liberees :", [hex(t) for t in unies])
droites = {}
for (tu, bl), libre in zip({0x5C: face(0, 8), 0x80: [DOS[j][8:] for j in range(8)], 0x4C: [DOS[8 + j][8:] if j < 6 else [6] * 8 for j in range(8)]}.items(), unies): ecrire(libre, bl); droites[tu | 0x400] = libre
print(len(votes), "tuiles de falaise redessinees ; accord moyen", round(100 * sum(v.most_common(1)[0][1] for v in votes.values()) / sum(sum(v.values()) for v in votes.values())), "%")

# --- clotures : l'herbe explicite de la rangee 6 devient transparente (le fond du jeu est l'herbe)
peintes = {0x00, 0x10, 0x0C, 0x0D, 0x1C, 0x1D}
r6 = {e & 63 for l in L for e in l if e >> 12 == 6 and (e & 0x3FF) >> 6 == 6} - peintes
for t in r6:
    for k in range(32):
        v = F[6][t * 32 + k]; a, b = v & 15, v >> 4; F[6][t * 32 + k] = (0 if a in (5, 6, 7) else a) | (0 if b in (5, 6, 7) else b) << 4
print("clotures :", len(r6), "tuiles")

cartes = {}
for a in range(64):
    e = list(struct.unpack("<4096H", lz77(rom, m.u32(COUCHES[0] + 4 * a) - B)[:0x2000]))
    for i, v in enumerate(e):
        if v >> 12 in (2, 3, 4):
            if v & 0x3FF in unies: e[i] = v & 0xF000 | 0x0AA
            elif v & 0x7FF in droites and not v & 0x800: e[i] = v & 0xF000 | droites[v & 0x7FF]
    cartes[a] = struct.pack("<4096H", *e)
o = max(i for i in range(0x72A000, len(rom)) if rom[i] != 0xFF) + 1; o += -o % 4; o += 4
for i, k in ((59, 1), (60, 2), (62, 6)):
    c = compresser(bytes(F[k])); assert lz77(c, 0) == bytes(F[k]); rom[o:o + len(c)] = c; struct.pack_into("<I", rom, FEUILLES + 4 * i, B + o); o += len(c)
for a, d in cartes.items():
    c = compresser(d); assert lz77(c, 0) == d; rom[o:o + len(c)] = c; struct.pack_into("<I", rom, COUCHES[0] + 4 * a, B + o); o += len(c)
open(DST, "wb").write(rom); print("libre a partir de", hex(o), "; sha1", hashlib.sha1(rom).hexdigest())

# --- apercus
M2 = Monde(bytes(rom)); HERBE = (198, 239, 66); os.makedirs(VUES, exist_ok=True)
def zone(a):
    T, P = M2.tuiles(a), [rgb(c) for c in M2.palettes(a)]
    for i in range(8):
        P[i * 16] = HERBE
        if i >= 2: P[i * 16 + 8] = HERBE
    L0, L1 = (rendre(M2.carte(k, a), T, P) for k in (0, 1)); return [b"".join(bytes(P[(q or p) & 127]) for p, q in zip(L0[y], L1[y])) for y in range(512)]
G = [bytearray(2048 * 3) for _ in range(2048)]
for a in range(64):
    f = zone(a)
    if a in (0x2C, 0x1A, 0x13, 0x03, 0x18, 0x35): png(os.path.join(VUES, f"zone_{a:02X}.png"), 512, 512, f)
    for y in range(0, 512, 2): X = a % 8 * 768; G[a // 8 * 256 + y // 2][X:X + 768] = b"".join(f[y][3 * x:3 * x + 3] for x in range(0, 512, 2))
png(os.path.join(VUES, "monde_lumiere.png"), 2048, 2048, G)
