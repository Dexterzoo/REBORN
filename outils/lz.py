# By DexterZoo
"""LZ77 du BIOS GBA : decompression et compression."""
import struct


def lz77(d, o):
    n = struct.unpack_from("<I", d, o)[0] >> 8; out, p = bytearray(), o + 4
    while len(out) < n:
        f = d[p]; p += 1
        for b in range(7, -1, -1):
            if len(out) >= n: break
            if f >> b & 1:
                q = ((d[p] & 15) << 8 | d[p + 1]) + 1; k = (d[p] >> 4) + 3; p += 2
                for _ in range(k): out.append(out[-q])
            else: out.append(d[p]); p += 1
    return bytes(out[:n])


def compresser(data):
    """Distance d'au moins 2, pour rester lisible par la version video du BIOS."""
    out = bytearray(struct.pack("<I", len(data) << 8 | 0x10)); i, n = 0, len(data); idx = {}
    while i < n:
        pf = len(out); out.append(0)
        for b in range(8):
            if i >= n: break
            bl, bd = 0, 0; k = bytes(data[i:i + 3])
            if len(k) == 3:
                for j in reversed(idx.get(k, [])[-64:]):
                    if i - j > 4096: break
                    if i - j < 2: continue
                    l = 3
                    while l < 18 and i + l < n and data[j + l] == data[i + l]: l += 1
                    if l > bl: bl, bd = l, i - j
                    if l == 18: break
            pas = bl if bl >= 3 else 1
            if bl >= 3: out[pf] |= 0x80 >> b; out += bytes([(bl - 3) << 4 | bd - 1 >> 8, bd - 1 & 255])
            else: out.append(data[i])
            for j in range(i, i + pas):
                q = bytes(data[j:j + 3])
                if len(q) == 3: idx.setdefault(q, []).append(j)
            i += pas
    while len(out) % 4: out.append(0)
    return bytes(out)
