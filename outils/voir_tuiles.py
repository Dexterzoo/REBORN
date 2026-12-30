# By DexterZoo
"""Affiche une plage d'une ROM comme des tuiles 4bpp GBA. Usage : voir_tuiles.py rom debut fin largeur_tuiles sortie.png [palette_hex_offset]"""
import struct, sys, zlib
d = open(sys.argv[1], "rb").read(); a, b, w = (int(x, 0) for x in sys.argv[2:5])
n = (b - a) // 32; h = -(-n // w)
buf = [bytearray(w * 8) for _ in range(h * 8)]
for t in range(n):
    x, y = t % w * 8, t // w * 8
    for r in range(8):
        for c in range(4):
            v = d[a + t * 32 + r * 4 + c]; buf[y + r][x + 2 * c] = v & 15; buf[y + r][x + 2 * c + 1] = v >> 4
if len(sys.argv) > 6:
    p = struct.unpack_from("<16H", d, int(sys.argv[6], 0)); f = lambda v: v << 3 | v >> 2
    pal = [(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in p]; pal[0] = (90, 90, 110)
else: pal = [(i * 17,) * 3 for i in range(16)]
ch = lambda t, x: struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x))
open(sys.argv[5], "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w * 8, h * 8, 8, 3, 0, 0, 0)) + ch(b"PLTE", b"".join(map(bytes, pal))) + ch(b"IDAT", zlib.compress(b"".join(b"\0" + r for r in buf))) + ch(b"IEND", b""))
