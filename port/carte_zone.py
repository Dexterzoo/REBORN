# By DexterZoo
"""Dessine une zone agrandie avec les numeros de cases (hex), pour classer les tuiles. carte_zone.py zone x0 y0 nx ny couche sortie"""
import sys, zlib, struct; sys.path.insert(0, '../outils')
from monde_alttp import Monde, rendre, rgb, png
z = int(sys.argv[1], 16); X0, Y0, NX, NY, C = map(int, sys.argv[2:7]); m = Monde(open('../essais/alttp_minish_essai5.gba', 'rb').read()); S = 4
P = [rgb(c & 0x7FFF) for c in m.palettes(z)]; T = m.tuiles(z); L0, L1 = (rendre(m.carte(k, z), T, P) for k in (0, 1)); K = m.carte(C, z); fond = P[0x28]
G = {c: v for c, v in zip('0123456789ABCDEF', '757 262 717 717 551 747 747 711 757 757 757 656 747 655 747 744'.split())}
F = {'0': '75557', '1': '26227', '2': '71747', '3': '71717', '4': '55711', '5': '74717', '6': '74757', '7': '71122', '8': '75757', '9': '75717', 'A': '75755', 'B': '65656', 'C': '74447', 'D': '65556', 'E': '74647', 'F': '74644'}
W, H = NX * 8 * S, NY * 8 * S; R = []
for y in range(H):
    r = bytearray(); py = Y0 * 8 + y // S
    for x in range(W):
        px = X0 * 8 + x // S; v = L1[py][px] or L0[py][px]; r += bytes(P[v & 127] if v else fond)
    R.append(r)
for ty in range(NY):
    for tx in range(NX):
        e = K[Y0 + ty][X0 + tx] & 0x3FF
        if C == 1 and not any(any(L1[(Y0 + ty) * 8 + j][(X0 + tx) * 8:(X0 + tx) * 8 + 8]) for j in range(8)): continue
        for k, c in enumerate(f'{e:03X}'):
            for j in range(5):
                for i in range(3):
                    on = int(F[c][j]) >> (2 - i) & 1
                    for a in range(2):
                        for b in range(2):
                            q = (tx * 8 * S + 2 + k * 9 + i * 2 + b) * 3; yy = ty * 8 * S + 10 + j * 2 + a; R[yy][q:q + 3] = bytes((255, 255, 255) if on else (0, 0, 0))
png(sys.argv[7], W, H, R)
