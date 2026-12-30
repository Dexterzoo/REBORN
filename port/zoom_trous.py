# By DexterZoo
"""Decoupe autour du trou median des vues donnees : zoom_trous.py sortie.png vue ..."""
import struct, subprocess, sys
from compte_trous import un
L, H = 260, 170; f = []
for n in sys.argv[2:]:
    p = f"essais/tr/{n}.bmp"; _, c, _, m = un(p); b = open(p, "rb").read(); w, h = struct.unpack_from("<ii", b, 18); h = -h; x, y = m or (w // 2, h // 2); x = max(0, min(w - L, x - L // 2)); y = max(0, min(h - H, y - H // 2)); e = bytearray(b[:54]); struct.pack_into("<ii", e, 18, L, -H)
    q = f"essais/tr_{n}.bmp"; open(q, "wb").write(bytes(e) + b"".join(b[54 + ((y + j) * w + x) * 4:54 + ((y + j) * w + x + L) * 4] for j in range(H))); f.append(q)
subprocess.run([sys.executable, "-I", "planche.py", sys.argv[1], "3", "3", *f])
