# By DexterZoo
"""Essai 1 : met les tetes du Link de Minish Cap dans A Link to the Past (GBA, Europe).

Usage : python injecter_link.py <alttp_eu.gba> <01_link.png> <sortie.gba> <apercu.png>
La ROM d'origine n'est jamais modifiee.
"""
import hashlib, struct, sys, zlib

SRC, PNG, DST, APERCU = sys.argv[1:5]
rom = bytearray(open(SRC, "rb").read())
assert hashlib.sha1(rom).hexdigest() == "3bb7f97ada7d60d8d334b271084effd1db853b32", "ALTTP & Four Swords (Europe) attendu"
origine = bytes(rom)
FEUILLE, PALETTES = 0x2A7F9C, 0x4395A8  # 32 Ko en 4bpp ; tuniques verte, bleue, rouge a la suite

# couleur Minish Cap -> couleur de la palette d'A Link to the Past (8 = cheveux, passes en blond)
COULEURS = {0: 0, 1: 7, 2: 7, 3: 11, 4: 11, 5: 12, 6: 11, 7: 12, 8: 3, 9: 8, 10: 14, 11: 3, 12: 13, 13: 4, 14: 1, 15: 5}
BLOND = 0x03FF
# image de la planche, premiere et derniere ligne de la tete, premiere colonne, miroir
TETES = {"face": (0, 17, 30, 6, False), "profil": (1, 18, 30, 8, True), "dos": (2, 18, 30, 6, False)}
CASES = {"profil": [(0, 0), (1, 7), (4, 2), (10, 3), (10, 4), (20, 1), (30, 4), (31, 2), (31, 3)],
         "face": [(0, 1), (0, 3), (0, 4), (0, 7), (4, 3), (10, 7), (20, 0), (24, 7), (31, 1)],
         "dos": [(0, 2), (4, 4), (10, 5), (20, 2)]}


def lire(p):
    d = open(p, "rb").read(); o, idat = 8, b""
    while o < len(d):
        n, t = struct.unpack(">I4s", d[o:o + 8]); x = d[o + 8:o + 8 + n]; o += 12 + n
        if t == b"IHDR": w, h = struct.unpack(">II", x[:8])
        if t == b"IDAT": idat += x
    r = zlib.decompress(idat)
    return [r[i * (w + 1) + 1:(i + 1) * (w + 1)] for i in range(h)]


def adresses(l, c):
    for ty in range(2):
        for tx in range(2):
            yield tx * 8, ty * 8, FEUILLE + ((l * 2 + ty) * 16 + c * 2 + tx) * 32


def case(d, l, c):
    b = [[0] * 16 for _ in range(16)]
    for X, Y, o in adresses(l, c):
        for y in range(8):
            for k in range(4):
                v = d[o + y * 4 + k]; b[Y + y][X + 2 * k], b[Y + y][X + 2 * k + 1] = v & 15, v >> 4
    return b


def ecrire(l, c, b):
    for X, Y, o in adresses(l, c):
        for y in range(8):
            for k in range(4): rom[o + y * 4 + k] = b[Y + y][X + 2 * k] | b[Y + y][X + 2 * k + 1] << 4


planche = lire(PNG)
for nom, (im, haut, bas, col, miroir) in TETES.items():
    ox, oy = im % 16 * 32, im // 16 * 46
    lignes = [[COULEURS[v & 15] if v else 0 for v in planche[oy + y][ox + col:ox + col + 16]] for y in range(haut, bas + 1)]
    if miroir: lignes = [l[::-1] for l in lignes]
    for pos in CASES[nom]:
        # le menton reste a la meme hauteur que dans la tete d'origine
        pied = max(y for y, l in enumerate(case(origine, *pos)) if any(l))
        debut = max(0, min(16, pied + 1) - len(lignes))
        b = [[0] * 16 for _ in range(16)]
        for y, l in enumerate(lignes[-16:]): b[debut + y] = l
        ecrire(*pos, b)
for t in range(3): struct.pack_into("<H", rom, PALETTES + 32 * t + 16, BLOND)
open(DST, "wb").write(rom)

permis = set(range(FEUILLE, FEUILLE + 0x8000)) | {PALETTES + 32 * t + 16 + k for t in range(3) for k in (0, 1)}
diff = [i for i in range(len(rom)) if rom[i] != origine[i]]
assert all(i in permis for i in diff) and len(rom) == len(origine)
print(len(diff), "octets changes, tous dans la feuille de Link et ses palettes ; sha1", hashlib.sha1(rom).hexdigest())

# apercu : avant (haut) / apres (bas), tete posee 8 pixels au-dessus d'un corps, zoom 6
corps = [(1, 3), (2, 2), (2, 1)]; Z = 6; W, H = 3 * 24 * Z, 2 * 28 * Z
f = lambda v: v << 3 | v >> 2
pal = []
for d in (origine, rom):
    p = [(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in struct.unpack_from("<16H", d, PALETTES)]; p[0] = (72, 152, 72); pal += p
px = [bytearray(W) for _ in range(H)]
for j, d in enumerate((origine, rom)):
    g = [[0] * 72 for _ in range(28)]
    for i, (t, c) in enumerate(zip(("face", "profil", "dos"), corps)):
        for y0, b in ((10, case(d, *c)), (2, case(d, *CASES[t][0]))):
            for y in range(16):
                for x in range(16):
                    if b[y][x]: g[y0 + y][i * 24 + 4 + x] = b[y][x]
    for y in range(28 * Z):
        for x in range(W): px[j * 28 * Z + y][x] = j * 16 + g[y // Z][x // Z]
ch = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
open(APERCU, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 3, 0, 0, 0)) + ch(b"PLTE", b"".join(map(bytes, pal))) + ch(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in px))) + ch(b"IEND", b""))
