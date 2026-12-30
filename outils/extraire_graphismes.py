# By DexterZoo
"""Extrait les graphismes de The Minish Cap (Europe) en PNG.

Usage : python -I extraire_graphismes.py <rom.gba> <depot picori> <dossier sortie> [sprites|decors]
Le depot picori ne sert qu'a donner des noms lisibles (enums des fichiers .h).
"""
import json, os, re, struct, sys, zlib

ROM, PICORI, OUT = sys.argv[1:4]
QUOI = sys.argv[4] if len(sys.argv) > 4 else "tout"
rom = open(ROM, "rb").read()
assert rom[0xAC:0xB0] == b"BZMP", "ROM europeenne attendue"
N = len(rom)
u8 = lambda o: rom[o]
u16 = lambda o: struct.unpack_from("<H", rom, o)[0]
u32 = lambda o: struct.unpack_from("<I", rom, o)[0]
ptr = lambda o: u32(o) - 0x08000000
isptr = lambda v: 0x08000000 < v < 0x08000000 + N

# Tables de la version europeenne (kRomOffsets_EU de Picori, puis signatures verifiees).
GFX, GFXGROUPS, PALGROUPS = 0x5A23D0, 0x100204, 0x0FED88
OBJPAL, FRAMEOBJ, FRAMEOBJ_SIZE = 0x1329B4, 0x2F3460, 199561
FIXEDGFX, SPRITES, NSPRITES = 0x132180, 0x002A5C, 328
MAPDATA, HEADERS, TILESETS, ROOMMAPS, TILES = 0x323FEC, 0x11D95C, 0x101BC8, 0x1070E4, 0x1027F8
ENEMYDEFS, PROJDEFS, OBJDEFS, NPCDEFS = 0x0D2384, 0x13175C, 0x125ED0, 0x11422C
# EWRAM
MAPTOP, MAPBOTTOM = 0x0B650, 0x25EB0
SPECTOP, SPECBOTTOM = 0x02F00, 0x19EE0


def lz(o):
    if rom[o] != 0x10:
        raise ValueError(f"pas de bloc LZ77 a {o:#x}")
    size = u32(o) >> 8
    out, p = bytearray(), o + 4
    while len(out) < size:
        f = rom[p]; p += 1
        for b in range(7, -1, -1):
            if len(out) >= size: break
            if f >> b & 1:
                d = ((rom[p] & 15) << 8 | rom[p + 1]) + 1; n = (rom[p] >> 4) + 3; p += 2
                for _ in range(n): out.append(out[-d])
            else:
                out.append(rom[p]); p += 1
    return bytes(out[:size])


def png(path, w, h, rows, pal, trans=None):
    """PNG indexe 8 bits. trans : ensemble d'index transparents."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    data = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
    data += ch(b"PLTE", b"".join(bytes(c) for c in pal))
    if trans:
        data += ch(b"tRNS", bytes(0 if i in trans else 255 for i in range(max(trans) + 1)))
    data += ch(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 6)) + ch(b"IEND", b"")
    open(path, "wb").write(data)


def rgb(c):
    f = lambda v: v << 3 | v >> 2
    return (f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31))


def enum(fichier, debut, fin=None):
    """Noms d'un enum C, avec la branche EU des #if."""
    t = open(os.path.join(PICORI, "include", fichier), encoding="utf-8", errors="replace").read()
    t = t[t.index(debut):]; t = t[t.index("{") + 1:t.index("}")]
    t = re.sub(r"#if !defined\(EU\).*?#endif", "", t, flags=re.S)
    t = re.sub(r"/\*.*?\*/|//[^\n]*|#[^\n]*", "", t, flags=re.S)
    noms, v = {}, 0
    for e in t.split(","):
        e = e.strip()
        if not e: continue
        m = re.match(r"(\w+)\s*(?:=\s*(\w+))?", e)
        if m.group(2):
            try: v = int(m.group(2), 0)
            except ValueError: pass
        noms.setdefault(v, m.group(1)); v += 1
    return noms


class Etat:
    """Memoire video et palettes, remplies comme le ferait le jeu."""
    def __init__(s):
        s.vram, s.ew, s.pal = bytearray(0x18000), bytearray(0x40000), [0] * 512

    def ecrire(s, dest, data):
        if 0x06000000 <= dest < 0x06018000: m, o = s.vram, dest - 0x06000000
        elif 0x02000000 <= dest < 0x02040000: m, o = s.ew, dest - 0x02000000
        else: return
        n = min(len(data), len(m) - o)
        m[o:o + n] = data[:n]

    def palettes(s, g):
        o = ptr(PALGROUPS + 4 * g)
        while True:
            v = u32(o); n = (v >> 24 & 15) or 16; d = v >> 16 & 0xFF
            for i in range(n * 16):
                if d * 16 + i < 512: s.pal[d * 16 + i] = u16(GFX + (v & 0xFFFF) * 32 + 2 * i)
            if not v >> 31: return
            o += 4

    def gfx(s, g):
        o = ptr(GFXGROUPS + 4 * g)
        while True:
            a, d, n = u32(o), u32(o + 4), u32(o + 8); c = a >> 24 & 15
            if c == 13: return
            if c in (7, 14, 15, 3):  # 3 = francais ; 14 et 15 = versions non anglaises
                src = GFX + (a & 0xFFFFFF)
                s.ecrire(d, lz(src) if n >> 31 else rom[src:src + n])
            if not a >> 31: return
            o += 12

    def carte(s, o):
        while True:
            a, d, n = u32(o), u32(o + 4), u32(o + 8)
            if d:
                src = MAPDATA + (a & 0x7FFFFFFF)
                s.ecrire(d, lz(src) if n >> 31 else rom[src:src + n])
            else:
                s.palettes(a & 0xFFFF)
            if not a >> 31: return
            o += 12


def commun():
    e = Etat()
    for g in (16, 23, 25, 27): e.gfx(g)
    for g in (11, 12): e.palettes(g)
    return e


# ---------------------------------------------------------------- sprites
def lignes_tuile(data, t, base):
    """8 lignes de 8 pixels (0 = transparent, sinon base + couleur), ou None si hors donnees."""
    o = t * 32
    if o < 0 or o + 32 > len(data): return None
    r = []
    for y in range(8):
        l = []
        for b in data[o + 4 * y:o + 4 * y + 4]:
            l += [b & 15, b >> 4]
        r.append(l)
    return [[base + c if c else 0 for c in l] for l in r]


_offs = sorted({u32(FRAMEOBJ + 4 * i) for i in range(1, NSPRITES)})
def compositions(si):
    """Liste des compositions (morceaux) de chaque image du sprite."""
    o = u32(FRAMEOBJ + 4 * si)
    if not 0 < o < FRAMEOBJ_SIZE: return []
    fin = next((x for x in _offs if x > o), FRAMEOBJ_SIZE)
    res, i = [], 0
    while o + 4 * i + 4 <= fin and i < 255:
        d = u32(FRAMEOBJ + o + 4 * i)
        if d >= FRAMEOBJ_SIZE: break
        fin = min(fin, d) if d > o else fin
        if o + 4 * i + 4 > fin: break
        n = rom[FRAMEOBJ + d]; p = FRAMEOBJ + d + 1
        res.append([struct.unpack_from("<bbBBB", rom, p + 5 * k) for k in range(n)])
        i += 1
    return res


TAILLES = {0: [(8, 8), (16, 16), (32, 32), (64, 64)], 1: [(16, 8), (32, 8), (32, 16), (64, 32)],
           2: [(8, 16), (8, 32), (16, 32), (32, 64)]}


def animations(si, nb):
    t = ptr(SPRITES + 16 * si); res = []
    if t < 0: return res
    while len(res) < 400 and isptr(u32(t)):
        o = ptr(t); a = []
        if o >= t: break
        while len(a) < 256:
            f, dur, reg, x = rom[o:o + 4]; o += 4
            a.append({"image": f, "duree": dur, "miroirH": bool(reg & 0x40), "miroirV": bool(reg & 0x80)})
            if x & 0x80: break
        res.append({"images": a, "boucle_vers": max(0, len(a) - rom[o])})
        t += 4
    return res


def palette_objet(st, pid):
    """Palettes (listes de 16 couleurs) d'un identifiant de palette d'objet."""
    if pid <= 5: return [st.pal[(16 + pid) * 16:(17 + pid) * 16]]
    if pid < 0x15: return [st.pal[(pid - 6) * 16:(pid - 5) * 16]]
    if pid == 0x15: return [[st.pal[0x3C]] * 16]
    v = u32(OBJPAL + 4 * (pid - 0x16))
    return [[u16(GFX + (v & 0xFFFFFF) + 32 * k + 2 * i) for i in range(16)] for k in range((v >> 24 & 15) or 1)]


def planche(st, chemin, si, pid, mode, gfx):
    """mode : fixe (gfx = index), vram (gfx = tuile de base), echange (tuiles du sprite)."""
    comps = compositions(si)
    if not comps: return None
    frames, tuiles = ptr(SPRITES + 16 * si + 4), ptr(SPRITES + 16 * si + 8)
    base, src = 0, None
    if mode == "fixe" and gfx:
        v = u32(FIXEDGFX + 4 * gfx); o = GFX + (v & 0xFFFFFC)
        src = lz(o) if v & 1 else rom[o:o + (v >> 24 & 0x7F) * 0x200]
    elif mode == "vram":
        src, base = bytes(st.vram[0x10000:]), gfx
    pals = palette_objet(st, pid)
    # palettes 0-5 : communes du jeu ; 6 et suivantes : celles de l'entite
    couleurs = list(st.pal[256:512])
    for k, p in enumerate(pals[:10]): couleurs[(6 + k) * 16:(7 + k) * 16] = p
    images, manquants = [], 0
    for i, c in enumerate(comps):
        s, b = src, base
        if frames > 0:
            nt, _, prem = struct.unpack_from("<BBH", rom, frames + 4 * i)
            if nt and tuiles > 0 and frames + 4 * i < tuiles:
                s, b = rom[tuiles + prem * 32:tuiles + (prem + nt) * 32], 0
        if s is None: s = b""
        px = {}
        for x, y, f, lo, hi in reversed(c):
            forme = f >> 6
            if forme == 3: continue
            w, h = TAILLES[forme][f >> 4 & 3]
            t = b + lo + ((hi & 3) << 8); add = hi >> 4
            ps = add if f & 1 else 6 + add
            for ty in range(h // 8):
                for tx in range(w // 8):
                    l = lignes_tuile(s, t + ty * (w // 8) + tx, ps % 16 * 16)
                    if l is None: manquants += 1; continue
                    for yy in range(8):
                        for xx in range(8):
                            v = l[yy][xx]
                            if v:
                                X, Y = tx * 8 + xx, ty * 8 + yy
                                if f & 4: X = w - 1 - X
                                if f & 8: Y = h - 1 - Y
                                px[x + X, y + Y] = v
        images.append(px)
    pts = [p for i in images for p in i]
    if not pts: return None
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts) + 1
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts) + 1
    w, h = x1 - x0, y1 - y0
    col = max(1, min(len(images), 1024 // w, 16)); lig = -(-len(images) // col)
    buf = [bytearray(w * col) for _ in range(h * lig)]
    for i, im in enumerate(images):
        ox, oy = i % col * w - x0, i // col * h - y0
        for (x, y), v in im.items(): buf[oy + y][ox + x] = v
    png(chemin + ".png", w * col, h * lig, buf, [rgb(c) for c in couleurs], {0})
    info = {"sprite": si, "palette_objet": pid, "cellule": [w, h], "origine": [-x0, -y0], "colonnes": col,
            "nombre_images": len(images), "images_vides": [i for i, p in enumerate(images) if not p],
            "tuiles_manquantes": manquants, "animations": animations(si, len(images))}
    json.dump(info, open(chemin + ".json", "w", encoding="utf-8"), indent=1)
    return info


def sprites():
    st = commun(); vus, bilan = {}, []
    nomsprite = enum("definitions.h", "typedef enum {\n    SPRITE_0")

    def faire(cat, id_, forme, nom, si, pid, mode, gfx):
        if not 0 < si < NSPRITES: return
        cle = (si, pid, mode, gfx)
        fich = f"{id_:02X}_{nom}" + (f"_{forme:02d}" if forme is not None else "")
        if cle in vus: bilan.append((cat, fich, "identique a " + vus[cle])); return
        try: r = planche(st, os.path.join(OUT, "sprites", cat, fich), si, pid, mode, gfx)
        except (ValueError, IndexError, struct.error) as e: bilan.append((cat, fich, f"ERREUR {e}")); return
        if r:
            vus[cle] = cat + "/" + fich
            bilan.append((cat, fich, f"{r['nombre_images']} images" + (f", {r['tuiles_manquantes']} tuiles manquantes" if r["tuiles_manquantes"] else "")))
        else: bilan.append((cat, fich, "vide"))

    for si in range(1, 10): faire("link", si, None, "link", si, 0x16, "echange", 0)  # 0x16 = tunique verte

    def formes(debut, taille, estmulti, borne):
        """Entrees d'une table, en depliant les sous-tables."""
        subs = sorted({ptr(debut + taille * i + 4) for i in range(borne) if estmulti(debut + taille * i)} | {debut})
        for i in range(borne):
            o = debut + taille * i
            if estmulti(o):
                p = ptr(o + 4); fin = next((x for x in subs if x > p), p + taille * 64)
                for k in range(min(64, (fin - p) // taille)): yield i, k, p + taille * k
            else: yield i, None, o

    ennemis, projs = enum("enemy.h", "enum {\n    /*0x00*/"), enum("projectile.h", "typedef enum")
    for cat, deb, noms in (("ennemis", ENEMYDEFS, ennemis), ("projectiles", PROJDEFS, projs)):
        n = max(k for k, v in noms.items() if "COUNT" not in v) + 1
        for i, k, o in formes(deb, 16, lambda o: u16(o) == 0xFFFF, n):
            g = u16(o)
            mode, g = ("vram", g & 0x3FF) if g & 0x8000 else ("echange", 0) if g & 0x4000 else ("fixe", g)
            faire(cat, i, k, noms.get(i, "inconnu").lower(), u16(o + 8) & 0xFFF, u16(o + 2), mode, g)
    for cat, deb, noms in (("objets", OBJDEFS, enum("object.h", "typedef enum")), ("pnj", NPCDEFS, enum("npc.h", "enum NPC"))):
        n = max(k for k, v in noms.items() if "COUNT" not in v) + 1
        for i, k, o in formes(deb, 8, lambda o: rom[o] & 3 >= 2, n):
            if rom[o] & 3 == 0: continue
            g = u16(o + 2); mode = {1: "echange", 2: "vram"}.get(g >> 10 & 3, "fixe")
            faire(cat, i, k, noms.get(i, "inconnu").lower(), u16(o + 6) & 0x3FF, u16(o + 4) & 0x3FF, mode, g & 0x3FF)
    open(os.path.join(OUT, "sprites", "bilan.txt"), "w", encoding="utf-8").write("\n".join("\t".join(b) for b in bilan))
    print("sprites :", sum("images" in b[2] for b in bilan), "planches,", sum("identique" in b[2] for b in bilan), "doublons,",
          sum(b[2] == "vide" for b in bilan), "vides,", sum("manquantes" in b[2] for b in bilan), "incompletes,",
          sum("ERREUR" in b[2] for b in bilan), "erreurs")


# ---------------------------------------------------------------- decors
class Rendu:
    def __init__(s, vram, charbase): s.v, s.b, s.c = vram, charbase, {}
    def tuile(s, e):
        r = s.c.get(e)
        if r is None:
            o, p = s.b + (e & 0x3FF) * 32, (e >> 12) * 16; r = []
            for y in range(8):
                l = []
                for b in s.v[o + 4 * y:o + 4 * y + 4]: l += [b & 15, b >> 4]
                if e & 0x400: l.reverse()
                r.append(bytes(p + c if c else 0 for c in l))
            if e & 0x800: r.reverse()
            s.c[e] = r
        return r


def image(cases, larg, rendu):
    """cases : lignes d'entrees de tuiles 8x8."""
    out = []
    for l in cases:
        t = [rendu.tuile(e) for e in l]
        for y in range(8): out.append(b"".join(x[y] for x in t))
    return out


def decors():
    noms = enum("area.h", "typedef enum {\n    AREA_MINISH_WOODS"); bilan = []; faits = set()
    salles = open(os.path.join(PICORI, "include", "roomid.h"), encoding="utf-8").read()
    nomsalle, zone, n = {}, None, 0
    for l in salles.splitlines():
        if m := re.match(r"\s*// (AREA_\w+)", l): zone, n = m.group(1), 0
        elif (m := re.match(r"\s*(ROOM_\w+)", l)) and zone: nomsalle[zone, n] = m.group(1); n += 1
    for a in range(0x90):
        h, ts, rm, ti = (ptr(t + 4 * a) for t in (HEADERS, TILESETS, ROOMMAPS, TILES))
        if min(h, ts, rm) <= 0: continue
        zn = noms.get(a, f"AREA_{a:02X}"); dz = os.path.join(OUT, "decors", f"{a:02X}_{zn[5:].lower()}")
        for r in range(64):
            mx, my, w, hh, tid = struct.unpack_from("<5H", rom, h + 10 * r)
            if mx == 0xFFFF: break
            nom = f"{r:02d}_" + nomsalle.get((zn, r), "salle").replace("ROOM_", "").replace(zn[5:] + "_", "").lower()
            if not w or tid == 0xFFFF or not isptr(u32(rm + 4 * r)) or not isptr(u32(ts + 4 * tid)): continue
            try:
                e = commun(); e.pal[0] = 0
                e.carte(ptr(ts + 4 * tid))
                if ti > 0: e.carte(ti)
                e.carte(ptr(rm + 4 * r))
            except (ValueError, IndexError, struct.error) as x:
                bilan.append(f"{zn}\t{nom}\tERREUR {x}"); continue
            W, H = min(64, w // 16), min(64, hh // 16)
            eu = lambda o, n: struct.unpack_from(f"<{n}H", e.ew, o)
            bas, haut = Rendu(e.vram, 0), Rendu(e.vram, 0x4000)
            pal = [rgb(c) for c in e.pal[:256]]
            # tuiles 16x16 du decor (une planche par jeu de tuiles)
            special = eu(MAPBOTTOM + 4, 1)[0] == 0xFFFF
            if not special and tid not in faits_zone(faits, a):
                faits.add((a, tid))
                for nm, base, rd in (("bas", MAPBOTTOM, bas), ("haut", MAPTOP, haut)):
                    st = eu(base + 0x7004, 0x2000)
                    c = [[st[(ly * 32 + x) * 4 + dy * 2 + dx] for x in range(32) for dx in (0, 1)] for ly in range(64) for dy in (0, 1)]
                    png(os.path.join(dz, f"tuiles_{tid:02d}_{nm}.png"), 512, 1024, image(c, 512, rd), pal, {0})
            couches, donnees = [], []
            for base, spec, rd in ((MAPBOTTOM, SPECBOTTOM, bas), (MAPTOP, SPECTOP, haut)):
                if special:
                    # ecrans de 32x32 tuiles : gauche, droite, bas, bas droite
                    src = eu(spec, 0x1000); c = [[0] * 128 for _ in range(128)]; o = 0
                    blocs = [(0, 0)] + ([(32, 0)] if w > 255 else []) + ([(0, 32)] if hh > 255 else []) + ([(32, 32)] if w > 255 and hh > 255 else [])
                    for bx, by in blocs:
                        for y in range(32): c[by + y][bx:bx + 32] = src[o:o + 32]; o += 32
                    c = [l[:W * 2] for l in c[:H * 2]]
                else:
                    md = eu(base + 4, W * H); st = eu(base + 0x7004, 0x2000)
                    md = [m if m < 2048 else 0 for m in md]; donnees.append(md)
                    c = [[st[md[y * W + x] * 4 + dy * 2 + dx] for x in range(W) for dx in (0, 1)] for y in range(H) for dy in (0, 1)]
                couches.append(image(c, W * 16, rd))
            b, t = couches
            tr = bytes([0]) + bytes([255]) * 255
            comp = [bytes(q or p for p, q in zip(lb, lt)) if any(lt) else lb for lb, lt in zip(b, t)]
            png(os.path.join(dz, nom + ".png"), W * 16, H * 16, comp, pal)
            if not special and any(any(l) for l in t):
                png(os.path.join(dz, "couches", nom + "_bas.png"), W * 16, H * 16, b, pal, {0})
                png(os.path.join(dz, "couches", nom + "_haut.png"), W * 16, H * 16, t, pal, {0})
            if not special: tmx(os.path.join(dz, nom + ".tmx"), W, H, tid, donnees)
            bilan.append(f"{zn}\t{nom}\t{W*16}x{H*16}" + ("\tecran fixe" if special else ""))
    open(os.path.join(OUT, "decors", "bilan.txt"), "w", encoding="utf-8").write("\n".join(bilan))
    print("decors :", len(bilan), "salles,", sum("ERREUR" in b for b in bilan), "erreurs,", sum("fixe" in b for b in bilan), "ecrans fixes,", len(faits), "jeux de tuiles")


def faits_zone(f, a): return {t for z, t in f if z == a}


def tmx(path, W, H, tid, donnees):
    """Carte lisible par l'editeur Tiled."""
    s = f'<?xml version="1.0" encoding="UTF-8"?>\n<map version="1.10" orientation="orthogonal" renderorder="right-down" width="{W}" height="{H}" tilewidth="16" tileheight="16" infinite="0">\n'
    for g, nm in ((1, "bas"), (2049, "haut")):
        s += f' <tileset firstgid="{g}" name="{nm}" tilewidth="16" tileheight="16" tilecount="2048" columns="32"><image source="tuiles_{tid:02d}_{nm}.png" width="512" height="1024"/></tileset>\n'
    for i, (g, nm, d) in enumerate(zip((1, 2049), ("bas", "haut"), donnees), 1):
        s += f' <layer id="{i}" name="{nm}" width="{W}" height="{H}"><data encoding="csv">\n' + ",\n".join(",".join(str(v + g) for v in d[y * W:(y + 1) * W]) for y in range(H)) + "\n</data></layer>\n"
    open(path, "w", encoding="utf-8").write(s + "</map>\n")


if QUOI in ("tout", "sprites"): sprites()
if QUOI in ("tout", "decors"): decors()
