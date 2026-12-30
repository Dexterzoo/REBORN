# By DexterZoo
"""Decoupe une image : coupe.py entree.bmp x y l h sortie.bmp"""
import struct, sys
n, x, y, l, H, o = sys.argv[1], *map(int, sys.argv[2:6]), sys.argv[6]; b = open(n, "rb").read(); w = struct.unpack_from("<i", b, 18)[0]; e = bytearray(b[:54]); struct.pack_into("<ii", e, 18, l, -H)
open(o, "wb").write(bytes(e) + b"".join(b[54 + ((y + j) * w + x) * 4:54 + ((y + j) * w + x + l) * 4] for j in range(H)))
