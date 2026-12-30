# By DexterZoo
"""Analyse de base d'une ROM GBA (lecture seule).
Usage : python -I analyse_rom.py <rom.gba>
"""
import collections, hashlib, re, struct, sys

rom = open(sys.argv[1], "rb").read()
N = len(rom)
BASE = 0x08000000
u32 = lambda o: struct.unpack_from("<I", rom, o)[0]


def lz77(o, limit=0x40000):
    """Decompresse un bloc LZ77 du BIOS GBA ; renvoie (donnees, fin) ou None si invalide."""
    size = u32(o) >> 8
    if not 0x20 <= size <= limit:
        return None
    out, p = bytearray(), o + 4
    while len(out) < size:
        if p >= N:
            return None
        flags = rom[p]; p += 1
        for bit in range(7, -1, -1):
            if len(out) >= size:
                break
            if flags >> bit & 1:
                if p + 1 >= N:
                    return None
                b0, b1 = rom[p], rom[p + 1]; p += 2
                disp = ((b0 & 15) << 8 | b1) + 1
                if disp > len(out):
                    return None
                for _ in range((b0 >> 4) + 3):
                    out.append(out[-disp])
            else:
                if p >= N:
                    return None
                out.append(rom[p]); p += 1
    # Un vrai bloc tombe juste sur la taille annoncee.
    return (bytes(out), p) if len(out) == size else None


print("== En-tete")
print("taille", hex(N), "sha1", hashlib.sha1(rom).hexdigest())
print("titre", rom[0xA0:0xAC], "code", rom[0xAC:0xB0], "editeur", rom[0xB0:0xB2], "version", rom[0xBC])
chk = (-sum(rom[0xA0:0xBD]) - 0x19) & 0xFF
print("checksum en-tete", hex(rom[0xBD]), "calcule", hex(chk), "OK" if chk == rom[0xBD] else "FAUX")

print("== Demarrage")
w = u32(0)
off = (w & 0xFFFFFF) << 2
print("branche initiale ->", hex(BASE + 8 + off))
for o in range(0xC0, 0x120, 4):
    w = u32(o)
    if w & 0xFFFF0000 == 0xE59F0000:
        lit = o + 8 + (w & 0xFFF)
        print(f"  {BASE+o:08X}: ldr r{w>>12&15}, ={u32(lit):08X}  (sp si r13)")

print("== Bibliotheques Nintendo")
for m in re.finditer(rb"(EEPROM_V|SRAM_V|SRAM_F_V|FLASH_V|FLASH512_V|FLASH1M_V|SIIRTC_V)\d+", rom):
    print(f"  {BASE+m.start():08X} {m.group().decode()}")
for m in re.finditer(rb"Smsh", rom):
    print(f"  {BASE+m.start():08X} Smsh (moteur son m4a/MP2k)")

print("== Pointeurs (mots alignes)")
c = collections.Counter()
for (v,) in struct.iter_unpack("<I", rom):
    if BASE <= v < BASE + N: c["ROM impair (fonction Thumb probable)" if v & 1 else "ROM pair"] += 1
    elif 0x02000000 <= v < 0x02040000: c["EWRAM"] += 1
    elif 0x03000000 <= v < 0x03008000: c["IWRAM"] += 1
    elif 0x04000000 <= v < 0x04000400: c["registres E/S"] += 1
for k, v in c.most_common(): print(f"  {k}: {v}")

print("== Blocs LZ77")
blocks, end = [], 0
for o in range(0, N - 4, 4):
    if rom[o] != 0x10 or o < end: continue
    r = lz77(o)
    if r and r[1] - o >= 0x20 and len(set(r[0])) > 1:
        blocks.append((o, r[1] - o, len(r[0]))); end = r[1]
al = [b for b in blocks if b[2] % 32 == 0]
print(f"  candidats {len(blocks)}, dont taille multiple de 32 : {len(al)}")
if al:
    print(f"  compresse {sum(b[1] for b in al):#x}, decompresse {sum(b[2] for b in al):#x}")
    h = collections.Counter(b[0] >> 20 for b in al)
    print("  par Mo :", dict(sorted(h.items())))

print("== Zones (par 256 Ko : % zeros, % FF, densite prologues Thumb push{..lr})")
for o in range(0, N, 0x40000):
    s = rom[o:o + 0x40000]
    pro = sum(1 for i in range(1, len(s), 2) if s[i] == 0xB5)
    print(f"  {BASE+o:08X} z={s.count(0)*100//len(s):3d}% ff={s.count(255)*100//len(s):3d}% push={pro}")

i = N
while rom[i - 1] == rom[-1]: i -= 1
print(f"== Remplissage final : octet {rom[-1]:#x} depuis {BASE+i:08X} ({N-i} octets)")
