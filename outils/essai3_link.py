# By DexterZoo
"""Essai 3 : Link de Minish Cap dessine d'un bloc (32x32) dans A Link to the Past (GBA, Europe).

Usage : python outils/essai3_link.py <alttp_eu.gba> <minishcap_eu.gba> <essai2.gba> <sortie.gba> <dossier apercus>
L'essai 2 fournit la feuille de Link a l'ancien format (menus, carte, second joueur).

Correctifs de code (adresses ALTTP EU) :
  080A6398 fin du placement de Link  -> remplace tete + corps par un objet 32x32
  080A7990 fin de l'envoi des tuiles -> envoie l'image de la pose en 0x06016000
  0813213C fin de l'init des palettes -> palettes de Minish Cap sans l'eclaircissement du jeu
"""
import hashlib, json, os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm_thumb import Asm, crochet
import poses_alttp as PA

SRC, MC, E2, DST, VUES = sys.argv[1:6]
orig = open(SRC, "rb").read(); mc = open(MC, "rb").read(); e2 = open(E2, "rb").read()
assert hashlib.sha1(orig).hexdigest() == "3bb7f97ada7d60d8d334b271084effd1db853b32"
assert hashlib.sha1(mc).hexdigest() == "cff199b36ff173fb6faf152653d1bccf87c26fb7"
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERM = list(range(16)); PERM[7], PERM[13] = 13, 7
RESTE = [0, 14, 9, 11, 13, 15, 8, 1, 9, 3, 4, 4, 5, 12, 10, 6]
OX, OY = -8, -6            # coin de l'image 32x32 par rapport a la position de Link
LAPIN = {"Z5", "Z7"} | {f"AA{i}" for i in range(7)}


# ------------------------------------------------------------ dessins de Minish Cap
def lire(p):
    d = open(p, "rb").read(); o, idat = 8, b""
    while o < len(d):
        n, t = struct.unpack(">I4s", d[o:o + 8]); x = d[o + 8:o + 8 + n]; o += 12 + n
        if t == b"IHDR": w, h = struct.unpack(">II", x[:8])
        if t == b"PLTE": pal = [tuple(x[i:i + 3]) for i in range(0, len(x), 3)]
        if t == b"IDAT": idat += x
    r = zlib.decompress(idat); return [r[i * (w + 1) + 1:(i + 1) * (w + 1)] for i in range(h)], pal


planches = {}
def dessin(s, i, miroir=False, tout=False):
    if s not in planches:
        b = os.path.join(ICI, "assets", "sprites", "link", f"{s:02d}_link"); planches[s] = (json.load(open(b + ".json")), *lire(b + ".png"))
    j, px, pal = planches[s]; w, h = j["cellule"]; ox, oy = j["origine"]; X, Y = i % j["colonnes"] * w, i // j["colonnes"] * h
    r = {}
    for y in range(h):
        for x in range(w):
            v = px[Y + y][X + x]
            if not v: continue
            if v >> 4 != 6:
                if not tout: continue
                c = pal[v]; v = 1 + min(range(15), key=lambda k: sum((a - b) ** 2 for a, b in zip(pal[97 + k], c)))
            r[(ox - 1 - x if miroir else x - ox), y - oy] = PERM[v & 15]
    return r


# ------------------------------------------------------------ quelle image pour quelle pose
# (action, {direction: [images]}) ; les images de cote regardent a gauche dans Minish Cap. Premier trouve, premier servi.
def tour(s, bas=None, haut=None, cote=None): return {k: [None if i is None else (s, i) for i in v] for k, v in (("down", bas), ("up", haut), ("cote", cote)) if v}
REGLES = [
 ("Stand", tour(1, [0], [2], [1])),
 ("Walk", tour(1, [7, 8, 10, 11, 12, 13, 15, 16], [27, 28, 30, 31, 32, 33, 35, 36], [17, 18, 19, 21, 22, 23, 24, 26])),
 ("Attack", tour(1, [107, 107, 108, 108, 109, 110, 111, 113, 113], [131, 131, 133, 133, 134, 135, 136, 137, 137], [119, 119, 120, 120, 121, 122, 123, 124, 125])),
 ("Sword charge strafe", tour(1, [142, 143, 144, 142, 145, 146], [152, 153, 154, 152, 155, 156], [147, 148, 150])),
 ("Dash", tour(1, [142, 143, 144, 142, 145, 146], [152, 153, 154, 152, 155, 156], [147, 148, 150])),
 ("Push", tour(3, [3, 4, 5, 3, 7, 8], [37, 38, 39, 37, 41, 42], [20, 21, 22])),
 ("Tall grass", tour(1, [0, 9, 10, 0, 14, 15], [2, 29, 30, 2, 34, 35], [1, 19, 21])),
 ("Carry", tour(3, [55, 79, 80, 55, 84, 85], [73, 99, 100, 73, 104, 105], [64, 89, 90])),
 ("Lift", tour(3, [51, 52, 53, 53, 54, 55], [69, 70, 71, 71, 72, 73], [60, 61, 62, 62, 63, 64])),
 ("Grab", tour(3, [1, 10, 10, 10], [35, 43, 43, 43], [18, 26, 26, 26])),
 ("Spin attack", {"cote": [(1, 168)] * 3 + [None] * 9, "down": [(1, 108), (1, 107), (1, 108), (1, 166)], "up": [(1, 133), (1, 131), (1, 133), (1, 170)]}),
 ("Bow", tour(2, [None, 3, 4, 3], [None, 15, 16, 15], [None, 9, 10, 9])),
 ("Bonk", tour(3, [160], [180], [170])),
 ("Rod", {"down": [(3, 57), (1, 110), (1, 113)], "up": [(3, 74), (1, 134), (1, 135)], "cote": [(3, 65), (1, 121), (1, 122)]}),
 ("Hammer", {"down": [(3, 57), (1, 110), (1, 113)], "up": [(3, 74), (1, 134), (1, 135)], "cote": [(3, 65), (1, 121), (1, 122)]}),
 ("Powder", tour(1, [107, 108, 110, 113], [131, 133, 134, 137], [119, 120, 121, 124])),
 ("Boomerang", {"down": [(1, 108), (1, 110)], "up": [(3, 74), (1, 134)], "cote": [(3, 65), (1, 121)]}),
 ("Hookshot", tour(1, [110], [134], [121])),
 ("Poke", {"down": [(1, 107), (1, 110), (1, 107)], "up": [(1, 137), (1, 134), (1, 137)], "cote": [(1, 119), (1, 122), (1, 124)]}),
 ("Shovel", {"cote": [(3, 66), (3, 67), (1, 126)]}),
 ("Cane", {"cote": [(1, 119), (3, 64), (1, 121)], "down": [(1, 107), (2, 228), (1, 110)], "up": [(1, 131), (3, 74), (1, 134)]}),
 ("Swim", tour(2, [61, 62, 63, 64], [77, 78, 79, 80], [69, 70, 71, 72])),
 ("Tread water", tour(2, [57, 58], [73, 74], [65, 66])),
]
# actions sans direction, ou poses donnees une par une : (planche, image, miroir, decalage y)
SEULES = {
 ("Fall", "right"): [(1, 100, 0, 15), (1, 101, 0, 15), (1, 102, 0, 15)], ("Death", "right"): {12: (2, 98), 13: (2, 100)},
 ("Item get", "right"): [(2, 228)], ("Crystal get", "right"): [(1, 87)], ("Boss kill", "right"): [(2, 228)], ("File select", "right"): [(2, 228)],
 ("Read book", "right"): [(1, 2)], ("Awake", "right"): [(2, 57, 0, 14)],
 ("Prayer", "right"): [(3, 168), (3, 167), (3, 166), (3, 166)],
 ("Tree pull", "right"): {2: (2, 190), 3: (2, 192)},
 ("Quake", "right"): {11: (3, 54)}, ("Ether", "right"): {9: (2, 229)}, ("Bombos", "right"): {9: (2, 228)},
 ("Walk upstairs (1F)", "middle"): {9: (1, 29), 10: (1, 30), 11: (1, 31)}, ("Walk upstairs (2F)", "middle"): {3: (1, 18, 1), 4: (1, 19, 1), 5: (1, 21, 1)},
 ("Walk downstairs (2F)", "middle"): {9: (1, 34, 1), 10: (1, 35, 1), 11: (1, 36, 1)}, ("Walk downstairs (1F)", "middle"): {2: (1, 21), 3: (1, 18), 4: (1, 19)},
 ("Bug net", "right"): {2: (1, 166), 6: (1, 170)},
}
# poses que seul le numero permet d'identifier (rangee du code, voir poses_alttp.py)
NUMEROS = {16: (1, 131), 20: (1, 107), 48: (1, 134), 59: (1, 100, 0, 15), 60: (1, 101, 0, 15), 61: (1, 102, 0, 15), 63: (3, 180), 64: (3, 160), 65: (3, 170), 66: (3, 170, 1),
           67: (3, 74), 70: (3, 57), 73: (3, 65), 76: (3, 65, 1), 106: (1, 107, 1), 111: (1, 131, 1), 125: (3, 168), 128: (3, 166), 163: (3, 74), 167: (3, 65), 168: (3, 65, 1),
           169: (2, 131), 170: (2, 132, 0, 20, 1), 171: (2, 133), 172: (2, 134, 0, 20, 1), 228: (3, 42), 233: (3, 8), 240: (1, 0), 241: (3, 1), 255: (3, 10),
           117: (1, 142), 204: (3, 168), 205: (1, 0), 272: (2, 98), 273: (2, 100), 276: (2, 84, 0, 14), 279: (3, 43), 299: (2, 190), 302: (2, 194)}

act, _ = PA.actions(os.path.join(ICI, "donnees", "poses_link_spritesomething.json"), orig)
choix = dict(NUMEROS)
for a, dirs in REGLES:
    for j, l in act.items():
        if j in choix: continue
        for (aa, d, n) in l:
            im = dirs.get("cote" if d in ("left", "right") else d, []) if aa == a else []
            if n < len(im) and im[n]: choix[j] = (*im[n], d == "right"); break
for (a, d), im in SEULES.items():
    im = im if isinstance(im, dict) else dict(enumerate(im))
    for j, l in act.items():
        if j in choix: continue
        for (aa, dd, n) in l:
            if (aa, dd) == (a, d) and n in im: choix[j] = im[n]; break

# ------------------------------------------------------------ images 32x32
tab = PA.table(orig); utiles = set(PA.r2_vers_j(orig))
def ancien(j, d=orig):
    """Assemblage d'origine, en coordonnees de Link."""
    r = {}; p = tab[j]
    for m, X, Y in ((p["corps"], 0, 8), (p["tete"], p["x"], p["y"])):
        if not m: continue
        off, fh, fv = m
        for y in range(16):
            for x in range(16):
                t = off // 32 + y // 8 * 16 + x // 8; v = d[PA.FEUILLE + (t * 32 + y % 8 * 4 + x % 8 // 2) % 0x8000] >> 4 * (x & 1) & 15
                if v: r[X + (15 - x if fh else x), Y + (15 - y if fv else y)] = v
    return r

images, bilan, coupes = {}, {}, 0
for j in range(PA.NJ):
    if tab[j]["tete"] is None and tab[j]["corps"] is None: continue
    if j in choix:
        s, i, *k = choix[j]; k = k + [0, 20, 0][len(k):]
        im = {(x + 8, y + k[1]): v for (x, y), v in dessin(s, i, bool(k[0]), bool(k[2])).items()}; bilan[j] = "mc"
    else:
        cases = {PA.case(m[0]) for m in (tab[j]["tete"], tab[j]["corps"]) if m}
        lap = bool(cases & LAPIN); im = {p: v if lap else PERM[RESTE[v]] for p, v in ancien(j).items()}; bilan[j] = "lapin" if lap else "recolorie"
    dehors = [p for p in im if not (0 <= p[0] - OX < 32 and 0 <= p[1] - OY < 32)]
    if dehors: coupes += 1; print("pose", j, "depasse de", len(dehors), "pixels")
    images[j] = im

def octets(im):
    b = bytearray(512)
    for (x, y), v in im.items():
        x -= OX; y -= OY
        if 0 <= x < 32 and 0 <= y < 32: b[y // 8 * 128 + x // 8 * 32 + y % 8 * 4 + x % 8 // 2] |= v << 4 * (x & 1)
    return bytes(b)

# ------------------------------------------------------------ epee et bouclier (cases 16x16)
def lz77(d, o):
    n = struct.unpack_from("<I", d, o)[0] >> 8; out, p = bytearray(), o + 4
    while len(out) < n:
        f = d[p]; p += 1
        for b in range(7, -1, -1):
            if len(out) >= n: break
            if f >> b & 1:
                q = ((d[p] & 15) << 8 | d[p + 1]) + 1; k = (d[p] >> 4) + 3; p += 2
                for _ in range(k): out.append(out[-q])
            else: out.append(d[p]); p += 1
    return bytes(out)

def arme(s, pid, i, fv=False, fh=False):
    b = os.path.join(ICI, "assets", "sprites", "armes", f"{s}_{pid}"); j = json.load(open(b + ".json")); px, pal = lire(b + ".png"); w, h = j["cellule"]
    X, Y = i % j["colonnes"] * w, i // j["colonnes"] * h; r = {(x, y): px[Y + y][X + x] & 15 for y in range(h) for x in range(w) if px[Y + y][X + x]}
    x0, x1 = min(q[0] for q in r), max(q[0] for q in r); y0, y1 = min(q[1] for q in r), max(q[1] for q in r)
    return {(x1 - x if fh else x - x0, y1 - y if fv else y - y0): v for (x, y), v in r.items()}

def cellule(d, tuile):
    r = {}
    for ty in range(2):
        for tx in range(2):
            for y in range(8):
                for x in range(8):
                    v = d[((tuile + ty * 16 + tx) * 32 + y * 4 + x // 2) % len(d)] >> 4 * (x & 1) & 15
                    if v: r[tx * 8 + x, ty * 8 + y] = v
    return r

centre = lambda l: (sum(q[0] for q in l) / len(l), sum(q[1] for q in l) / len(l))
def caler(im, cible, lx=16, ly=16):
    """Decale im pour poser le point d'accroche au meme endroit, puis le ramene dans la case."""
    (a, b), (c, e) = cible; dx, dy = round(c - a), round(e - b); xs, ys = [q[0] for q in im], [q[1] for q in im]
    dx = max(-min(xs), min(lx - 1 - max(xs), dx)) if max(xs) - min(xs) < lx else (lx - 1 - max(xs) - min(xs)) // 2
    dy = max(-min(ys), min(ly - 1 - max(ys), dy)) if max(ys) - min(ys) < ly else (ly - 1 - max(ys) - min(ys)) // 2
    return {(x + dx, y + dy): v for (x, y), v in im.items() if 0 <= x + dx < lx and 0 <= y + dy < ly}

EPEES = [(14, 1, {7, 8, 9}), (15, 2, {2, 3, 4}), (15, 0, {2, 3, 4}), (16, 4, {1, 2, 3, 4})]           # Smith, verte, rouge, Four Sword
POSES_EPEE = [(12, 0), (18, 1), (1, 1), (0, 0), (13, 0), (18, 1), (17, 0), (3, 1)]                     # image, retournee de haut en bas
T_EPEE = [(v - 0x8380) // 32 for v in struct.unpack_from("<8H", orig, 0x2A613C)]
f_epee, f_bouclier = lz77(orig, 0x2CFA58), lz77(orig, 0x2CFD7C)
# a partir de l'epee 2, le jeu recompose ses 12 colonnes (voir 081304E0)
f_epee2 = f_epee[0x180:0x200] + f_epee[0x400:0x500] + bytes(0x80) + f_epee[0x380:0x400] + f_epee[0x600:0x700] + bytes(0x80)
cellules_armes, vues_armes = [], []
for n, (s, pid, garde) in enumerate(EPEES):
    for v, (i, fv) in enumerate(POSES_EPEE):
        tu = T_EPEE[v] % 12 + T_EPEE[v] // 12 * 16; av = cellule(f_epee2 if n else f_epee, tu)
        if v == 2: av = {q: c for q, c in av.items() if q[1] < 8}
        if v == 3: av = {q: c for q, c in av.items() if q[1] < 8}
        if v in (0, 4): av = {q: c for q, c in av.items() if q[0] < 8}
        im = arme(s, pid, i, bool(fv)); g_av = [q for q, c in av.items() if c == 11]
        ap = caler(im, (centre([q for q, c in im.items() if c in garde]), centre(g_av or list(av))), 8 if v in (0, 4) else 16, 8 if v in (2, 3) else 16); cellules_armes.append(ap); vues_armes.append((n, av, ap))
BOUCLIERS = [(15, 12, 23), (15, 12, 23), (57, 70, 67)]                                                      # face, dos, cote
for n, l in enumerate(BOUCLIERS):
    base = [4, 10, 32][n]
    for v, i in enumerate(l):
        av = cellule(f_bouclier, base + 2 * v); im = arme(17, 1, i); ap = caler(im, (centre(list(im)), centre(list(av)) if av else (7, 7))); cellules_armes.append(ap); vues_armes.append((4 + n, av, ap))

def octets16(im):
    b = bytearray(128)
    for (x, y), v in im.items(): b[y // 8 * 64 + x // 8 * 32 + y % 8 * 4 + x % 8 // 2] |= v << 4 * (x & 1)
    return bytes(b)
from_pal = lambda pid: next(json.load(open(os.path.join(ICI, "assets", "sprites", "armes", "couleurs.json")))[k] for k in (str(pid),))

# ------------------------------------------------------------ construction de la ROM
rom = bytearray(e2); LIBRE = 0x6DB000; B = 0x08000000
assert set(orig[LIBRE:]) == {0xFF} and len(rom) == len(orig)
G, OAM, VRAM = 0x03002230, 0x03002780, 0x06016000
o_table = LIBRE; o_img = LIBRE + 4 * PA.NJ; o_img += -o_img % 16
ptrs, deja = [0] * PA.NJ, {}
for j, im in images.items():
    b = octets(im)
    if b not in deja: deja[b] = o_img; rom[o_img:o_img + 512] = b; o_img += 512
    ptrs[j] = B + deja[b]
struct.pack_into(f"<{PA.NJ}I", rom, o_table, *ptrs)
o_pal = o_img; pals = b""
for src in (0x1C0, 0x200, 0x1E0):       # normale, Nayru (bleue), Din (rouge)
    c = struct.unpack_from("<16H", mc, 0x5A23D0 + src); t = [0] * 16
    for i in range(1, 16): t[PERM[i]] = c[i]
    pals += struct.pack("<16H", *t)
rom[o_pal:o_pal + 96] = pals; o_armes = o_pal + 96
b_armes = b"".join(map(octets16, cellules_armes)); rom[o_armes:o_armes + len(b_armes)] = b_armes; o_bouc = o_armes + 32 * 128
o_parmes = o_armes + len(b_armes); p_armes = b"".join(struct.pack("<16H", *from_pal(e[1])) for e in EPEES); rom[o_parmes:o_parmes + 128] = p_armes
o_code = o_parmes + 128

# 1. placement : r7 = decalage dans la liste de sprites, r6 et r3 a r5 libres
a = Asm(B + o_code)
a.ldrc(6, G); a.ldrc(0, 0x1700); a.ldrb_r(0, 6, 0); a.cmpi(0, 12); a.bc("ne", "visible"); a.b("fin"); a.label("visible")          # Link invisible
a.ldrc(0, 0x03003E68); a.ldrb(0, 0); a.cmpi(0, 0); a.bc("eq", "affiche"); a.b("fin"); a.label("affiche")                              # clignotement, cape, porte
a.ldrc(0, 0x173C); a.ldrh_r(5, 6, 0); a.lsr(5, 5, 1); a.ldrc(0, PA.NJ); a.cmp(5, 0); a.bc("cs", "armes")
a.ldrc(0, B + o_table); a.lsl(1, 5, 2); a.ldr_r(0, 0, 1); a.cmpi(0, 0); a.bc("eq", "armes")        # pose sans image
a.lsr(4, 7, 2); a.lsl(4, 4, 3); a.ldrc(0, OAM); a.add(4, 4, 0)                                     # r4 = entree de la tete
a.ldrc(0, 0x96C); a.ldrh_r(0, 6, 0); a.lsr(0, 0, 12); a.ldrh(1, 4, 4); a.cmpi(0, 15); a.bc("ne", "attr")
a.ldrh(1, 4, 12)                                                                                    # tete absente : attributs du corps
a.label("attr")
a.lsr(1, 1, 10); a.lsl(1, 1, 10); a.movi(2, 0xC0); a.lsl(2, 2, 2); a.orr(1, 2); a.strh(1, 4, 4)    # tuile 0x300, meme palette et priorite
a.ldrc(0, 0x961); a.ldrb_r(0, 6, 0); a.ldrc(1, 0x97D); a.ldrb_r(1, 6, 1); a.sub(0, 0, 1); a.subi(0, -OY)
a.lsl(0, 0, 24); a.lsr(0, 0, 24); a.strh(0, 4, 0)                                                   # y - hauteur - 6, carre, 16 couleurs
a.ldrc(0, 0x960); a.ldrb_r(0, 6, 0); a.cmpi(0, 0xF0); a.bc("ls", "x")
a.movi(1, 1); a.lsl(1, 1, 8); a.sub(0, 0, 1)                                                        # sort par la gauche
a.label("x")
a.subi(0, -OX); a.lsl(0, 0, 23); a.lsr(0, 0, 23); a.movi(1, 2); a.lsl(1, 1, 14); a.orr(0, 1); a.strh(0, 4, 2)  # taille 32x32
a.movi(0, 0xA0); a.strh(0, 4, 8); a.movi(0, 0); a.strh(0, 4, 10); a.strh(0, 4, 12)                 # ancien corps cache
a.label("armes")
a.ldrc(0, 0x17E2); a.ldrh_r(4, 6, 0); a.lsr(4, 4, 2); a.lsl(4, 4, 3); a.ldrc(0, OAM); a.add(4, 4, 0); a.movi(5, 12)   # les 12 sprites de Link
a.label("sprite")
a.ldrh(0, 4, 4); a.lsl(1, 0, 22); a.lsr(1, 1, 22); a.ldrc(2, 0x3DF); a.and_(2, 1); a.subi(2, 5); a.cmpi(2, 2); a.bc("hi", "suivant")
a.movi(3, 14); a.cmpi(2, 2); a.bc("ne", "epee"); a.movi(3, 15)
a.label("epee")
a.lsl(3, 3, 12); a.ldrc(2, 0x2FF); a.add(1, 1, 2); a.orr(1, 3); a.movi(2, 0x0C); a.lsl(2, 2, 8); a.and_(0, 2); a.orr(0, 1); a.strh(0, 4, 4)
a.label("suivant")
a.addi(4, 8); a.subi(5, 1); a.bc("ne", "sprite")
# couleurs des armes (palettes de sprites 14 et 15), assombries comme le blanc de Link
a.ldrc(0, 0x0200233D); a.ldrb(4, 0); a.subi(4, 1); a.cmpi(4, 3); a.bc("ls", "niveau"); a.movi(4, 0)
a.label("niveau")
a.lsl(4, 4, 5); a.ldrc(0, B + o_parmes); a.add(4, 4, 0); a.ldrc(5, 0x02000FC0); a.movi(7, 32)
a.label("couleur")
a.cmpi(7, 16); a.bc("ne", "meme"); a.ldrc(4, B + o_parmes)                                           # bouclier : palette 1 de Minish Cap
a.label("meme")
a.ldrc(0, 0x02000EE0); a.ldrh(3, 0, 28); a.lsl(3, 3, 27); a.lsr(3, 3, 27)                             # niveau de lumiere, 0 a 31
a.ldrh(0, 4); a.cmpi(3, 31); a.bc("eq", "pret"); a.addi(3, 1)
a.lsl(1, 0, 27); a.lsr(1, 1, 27); a.mul(1, 3); a.lsr(1, 1, 5)
a.lsl(2, 0, 22); a.lsr(2, 2, 27); a.mul(2, 3); a.lsr(2, 2, 5); a.lsl(2, 2, 5); a.orr(1, 2)
a.lsl(2, 0, 17); a.lsr(2, 2, 27); a.mul(2, 3); a.lsr(2, 2, 5); a.lsl(2, 2, 10); a.orr(1, 2); a.add(0, 1, 1); a.lsr(0, 0, 1)
a.label("pret")
a.ldrh(1, 5); a.cmp(0, 1); a.bc("eq", "deja")
a.strh(0, 5); a.ldrc(1, G + 0x99B); a.movi(0, 1); a.strb(0, 1)                                       # demande l'envoi des palettes
a.label("deja")
a.addi(4, 2); a.addi(5, 2); a.subi(7, 1); a.bc("ne", "couleur")
a.label("fin")
a.pop([3]); a.mov(8, 3); a.pop([4, 5, 6, 7]); a.pop([0]); a.bx(0)
c1 = a.fin(); rom[o_code:o_code + len(c1)] = c1; a1 = B + o_code; o_code += len(c1)

# 2. envoi en memoire video, pendant le retour d'ecran
a = Asm(B + o_code)
a.ldrc(6, G); a.ldrc(0, 0x173C); a.ldrh_r(5, 6, 0); a.lsr(5, 5, 1); a.ldrc(0, PA.NJ); a.cmp(5, 0); a.bc("cs", "armes")
a.ldrc(0, B + o_table); a.lsl(1, 5, 2); a.ldr_r(4, 0, 1); a.cmpi(4, 0); a.bc("eq", "armes")
a.ldrc(5, VRAM); a.movi(7, 4)
a.label("rangee")
a.mov(0, 4); a.mov(1, 5); a.movi(2, 32); a.swi(0x0C); a.addi(4, 128); a.movi(0, 1); a.lsl(0, 0, 10); a.add(5, 5, 0); a.subi(7, 1); a.bc("ne", "rangee")
a.label("armes")
a.ldrc(0, 0x0200233D); a.ldrb(4, 0); a.subi(4, 1); a.cmpi(4, 3); a.bc("hi", "bouclier")
a.ldrc(0, 0x1742); a.ldrb_r(0, 6, 0); a.lsr(0, 0, 1); a.cmpi(0, 7); a.bc("hi", "bouclier")
a.lsl(4, 4, 3); a.add(4, 4, 0); a.lsl(4, 4, 7); a.ldrc(0, B + o_armes); a.add(4, 4, 0)
a.mov(0, 4); a.ldrc(1, VRAM + 0x80); a.movi(2, 16); a.swi(0x0C); a.addi(4, 64); a.mov(0, 4); a.ldrc(1, VRAM + 0x480); a.movi(2, 16); a.swi(0x0C)
a.label("bouclier")
a.ldrc(0, 0x0200233E); a.ldrb(4, 0); a.subi(4, 1); a.cmpi(4, 2); a.bc("hi", "fin")
a.ldrc(0, 0x1743); a.ldrb_r(0, 6, 0); a.lsr(0, 0, 1); a.cmpi(0, 2); a.bc("hi", "fin")
a.movi(1, 3); a.mul(4, 1); a.add(4, 4, 0); a.lsl(4, 4, 7); a.ldrc(0, B + o_bouc); a.add(4, 4, 0)
a.mov(0, 4); a.ldrc(1, VRAM + 0xC0); a.movi(2, 16); a.swi(0x0C); a.addi(4, 64); a.mov(0, 4); a.ldrc(1, VRAM + 0x4C0); a.movi(2, 16); a.swi(0x0C)
a.label("fin")
a.pop([4, 5, 6, 7]); a.pop([0]); a.bx(0)
c2 = a.fin(); rom[o_code:o_code + len(c2)] = c2; a2 = B + o_code; o_code += len(c2)

# 3. palettes sans eclaircissement
a = Asm(B + o_code)
a.mov(8, 3); a.mov(9, 4); a.mov(10, 5); a.ldrc(0, B + o_pal); a.ldrc(1, 0x02030160); a.movi(2, 24); a.swi(0x0C)
a.pop([4, 5, 6, 7]); a.pop([0]); a.bx(0)
c3 = a.fin(); rom[o_code:o_code + len(c3)] = c3; a3 = B + o_code; o_code += len(c3)

avant = {0xA6398: "08bc9846f0bc01bc", 0xA7990: "f0bc01bc00470000", 0x13213C: "9846a146aa46f0bc"}
for ad, attendu in avant.items(): assert rom[ad:ad + 8].hex() == attendu, (hex(ad), rom[ad:ad + 8].hex())
rom[0xA6398:0xA63A0] = crochet(a1); rom[0xA7990:0xA7998] = crochet(a2)
rom[0x13213C:0x132144] = struct.pack("<HHI", 0x4800, 0x4700, a3 | 1)      # passe par r0 : r3 sert encore

# morceaux annexes de la chute : deja compris dans l'image 32x32
for nom, x0, x1, y0, y1 in (("G1", 0, 16, 8, 16), ("H1", 0, 8, 0, 16)):
    l, k = ord(nom[0]) - 65, int(nom[1])
    for y in range(l * 16 + y0, l * 16 + y1):
        for x in range(k * 16 + x0, k * 16 + x1):
            p = PA.FEUILLE + (y // 8 * 16 + x // 8) * 32 + y % 8 * 4 + x % 8 // 2; rom[p] &= 0xF0 >> 4 * (x & 1)

open(DST, "wb").write(rom)
n = {k: sum(v == k and j in utiles for j, v in bilan.items()) for k in ("mc", "lapin", "recolorie")}
print("poses utilisees par le jeu :", n, "; images uniques", len(deja), "; libre a partir de", hex(o_code), "; coupees", coupes)
print("encore recoloriees :", [(j, act.get(j, ["?"])[0]) for j, v in bilan.items() if v == "recolorie" and j in utiles])
print("crochets ->", hex(a1), hex(a2), hex(a3), "; sha1", hashlib.sha1(rom).hexdigest())

# ------------------------------------------------------------ apercu, relu depuis la ROM produite
f = lambda v: v << 3 | v >> 2
def pal(d, o): r = [(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in struct.unpack_from("<16H", d, o)]; r[0] = (72, 152, 72); return r
P = pal(orig, 0x4395A8) + pal(rom, o_pal) + pal(orig, 0x439608)
liste = [j for j in sorted(images) if j in utiles]; C = 24; CW, CH = 34, 68
g = [bytearray(C * CW) for _ in range(-(-len(liste) // C) * CH)]
for i, j in enumerate(liste):
    X, Y = i % C * CW + 1, i // C * CH; lap = bilan[j] == "lapin"
    for (x, y), v in ancien(j).items():
        if 0 <= x - OX < 32 and 0 <= y - OY < 32: g[Y + y - OY][X + x - OX] = (32 if lap else 0) + v
    s = struct.unpack_from("<I", rom, o_table + 4 * j)[0] - B
    for y in range(32):
        for x in range(32):
            v = rom[s + y // 8 * 128 + x // 8 * 32 + y % 8 * 4 + x % 8 // 2] >> 4 * (x & 1) & 15
            if v: g[Y + 33 + y][X + x] = (32 if lap else 16) + v
os.makedirs(VUES, exist_ok=True); Z = 2; W, H = len(g[0]) * Z, len(g) * Z
ch = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
rows = b"".join((b"\0" + b"".join(bytes([v]) * Z for v in l)) * Z for l in g)
open(os.path.join(VUES, "poses_code.png"), "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 3, 0, 0, 0)) + ch(b"PLTE", b"".join(map(bytes, P))) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b""))

Z = 5; W, H = 11 * 18, 0; L = [[v for v in vues_armes if v[0] == n] for n in range(7)]; g = [bytearray(W) for _ in range(7 * 36)]
PA2 = [(72, 152, 72)] + [(i * 17,) * 3 for i in range(1, 16)]
lv = lambda c: tuple((c >> s & 31) << 3 | (c >> s & 31) >> 2 for s in (0, 5, 10))
for q, c in enumerate(struct.unpack_from("<8H", orig, 0x439A48)): PA2[8 + q] = lv(c)
for e in EPEES: PA2 += [lv(c) for c in from_pal(e[1])]
for n, l in enumerate(L):
    for k, (_, av, ap) in enumerate(l):
        for (x, y), v in av.items(): g[n * 36 + y][k * 18 + x] = v
        for (x, y), v in ap.items(): g[n * 36 + 17 + y][k * 18 + x] = 16 + 16 * (n if n < 4 else 0) + v
rows = b"".join((b"\0" + b"".join(bytes([v]) * Z for v in l)) * Z for l in g)
open(os.path.join(VUES, "armes.png"), "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W * Z, len(g) * Z, 8, 3, 0, 0, 0)) + ch(b"PLTE", b"".join(map(bytes, PA2))) + ch(b"IDAT", zlib.compress(rows)) + ch(b"IEND", b""))
