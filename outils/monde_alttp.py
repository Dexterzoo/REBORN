# By DexterZoo
"""Lecture du monde exterieur d'A Link to the Past (GBA, Europe) : cartes, tuiles, palettes, et rendu PNG.

Usage : python outils/monde_alttp.py <alttp.gba> <dossier>
"""
import os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lz import lz77

COUCHES, FEUILLES, THEMES, AUX = (0x15148C, 0x15170C), 0x2A68C0, 0x2A6C6C, 0x2A6FD4
T_AUX, T_PAL, INFOPAL, COULEURS = 0x14E034, 0x14E0B4, 0x2A748C, 0x439448
LUM = 0x2A75D6


def png(path, W, H, rows, pal=None):
    ch = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x)); os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    d = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 3 if pal else 2, 0, 0, 0))
    if pal: d += ch(b"PLTE", b"".join(map(bytes, pal)))
    open(path, "wb").write(d + ch(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 6)) + ch(b"IEND", b""))


rgb = lambda c: tuple((c >> s & 31) << 3 | (c >> s & 31) >> 2 for s in (0, 5, 10))


class Monde:
    def __init__(s, d): s.d, s.f = d, {}
    def u16(s, o): return struct.unpack_from("<H", s.d, o)[0]
    def u32(s, o): return struct.unpack_from("<I", s.d, o)[0]
    def feuille(s, i):
        if i not in s.f: s.f[i] = lz77(s.d, s.u32(FEUILLES + 4 * i) - 0x08000000)
        return s.f[i]
    def parent(s, a): return s.d[0x1513FC + a]            # zone qui donne theme et couleurs aux grandes zones
    def feuilles(s, a):
        a = s.parent(a)
        m = s.d[THEMES + 8 * (0x21 if a & 0x40 else 0x20):][:8]; x = s.d[AUX + 4 * s.d[T_AUX + a]:][:4]
        return [m[0], m[1], m[2]] + [x[i] if x[i] != 0xFF else m[3 + i] for i in range(4)] + [m[7]]
    def tuiles(s, a): return b"".join(s.feuille(i)[:0x800].ljust(0x800, b"\0") for i in s.feuilles(a))
    def palettes(s, a):
        """128 couleurs brutes (rangees 0 a 7) ; -1 = non definie."""
        a = s.parent(a); p = [0] * 128; i = INFOPAL + 4 * s.d[T_PAL + a]; g = lambda k: struct.unpack_from("<b", s.d, i + k)[0]
        sc = a & 0x3F; mode = (2 if sc in (3, 5, 7) else 0) + (1 if a & 0x40 else 0)
        def blocs(src, dst, n):
            for _ in range(n):
                for k in range(8): p[dst + k] = s.u16(COULEURS + 2 * (src + k))
                src += 8
                if src & 0xFF and src & 0xF8 != 0xF8: src += 8
                elif src & 0xF8 == 0xF8: src &= 0xFF08
                dst += 16
        x = lambda v: v if v >= 0 else 3
        blocs(0xD00 + s.u16(0x2A73A8 + 2 * mode), 0x20, 5)
        blocs(0xE00 + s.u16(0x2A73B4 + 2 * x(g(0))), 0x28, 3)
        blocs(0xE00 + s.u16(0x2A73B4 + 2 * x(g(1))), 0x58, 3)
        blocs(0xC00 + s.u16(0x2A72D4 + 2 * max(0, g(2))), 0x70, 1)
        fond = 0x2A32 if a & 0x40 else 0x2669
        for r in range(8):
            p[r * 16] = fond
            if r >= 2: p[r * 16 + 8] = fond
        return p
    def carte(s, couche, a):
        """64 lignes de 64 entrees de tuiles."""
        e = struct.unpack("<4096H", lz77(s.d, s.u32(COUCHES[couche] + 4 * a) - 0x08000000)[:0x2000])
        return [[e[(y // 32 * 2 + x // 32) * 1024 + y % 32 * 32 + x % 32] for x in range(64)] for y in range(64)]


def rendre(carte, tuiles, coul, fond=None):
    """Liste de 512 lignes d'octets (index 0-255, 0 = transparent) a partir d'une carte 64x64."""
    c = {}
    def t(e):
        if e not in c:
            o, pal = (e & 0x3FF) * 32, (e >> 12) * 16; r = []
            for y in range(8):
                b = tuiles[o + 4 * y:o + 4 * y + 4].ljust(4, b"\0"); l = [v for q in b for v in (q & 15, q >> 4)]
                if e & 0x400: l.reverse()
                r.append(bytes(pal + v if v else 0 for v in l))
            if e & 0x800: r.reverse()
            c[e] = r
        return c[e]
    out = []
    for l in carte:
        k = [t(e) for e in l]
        for y in range(8): out.append(b"".join(q[y] for q in k))
    return out


if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read(); m = Monde(d); D = sys.argv[2]
    for nom, base in (("lumiere", 0), ("tenebres", 64)):
        G = [bytearray(4096 * 3 // 2) for _ in range(2048)]
        for i in range(64):
            a = base + i; T, P = m.tuiles(a), [rgb(c) for c in m.palettes(a)]
            L0, L1 = (rendre(m.carte(k, a), T, P) for k in (0, 1))
            for y in range(0, 512, 2):
                r = bytearray()
                for x in range(0, 512, 2): r += bytes(P[(L0[y][x] or L1[y][x]) & 127])
                X = i % 8 * 256 * 3; G[i // 8 * 256 + y // 2][X:X + 768] = r
        png(os.path.join(D, f"monde_{nom}.png"), 2048, 2048, G)
    for a in (0x2C, 0x18): print(hex(a), "feuilles", m.feuilles(a))
