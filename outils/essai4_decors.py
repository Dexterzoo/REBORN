# By DexterZoo
"""Essai 4 : premiers decors de Minish Cap dans le monde de la Lumiere (ALTTP GBA, Europe).

Usage : python outils/essai4_decors.py <alttp_eu.gba> <essai3.gba> <sortie.gba> <dossier apercus>

Regle : les numeros de tuiles gardent leur sens (collisions et blocs modifies par le jeu, table 0x15731A).
On change le dessin des tuiles, les couleurs, et les cartes affichees (LZ77).
"""
import collections, hashlib, os, struct, sys, zlib
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ICI, "outils"))
from asm_thumb import Asm, crochet
from lz import lz77, compresser
from monde_alttp import *

SRC, E3, DST, VUES = sys.argv[1:5]
orig = open(SRC, "rb").read(); rom = bytearray(open(E3, "rb").read()); m = Monde(orig); B = 0x08000000
assert hashlib.sha1(orig).hexdigest() == "3bb7f97ada7d60d8d334b271084effd1db853b32"


def lire(p):
    d = open(p, "rb").read(); o, idat = 8, b""
    while o < len(d):
        n, t = struct.unpack(">I4s", d[o:o + 8]); x = d[o + 8:o + 8 + n]; o += 12 + n
        if t == b"IHDR": w, h = struct.unpack(">II", x[:8])
        if t == b"PLTE": pal = [tuple(x[i:i + 3]) for i in range(0, len(x), 3)]
        if t == b"IDAT": idat += x
    r = zlib.decompress(idat); return [[pal[v] for v in r[i * (w + 1) + 1:(i + 1) * (w + 1)]] for i in range(h)]


CHAMP = lire(os.path.join(ICI, "assets", "decors", "03_hyrule_field", "01_south_hyrule_field.png"))
bgr = lambda c: c[0] >> 3 | c[1] >> 3 << 5 | c[2] >> 3 << 10
HERBE = (198, 239, 66); H2 = (165, 231, 66); H3 = (140, 206, 107); CHEMIN = (231, 206, 41); C2 = (222, 173, 41)
NOIR, BR1, BR2, BR3 = (49, 33, 66), (115, 66, 74), (156, 99, 82), (189, 140, 90)

# ------------------------------------------------------------ couleurs : roles d'origine conserves
BAS = {  # rangee : couleurs 1 a 7
    2: [NOIR, BR1, BR2, BR3, H2, HERBE, CHEMIN],
    3: [NOIR, BR1, BR2, BR3, C2, (231, 214, 123), CHEMIN],
    4: [NOIR, (49, 90, 66), (49, 123, 66), (49, 148, 66), (57, 198, 66), (107, 231, 74), (148, 247, 82)],
    5: [NOIR, (115, 132, 123), (156, 181, 181), (222, 247, 214), H3, HERBE, (115, 214, 66)],
    6: [NOIR, BR1, BR3, (231, 214, 123), (33, 173, 24), (49, 214, 24), (74, 247, 24)],
    7: [NOIR, (49, 33, 123), (49, 74, 181), (132, 247, 214), BR1, (57, 181, 189), BR3]}
HAUT4 = [NOIR, BR1, BR2, BR3, (66, 140, 115), H3, (49, 90, 66)]                       # tronc et ombre des arbres
SEC = (231, 214, 123)
VERTS = {(74, 156, 74): HERBE, (49, 115, 49): H3, (57, 123, 57): H3, (41, 123, 57): H3,             # couleurs communes encore presentes dans les feuilles de zone
         (41, 41, 41): NOIR, (24, 24, 24): NOIR, (74, 57, 41): BR1, (99, 74, 41): BR2, (123, 99, 57): BR3, (140, 123, 74): CHEMIN,
         (57, 33, 24): BR1, (82, 49, 33): BR2, (107, 74, 33): BR3, (132, 99, 57): CHEMIN,
         (140, 132, 66): SEC, (123, 115, 49): SEC, (156, 148, 66): (231, 206, 99), (107, 99, 41): C2,
         # maisons et bois
         (41, 49, 41): NOIR, (115, 90, 66): BR2, (156, 123, 82): BR3, (189, 156, 107): (206, 181, 99), (189, 181, 140): SEC,
         (107, 57, 57): (189, 49, 49), (148, 82, 82): (255, 82, 74), (41, 74, 99): (49, 90, 214), (66, 107, 140): (49, 181, 255),
         # pierre
         (82, 132, 115): (115, 132, 123), (123, 189, 148): (156, 181, 181), (181, 239, 189): (189, 214, 198), (165, 231, 173): (189, 214, 198)}

def rangs(src, n):
    """Position des blocs de 8 couleurs, comme les fonctions 08131870 et suivantes."""
    r = []
    for _ in range(n):
        r.append(src); src += 8
        if src & 0xFF and src & 0xF8 != 0xF8: src += 8
        elif src & 0xF8 == 0xF8: src &= 0xFF08
    return r
couleurs = {}                                   # position du bloc -> 8 couleurs BGR555
lire8 = lambda s: list(struct.unpack_from("<8H", orig, COULEURS + 2 * s))
aux = {0: set(), 1: set(), 2: set()}
for a in range(64):
    i = INFOPAL + 4 * orig[T_PAL + a]
    for k in range(3): aux[k].add(max(-1, struct.unpack_from("<b", orig, i + k)[0]))
main0 = rangs(0xD00 + m.u16(0x2A73A8), 5); aux1 = {v: rangs(0xE00 + m.u16(0x2A73B4 + 2 * v), 3) for v in aux[0] if v >= 0}; aux2 = {v: rangs(0xE00 + m.u16(0x2A73B4 + 2 * v), 3) for v in aux[1] | {3} if v >= 0}
aux3 = {v: rangs(0xC00 + m.u16(0x2A72D4 + 2 * v), 1) for v in aux[2] if v >= 0}
sombres = set()                                 # blocs utilises ailleurs que dans le monde de la Lumiere
for a in range(64, 128):
    i = INFOPAL + 4 * orig[T_PAL + a]; g = [struct.unpack_from("<b", orig, i + k)[0] for k in range(3)]
    for k in (0, 1):
        if g[k] >= 0: sombres |= set(rangs(0xE00 + m.u16(0x2A73B4 + 2 * g[k]), 3))
    if g[2] >= 0: sombres |= set(rangs(0xC00 + m.u16(0x2A72D4 + 2 * g[2]), 1))
for r, s in zip(range(2, 7), main0): couleurs[s] = [0] + [bgr(c) for c in BAS[r]]
MONT = {2: BAS[2][:4] + [C2, (231, 214, 123), CHEMIN], 5: BAS[5][:4] + [C2, (231, 214, 123), CHEMIN], 6: BAS[6], 4: BAS[4]}
main2 = rangs(0xD00 + m.u16(0x2A73A8 + 4), 5)
for r, s in zip(range(2, 7), main2):
    if s not in couleurs: couleurs[s] = [0] + [bgr(c) for c in MONT[r]] if r in MONT else [0] + [bgr(c) for c in BAS[3][:4]] + lire8(s)[5:]
eau = aux3[7][0]; couleurs[eau] = [0] + [bgr(c) for c in BAS[7]]
for v, l in aux1.items(): couleurs[l[2]] = [0] + [bgr(c) for c in HAUT4] if v == 0 else lire8(l[2])
for l in [*aux1.values(), *aux2.values()]:
    for s in l:
        if s not in couleurs and s not in sombres: couleurs[s] = [bgr(VERTS.get(rgb(c), rgb(c))) for c in lire8(s)]
conflits = [hex(s) for s in couleurs if s in sombres]; print("blocs de couleurs :", len(couleurs), "; partages avec les Tenebres :", conflits)
for s in conflits: couleurs.pop(int(s, 16))
for s, c in couleurs.items(): struct.pack_into("<8H", rom, COULEURS + 2 * s, *c)

# ------------------------------------------------------------ tuiles
F = {i: bytearray(m.feuille(i)[:0x800]) for i in (58, 59, 60, 62)}
def ligne_pal(r): return {c: k + 1 for k, c in enumerate(BAS[r])} | ({c: 9 + k for k, c in enumerate(HAUT4) if c not in BAS[4]} | {HERBE: 0} if r == 4 else {HERBE: 0} if r not in (2, 5) else {})
dist = lambda a, b: 2 * (a[0] - b[0]) ** 2 + 4 * (a[1] - b[1]) ** 2 + 3 * (a[2] - b[2]) ** 2
ecarts = collections.Counter()
def index(c, r, fond=True):
    p = ligne_pal(r)
    if c in p: return p[c]
    q = min((k for k in p if fond or k != HERBE), key=lambda k: dist(k, c)); ecarts[r, c, q] += 1; return p[q]
def ecrire(f, t, px):
    for y in range(8):
        for x in range(0, 8, 2): F[f][t * 32 + y * 4 + x // 2] = px[y][x] | px[y][x + 1] << 4
def bloc(x0, y0, img=CHAMP): return [[img[y0 + y][x0 + x] for x in range(8)] for y in range(8)]

NOUVELLE_RANGEE = {}                              # tuile -> rangee a utiliser dans les cartes
def peindre(tuile, x0, y0, r, fond=True):
    f = {0: 58, 1: 59, 2: 60, 6: 62}[tuile >> 6]; ecrire(f, tuile & 63, [[index(c, r, fond) for c in l] for l in bloc(x0, y0)]); NOUVELLE_RANGEE[tuile] = r

# chemin : fond uni, petites et grosses taches
peindre(0xBA, 384, 104, 3); peindre(0xAB, 400, 96, 3); peindre(0xBB, 488, 104, 3)
# touffes d'herbe (couleur 5 sur 6, pour servir aussi sur la terre seche de la rangee 3)
ecrire(60, 0x0B, [[5 if c == H2 or c == (115, 214, 66) else 6 for c in l] for l in bloc(352, 120)])
# hautes herbes (4 tuiles), dans la palette des arbres
for t, x, y in ((0x18C, 256, 176), (0x18D, 264, 176), (0x19C, 256, 184), (0x19D, 264, 184)): peindre(t, x, y, 4)
# buisson : moitie gauche aux numeros d'origine, moitie droite dans les deux seules tuiles libres du jeu
for t, x, y in ((0x180, 416, 288), (0x190, 416, 296), (0x023, 424, 288), (0x0B9, 424, 296)): peindre(t, x, y, 6)

# arbre : haut du premier arbre (rien devant), bas du troisieme
SOL = {HERBE, H2, H3, CHEMIN, C2, (206, 148, 41), (222, 247, 66), (115, 214, 66), (222, 255, 181), (239, 255, 214), (99, 214, 198), (173, 255, 231), (140, 239, 222)}
arbre = [CHAMP[112 + y][368:432] if y < 32 else CHAMP[208 + y][400:464] for y in range(64)]
masque = [[1] * 64 for _ in range(64)]; pile = [(x, y) for x in range(64) for y in (0, 63)] + [(x, y) for y in range(64) for x in (0, 63)]
while pile:
    x, y = pile.pop()
    if 0 <= x < 64 and 0 <= y < 64 and masque[y][x] and (arbre[y][x] in SOL or arbre[y][x] == H3): masque[y][x] = 0; pile += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
libres = [t for t in range(64) if t != 0x23]; A = {}; deja = {}
for ty in range(8):
    for tx in range(8):
        px = [[index(arbre[ty * 8 + y][tx * 8 + x], 4, False) if masque[ty * 8 + y][tx * 8 + x] else 0 for x in range(8)] for y in range(8)]
        if not any(map(any, px)): continue
        k = tuple(map(tuple, px)); kh = tuple(l[::-1] for l in k)
        if k in deja: A[tx, ty] = (deja[k], all(map(all, px))); continue
        if kh in deja: A[tx, ty] = (deja[kh] | 0x400, all(map(all, px))); continue
        t = libres.pop(0); ecrire(58, t, px); deja[k] = t | 0x4000; A[tx, ty] = (t | 0x4000, all(map(all, px)))
print("arbre :", len(deja), "tuiles, restent", len(libres), "dans la feuille 58")

# ------------------------------------------------------------ cartes
VIDE, PLAIN = 0x41E3, 0x20AA; cartes = {}; n_arbres = 0; restes = collections.Counter()
# les arbres debordent d'une zone a l'autre : on travaille sur le monde entier, 512x512 tuiles
L = [[[0] * 512 for _ in range(512)] for _ in range(2)]
for a in range(64):
    for k in (0, 1):
        for y, l in enumerate(m.carte(k, a)): L[k][a // 8 * 64 + y][a % 8 * 64:a % 8 * 64 + 64] = l
est58 = lambda e: (e & 0x3FF) < 64
centres = [(x, y) for y in range(512) for x in range(1, 512) if L[0][y][x - 1] & 0x7FF == 0x012 and L[0][y][x] & 0x7FF == 0x412]
centres += [c for c in ((x, y) for y in range(512) for x in range(1, 512) if L[0][y][x - 1] & 0x7FF == 0x012 and L[0][y][x] & 0x7FF != 0x412)]
centres += [c for c in ((x, y) for y in range(512) for x in range(1, 512) if L[0][y][x] & 0x7FF == 0x412 and L[0][y][x - 1] & 0x7FF != 0x012)]
pose = collections.defaultdict(list)
for cx, cy in sorted(set(centres), key=lambda c: (c[1], c[0])):
    n_arbres += 1
    for (tx, ty), (e, plein) in A.items():
        x, y = cx - 4 + tx, cy - 3 + ty
        if 0 <= x < 512 and 0 <= y < 512: pose[x, y].append((e, plein, ty))
for y in range(512):
    for x in range(512):
        e0, e1 = L[0][y][x], L[1][y][x]; tr0, tr1 = est58(e0), est58(e1)
        if tr0: e0 = PLAIN
        if tr1: e1 = VIDE
        for q in (0, 1):
            e = (e0, e1)[q]
            if e in (VIDE, 0x1E3): continue
            t = e & 0x3FF; r = e >> 12; mont = m.parent(y // 64 * 8 + x // 64) in (3, 5, 7)
            if t in NOUVELLE_RANGEE and not est58(e): e = e & 0xFFF | (2 if mont and NOUVELLE_RANGEE[t] == 3 else NOUVELLE_RANGEE[t]) << 12
            elif r == 4 and 0x40 <= t < 0xC0: e = e & 0xFFF | 0x2000                                # falaises au bord d'un chemin
            if q: e1 = e
            else: e0 = e
        if e0 & 0x7FF == 0x580: e0 = 0x6023
        if e0 & 0x7FF == 0x590: e0 = 0x60B9
        p = pose.get((x, y))
        if p and (tr0 or tr1 or (e0 & 0xFFF) in (0x0AA, 0x08B, 0x48B, 0x0BA) or e0 & 0x3FF in NOUVELLE_RANGEE):
            i = max((k for k, q in enumerate(p) if q[1]), default=0); p = p[i:]          # rien a voir derriere une tuile pleine
            if len(p) == 1: e0 = p[0][0]; e1 = p[0][0] if p[0][2] < 6 else e1
            else: e0, e1 = p[-2][0], p[-1][0]
        L[0][y][x], L[1][y][x] = e0, e1
print(n_arbres, "arbres poses")
for a in range(64):
    for k in (0, 1):
        g = [L[k][a // 8 * 64 + y][a % 8 * 64:a % 8 * 64 + 64] for y in range(64)]; e = [0] * 4096
        for y in range(64):
            for x in range(64): e[(y // 32 * 2 + x // 32) * 1024 + y % 32 * 32 + x % 32] = g[y][x]
        cartes[k, a] = struct.pack("<4096H", *e)

# ------------------------------------------------------------ ecriture
LIBRE = 0x6FA000; assert set(rom[LIBRE:]) == {0xFF}; o = LIBRE; place = {}
def ajouter(b):
    global o
    if b not in place: rom[o:o + len(b)] = b; place[b] = B + o; o += len(b) + -len(b) % 4
    return place[b]
partages = collections.Counter(m.u32(FEUILLES + 4 * i) for i in range(116))
for i, d in F.items():
    c = compresser(bytes(d)); assert lz77(c, 0) == bytes(d) and partages[m.u32(FEUILLES + 4 * i)] == 1; struct.pack_into("<I", rom, FEUILLES + 4 * i, ajouter(c))
for (k, a), d in cartes.items():
    c = compresser(d); assert lz77(c, 0) == d; struct.pack_into("<I", rom, COUCHES[k] + 4 * a, ajouter(c))
print("cartes et tuiles :", (o - LIBRE) // 1024, "Ko")

# couleurs brutes recopiees apres l'eclaircissement ; prolonge le crochet 3 de l'essai 3
liste = sorted(couleurs); o_l = o; rom[o:o + 2 * len(liste) + 2] = struct.pack(f"<{len(liste) + 1}H", *[2 * s for s in liste], 0xFFFF); o += 2 * len(liste) + 2; o += -o % 4
ancien = struct.unpack_from("<I", rom, 0x132140)[0]
a = Asm(B + o)
a.mov(8, 3); a.mov(9, 4); a.mov(10, 5); a.ldrc(4, B + o_l); a.ldrc(5, B + COULEURS); a.ldrc(6, 0x02030000)
a.label("bloc")
a.ldrh(3, 4); a.ldrc(0, 0xFFFF); a.cmp(3, 0); a.bc("eq", "link"); a.add(0, 5, 3); a.add(1, 6, 3); a.movi(2, 8)
a.label("copie")
a.ldrh(7, 0); a.strh(7, 1); a.addi(0, 2); a.addi(1, 2); a.subi(2, 1); a.bc("ne", "copie")
a.addi(4, 2); a.b("bloc")
a.label("link")
a.mov(3, 8); a.mov(4, 9); a.mov(5, 10); a.ldrc(0, ancien); a.bx(0)                      # suite : palettes de Link (essai 3)
c = a.fin(); rom[o:o + len(c)] = c; struct.pack_into("<I", rom, 0x132140, (B + o) | 1); a1 = B + o; o += len(c); o += -o % 4

# couleur de fond : le bit 15 demande a la conversion 081346F8 de ne rien changer
assert rom[0x1346F8:0x134700].hex() == "10b5021c1204c020"
a = Asm(B + o)
a.lsr(3, 0, 15); a.cmpi(3, 1); a.bc("ne", "normal"); a.lsl(0, 0, 17); a.lsr(0, 0, 17); a.bx(14)
a.label("normal")
a._(0xB510); a.mov(2, 0); a.lsl(2, 2, 16); a.movi(0, 0xC0); a.ldrc(3, 0x08134701); a.bx(3)
c = a.fin(); rom[o:o + len(c)] = c; rom[0x1346F8:0x134700] = crochet(B + o); a2 = B + o; o += len(c)
fond = bgr(HERBE) | 0x8000; k = 0
for p in range(0x131C00, 0x131E80, 4):
    if struct.unpack_from("<I", rom, p)[0] == 0x2669: struct.pack_into("<I", rom, p, fond); k += 1
print("couleur de fond :", k, "endroits ; code", hex(a1), hex(a2), "; libre a partir de", hex(o)); open(DST, "wb").write(rom)
print("sha1", hashlib.sha1(rom).hexdigest()); print("couleurs approchees :", [(r, c, q, n) for (r, c, q), n in ecarts.most_common(14)])

# ------------------------------------------------------------ apercu relu depuis la ROM produite
M2 = Monde(bytes(rom)); os.makedirs(VUES, exist_ok=True)
def palette2(a):
    p = m.palettes(a); q = M2.palettes(a); r = [rgb(c) for c in q]
    for i in range(8):
        r[i * 16] = HERBE
        if i >= 2: r[i * 16 + 8] = HERBE
    return r
G = [bytearray(2048 * 3) for _ in range(2048)]
for a_ in range(64):
    T, P = M2.tuiles(a_), palette2(a_); L0, L1 = (rendre(M2.carte(k, a_), T, P) for k in (0, 1))
    full = [b"".join(bytes(P[(q or p) & 127]) for p, q in zip(L0[y], L1[y])) for y in range(512)]
    if a_ in (0x2C, 0x03, 0x18, 0x1A, 0x13, 0x30, 0x00): png(os.path.join(VUES, f"zone_{a_:02X}.png"), 512, 512, full)
    for y in range(0, 512, 2):
        X = a_ % 8 * 256 * 3; G[a_ // 8 * 256 + y // 2][X:X + 768] = b"".join(full[y][3 * x:3 * x + 3] for x in range(0, 512, 2))
png(os.path.join(VUES, "monde_lumiere.png"), 2048, 2048, G)
