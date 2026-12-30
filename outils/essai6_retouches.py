# By DexterZoo
"""Essai 6 : retouches de textures vues dans le jeu en marche.
Usage : python -I outils/essai6_retouches.py <essai5.gba> <sortie.gba>
- pied des arbres : le bout de feuillage de l'arbre voisin est remplace par le miroir du cote droit ;
- case de feuillage 0x0C posee au pied gauche des arbres (avant la case 0x35) : retiree des cartes ;
- angle des bords a deux etages (0x68) : suite du rebord sombre 0x90, sans encoche claire ;
- angles interieurs des rebords : la case d'herbe 0x4D entre la frange (0x4C, 0x6A) et la diagonale recoit la suite de la frange ;
- parois empilees (0x45 0x55 0x65 0x75) : la trame en zigzag devient la roche des falaises."""
import hashlib, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lz import lz77, compresser
from monde_alttp import Monde, FEUILLES, COUCHES
rom = bytearray(open(sys.argv[1], "rb").read()); m = Monde(bytes(rom)); F = {i: bytearray(m.feuille(i)) for i in (58, 59, 60)}
def lire(f, t): return [[F[f][t * 32 + y * 4 + x // 2] >> 4 * (x & 1) & 15 for x in range(8)] for y in range(8)]
def ecrire(f, t, p):
    for k in range(32): F[f][t * 32 + k] = p[k // 4][k % 4 * 2] | p[k // 4][k % 4 * 2 + 1] << 4
for a, b in ((0x35, 0x3A), (0x2D, 0x34)): ecrire(58, a, [l[::-1] for l in lire(58, b)])
for a, b in ((0x65, 0x50), (0x75, 0x50), (0x45, 0x51), (0x55, 0x51)): ecrire(59, a & 63, [[v if 1 <= v <= 4 else 3 for v in l] for l in lire(59, b & 63)])
ecrire(59, 0x68 & 63, lire(60, 0x90 & 63))
o = max(i for i in range(0x74A000, len(rom)) if rom[i] != 0xFF) + 1; o += -o % 4 + 4
for i, d in F.items():
    c = compresser(bytes(d)); assert lz77(c, 0) == bytes(d) and set(rom[o:o + len(c)]) == {0xFF}; rom[o:o + len(c)] = c; struct.pack_into("<I", rom, FEUILLES + 4 * i, 0x08000000 + o); o += len(c); o += -o % 4
L = [[[0] * 512 for _ in range(512)] for _ in range(2)]
for a in range(64):
    for k in (0, 1):
        for y, l in enumerate(m.carte(k, a)): L[k][a // 8 * 64 + y][a % 8 * 64:a % 8 * 64 + 64] = l
touchees = {}
for k in (0, 1):
    for y in range(512):
        for x in range(511):
            if L[k][y][x] & 0x3FF == 0x0C and L[k][y][x + 1] & 0x3FF == 0x35: L[k][y][x] = (0x20AA, 0x41E3)[k]; touchees[k, y // 64 * 8 + x // 64] = touchees.get((k, y // 64 * 8 + x // 64), 0) + 1
angles = 0
for y in range(1, 512):
    for x in range(2, 510):
        if L[0][y][x] & 0x3FF != 0x4D or L[0][y - 1][x] & 0x3FF not in (0x68, 0x80, 0x81, 0x90, 0x91): continue
        for s in (1, -1):
            v = L[0][y][x + s]
            if v & 0x3FF in (0x4C, 0x6A) and L[0][y][x - s] & 0x3FF in (0x44, 0x54):
                L[0][y][x] = v & ~0x3FF | (0x6A if v & 0x3FF == 0x4C else 0x4C); angles += 1; c = (0, y // 64 * 8 + x // 64); touchees[c] = touchees.get(c, 0) + 1; break
print(angles, "angles interieurs completes")
# sommets d'arbres coupes net : la rangee du haut manque, on la pose sur la couche 1 quand la case est vide
HAUT = {0x06: 0x05, 0x07: 0x00, 0x08: 0x01, 0x09: 0x02, 0x0B: 0x04, 0x0C: 0x05}; arbre = lambda t: t < 0x3C and t != 0x23; sommets = 0
for y in range(1, 512):
    for x in range(1, 511):
        k = 1 if arbre(L[1][y][x] & 0x3FF) else 0; v = L[k][y][x]; t = v & 0x3FF
        if t == 0x0A and L[k][y][x - 1] & 0x3FF == 0x09 and L[k][y][x + 1] & 0x3FF == 0x0B: h = 0x03
        elif t in (0x06, 0x0C) and L[k][y][x - 1] & 0x3FF != 0x0B: continue          # bord gauche : rien a ajouter
        elif t in HAUT: h = HAUT[t]
        else: continue
        if L[1][y - 1][x] & 0x3FF != 0x1E3 or arbre(L[0][y - 1][x] & 0x3FF): continue
        L[1][y - 1][x] = v & ~0x3FF | h; sommets += 1; c = (1, (y - 1) // 64 * 8 + x // 64); touchees[c] = touchees.get(c, 0) + 1
print(sommets, "cases de sommet d'arbre ajoutees")
for k, a in sorted(touchees):
    e = [0] * 4096
    for y in range(64):
        for x in range(64): e[(y // 32 * 2 + x // 32) * 1024 + y % 32 * 32 + x % 32] = L[k][a // 8 * 64 + y][a % 8 * 64 + x]
    d = struct.pack("<4096H", *e); c = compresser(d); assert lz77(c, 0) == d and set(rom[o:o + len(c)]) == {0xFF}; rom[o:o + len(c)] = c; struct.pack_into("<I", rom, COUCHES[k] + 4 * a, 0x08000000 + o); o += len(c); o += -o % 4
print(sum(touchees.values()), "cases corrigees dans", len(touchees), "cartes")
open(sys.argv[2], "wb").write(rom); print("libre a partir de", hex(o), "sha1", hashlib.sha1(rom).hexdigest())
