# By DexterZoo
"""Petit assembleur Thumb : juste les instructions utiles aux correctifs."""
import struct


class Asm:
    def __init__(s, base): s.base, s.c, s.lab, s.fix, s.lit = base, [], {}, [], {}
    def _(s, h): assert 0 <= h < 65536; s.c.append(h)
    def label(s, n): s.lab[n] = len(s.c)
    def movi(s, d, i): assert 0 <= i < 256; s._(0x2000 | d << 8 | i)
    def cmpi(s, d, i): assert 0 <= i < 256; s._(0x2800 | d << 8 | i)
    def addi(s, d, i): assert 0 <= i < 256; s._(0x3000 | d << 8 | i)
    def subi(s, d, i): assert 0 <= i < 256; s._(0x3800 | d << 8 | i)
    def lsl(s, d, m, i): s._(i << 6 | m << 3 | d)
    def lsr(s, d, m, i): s._(0x0800 | i << 6 | m << 3 | d)
    def add(s, d, n, m): s._(0x1800 | m << 6 | n << 3 | d)
    def sub(s, d, n, m): s._(0x1A00 | m << 6 | n << 3 | d)
    def mov(s, d, m): s._(0x4600 | (d & 8) << 4 | m << 3 | d & 7)
    def cmp(s, d, m): s._(0x4280 | m << 3 | d)
    def orr(s, d, m): s._(0x4300 | m << 3 | d)
    def and_(s, d, m): s._(0x4000 | m << 3 | d)
    def mul(s, d, m): s._(0x4340 | m << 3 | d)
    def strb(s, d, n, i=0): assert i < 32; s._(0x7000 | i << 6 | n << 3 | d)
    def ldr(s, d, n, i=0): assert i % 4 == 0 and i < 128; s._(0x6800 | i // 4 << 6 | n << 3 | d)
    def ldrh(s, d, n, i=0): assert i % 2 == 0 and i < 64; s._(0x8800 | i // 2 << 6 | n << 3 | d)
    def strh(s, d, n, i=0): assert i % 2 == 0 and i < 64; s._(0x8000 | i // 2 << 6 | n << 3 | d)
    def ldrb(s, d, n, i=0): assert i < 32; s._(0x7800 | i << 6 | n << 3 | d)
    def ldr_r(s, d, n, m): s._(0x5800 | m << 6 | n << 3 | d)
    def ldrh_r(s, d, n, m): s._(0x5A00 | m << 6 | n << 3 | d)
    def ldrb_r(s, d, n, m): s._(0x5C00 | m << 6 | n << 3 | d)
    def swi(s, n): s._(0xDF00 | n)
    def pop(s, regs): s._(0xBC00 | sum(1 << r for r in regs))
    def bx(s, r): s._(0x4700 | r << 3)
    def b(s, l): s.fix.append((len(s.c), "b", l)); s._(0xE000)
    def bc(s, cond, l): s.fix.append((len(s.c), "eq ne cs cc mi pl vs vc hi ls ge lt gt le".split().index(cond), l)); s._(0xD000)
    def ldrc(s, d, v): s.fix.append((len(s.c), "lit", v)); s.lit.setdefault(v & 0xFFFFFFFF); s._(0x4800 | d << 8)

    def fin(s):
        if len(s.c) % 2: s._(0)
        adr = {v: len(s.c) + 2 * i for i, v in enumerate(s.lit)}
        for i, g, l in s.fix:
            if g == "lit":
                o = (adr[l & 0xFFFFFFFF] * 2 - ((i * 2 + 4) & ~3)) // 4; assert 0 <= o < 256; s.c[i] |= o; continue
            o = s.lab[l] - i - 2
            if g == "b": assert -1024 <= o < 1024; s.c[i] |= o & 0x7FF
            else: assert -128 <= o < 128; s.c[i] |= g << 8 | o & 0xFF
        assert s.base % 4 == 0
        return struct.pack(f"<{len(s.c)}H", *s.c) + b"".join(struct.pack("<I", v) for v in s.lit)


def crochet(adresse):
    """8 octets a poser sur une adresse multiple de 4 : saute vers le nouveau code (abime r3)."""
    return struct.pack("<HHI", 0x4B00, 0x4718, adresse | 1)
