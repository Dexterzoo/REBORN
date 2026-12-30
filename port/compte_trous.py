# By DexterZoo
"""Compte les pixels roses (trous) dans essais/tr/*.bmp, hors bords du monde. Utilise uniquement la bibliotheque standard."""
import glob, os, struct, concurrent.futures as cf, sys
R = b"\xff\x00\xff\xff"
def un(p):
    b = open(p, "rb").read(); w, h = struct.unpack_from("<ii", b, 18); h = -h; d = b[54:]; n = 0; xs = []; ys = []; i = d.find(R)
    while i >= 0:
        if i % 4 == 0: n += 1; k = i // 4; xs.append(k % w); ys.append(k // w); i = d.find(R, i + 4)
        else: i = d.find(R, i + 1)
    return os.path.basename(p)[:-4], n, (min(xs), min(ys), max(xs), max(ys)) if n else None, (sorted(xs)[n // 2], sorted(ys)[n // 2]) if n else None
if __name__ == "__main__":
    with cf.ProcessPoolExecutor(8) as e: r = list(e.map(un, sorted(glob.glob("essais/tr/*.bmp"))))
    bord = lambda n: n[0] in "0" or n[1] in "07" or n[0] == "7"
    i = [x for x in r if not bord(x[0])]; print(len(r), "vues ; interieur du monde :", len(i), "vues,", sum(x[1] > 0 for x in i), "avec trous,", sum(x[1] for x in i), "pixels")
    for x in sorted(i, key=lambda x: -x[1])[:int(sys.argv[1]) if len(sys.argv) > 1 else 14]: print(*x)
