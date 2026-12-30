# By DexterZoo
"""Assemble des captures BMP (32 bits, haut en bas) en une planche PNG agrandie. Usage : planche.py sortie.png colonnes zoom a.bmp ..."""
import struct, sys, zlib
out, col, z = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); l = sys.argv[4:]; im = []
for p in l:
    b = open(p, "rb").read(); w, h = struct.unpack_from("<ii", b, 18); im.append((w, -h, b[54:]))
W = max(i[0] for i in im) * z; H = max(i[1] for i in im) * z; n = -(-len(im) // col); L = [bytearray(W * col * 3) for _ in range(H * n)]
for k, (w, h, d) in enumerate(im):
    for y in range(h):
        r = d[y * w * 4:(y + 1) * w * 4]; q = bytearray(w * z * 3)
        for c in range(3):
            v = r[2 - c::4]
            for s in range(z): q[s * 3 + c::3 * z] = v
        for s in range(z): x = k % col * W * 3; L[k // col * H + y * z + s][x:x + len(q)] = q
raw = b"".join(b"\0" + bytes(r) for r in L); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open(out, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W * col, H * n, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 6)) + ch(b"IEND", b""))
