# By DexterZoo
"""Desassembleur Thumb (ARM7TDMI) pour ROM GBA.

python -I desass.py rom f <adresse>          : la fonction qui contient l'adresse
python -I desass.py rom d <debut> <fin>      : une plage
python -I desass.py rom x <valeur> [valeur2] : qui charge cette constante (ou intervalle) dans du code
python -I desass.py rom c <adresse>          : qui appelle cette fonction
"""
import struct, sys

rom = open(sys.argv[1], "rb").read() if __name__ == "__main__" else b""
R = [f"r{i}" for i in range(13)] + ["sp", "lr", "pc"]
CC = "eq ne cs cc mi pl vs vc hi ls ge lt gt le".split()
ALU = "and eor lsl lsr asr adc sbc ror tst neg cmp cmn orr mul bic mvn".split()
u16 = lambda o: struct.unpack_from("<H", rom, o)[0]
u32 = lambda o: struct.unpack_from("<I", rom, o)[0]
sx = lambda v, n: v - (1 << n) if v >> (n - 1) & 1 else v


def liste(l, extra=None): return "{" + ", ".join([R[i] for i in range(8) if l >> i & 1] + ([extra] if extra else [])) + "}"


def ins(o):
    """(texte, taille, cible de saut ou None, genre) ; genre : b, bcc, bl, ret, lit, ''"""
    h = u16(o); a = 0x08000000 + o; d, s, n = h & 7, h >> 3 & 7, h >> 6 & 7; i5 = h >> 6 & 31
    t = h >> 13
    if t == 0:
        op = h >> 11 & 3
        if op < 3:
            if op == 0 and i5 == 0: return f"mov {R[d]}, {R[s]}", 2, None, ""
            return f"{('lsl','lsr','asr')[op]} {R[d]}, {R[s]}, #{i5 or 32}", 2, None, ""
        return f"{'sub' if h >> 9 & 1 else 'add'} {R[d]}, {R[s]}, {'#' + str(n) if h >> 10 & 1 else R[n]}", 2, None, ""
    if t == 1: return f"{('mov','cmp','add','sub')[h >> 11 & 3]} {R[h >> 8 & 7]}, #{h & 255:#x}", 2, None, ""
    if t == 2:
        if h >> 10 == 0x10: return f"{ALU[h >> 6 & 15]} {R[d]}, {R[s]}", 2, None, ""
        if h >> 10 == 0x11:
            op = h >> 8 & 3; D = d | h >> 4 & 8; S = h >> 3 & 15
            if op == 3: return f"bx {R[S]}", 2, None, "ret"
            return f"{('add','cmp','mov')[op]} {R[D]}, {R[S]}", 2, None, "ret" if D == 15 and op != 1 else ""
        if h >> 11 == 9:
            l = (o + 4 & ~3) + (h & 255) * 4; v = u32(l) if l + 4 <= len(rom) else 0
            return f"ldr {R[h >> 8 & 7]}, ={v:#010x}", 2, l, "lit"
        return f"{('str','strh','strb','ldsb','ldr','ldrh','ldrb','ldsh')[h >> 9 & 7]} {R[d]}, [{R[s]}, {R[n]}]", 2, None, ""
    if t == 3:
        b = h >> 12 & 1; return f"{'ldr' if h >> 11 & 1 else 'str'}{'b' if b else ''} {R[d]}, [{R[s]}, #{i5 * (1 if b else 4):#x}]", 2, None, ""
    if t == 4:
        if h >> 12 & 1: return f"{'ldr' if h >> 11 & 1 else 'str'} {R[h >> 8 & 7]}, [sp, #{(h & 255) * 4:#x}]", 2, None, ""
        return f"{'ldrh' if h >> 11 & 1 else 'strh'} {R[d]}, [{R[s]}, #{i5 * 2:#x}]", 2, None, ""
    if t == 5:
        if not h >> 12 & 1: return f"add {R[h >> 8 & 7]}, {'sp' if h >> 11 & 1 else 'pc'}, #{(h & 255) * 4:#x}", 2, None, ""
        if h >> 8 & 15 == 0: return f"{'sub' if h >> 7 & 1 else 'add'} sp, #{(h & 127) * 4:#x}", 2, None, ""
        if h >> 9 & 7 == 2: return f"push {liste(h & 255, 'lr' if h >> 8 & 1 else None)}", 2, None, "push"
        if h >> 9 & 7 == 6: return f"pop {liste(h & 255, 'pc' if h >> 8 & 1 else None)}", 2, None, "ret" if h >> 8 & 1 else ""
    if t == 6:
        if not h >> 12 & 1: return f"{'ldmia' if h >> 11 & 1 else 'stmia'} {R[h >> 8 & 7]}!, {liste(h & 255)}", 2, None, ""
        c = h >> 8 & 15
        if c < 14: return f"b{CC[c]} {a + 4 + sx(h & 255, 8) * 2:#010x}", 2, a + 4 + sx(h & 255, 8) * 2, "bcc"
        if c == 15: return f"swi {h & 255:#x}", 2, None, ""
    if t == 7:
        if h >> 11 == 28: v = a + 4 + sx(h & 0x7FF, 11) * 2; return f"b {v:#010x}", 2, v, "b"
        if h >> 11 == 30 and o + 4 <= len(rom) and u16(o + 2) >> 11 == 31:
            v = a + 4 + (sx(h & 0x7FF, 11) << 12) + ((u16(o + 2) & 0x7FF) << 1); return f"bl {v & 0xFFFFFFFF:#010x}", 4, v, "bl"
    return f".hword {h:#06x}", 2, None, "?"


def fonction(o):
    """Debut (dernier push {.., lr} qui precede) puis parcours des chemins."""
    s = o & ~1
    while s > 0 and not u16(s) >> 8 == 0xB5: s -= 2
    vus, pile, lit = {}, [s], set()
    while pile:
        p = pile.pop()
        while p not in vus and 0 <= p < len(rom) - 4:
            txt, n, c, g = ins(p); vus[p] = (txt, n, c, g)
            if g == "lit": lit.add(c)
            if g in ("b", "bcc") and abs(c - 0x08000000 - p) < 0x4000: pile.append(c - 0x08000000)
            if g in ("b", "ret", "?"): break
            p += n
    return s, vus


def montrer(vus):
    cibles = {c for _, _, c, g in vus.values() if g in ("b", "bcc")}; prec = None
    for p in sorted(vus):
        if prec is not None and p != prec: print("   ...")
        t, n, c, g = vus[p]; print(f"{'>' if 0x08000000 + p in cibles else ' '}{0x08000000 + p:08X}  {t}"); prec = p + n


if __name__ == "__main__":
    m, a = sys.argv[2], [int(x, 0) for x in sys.argv[3:]]
    if m == "f": s, v = fonction(a[0] & 0xFFFFFF); montrer(v)
    if m == "d":
        p = a[0] & 0xFFFFFF
        while p < (a[1] & 0xFFFFFF): t, n, c, g = ins(p); print(f" {0x08000000 + p:08X}  {t}"); p += n
    if m == "x":
        hi = a[1] if len(a) > 1 else a[0]
        for p in range(0, 0x180000, 2):
            h = u16(p)
            if h >> 11 == 9:
                l = (p + 4 & ~3) + (h & 255) * 4
                if l + 4 <= len(rom) and a[0] <= u32(l) <= hi: print(f"{0x08000000 + p:08X}  {ins(p)[0]}  (fonction {0x08000000 + fonction(p)[0]:08X})")
    if m == "c":
        for p in range(0, 0x180000, 2):
            if u16(p) >> 11 == 30:
                t, n, c, g = ins(p)
                if g == "bl" and c == (a[0] & ~1): print(f"{0x08000000 + p:08X}  {t}  (fonction {0x08000000 + fonction(p)[0]:08X})")
