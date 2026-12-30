# By DexterZoo
"""Traduit le code ARM/Thumb d'une ROM GBA en C.

Usage : python -I traduire.py <rom.gba> <dossier gen> [src_rom:dst_ram:taille ...]
Chaque fonction du jeu devient une fonction C f_XXXXXXXX. Les registres sont dans R[16], les drapeaux sont locaux.
Le code copie en RAM par le jeu est traduit depuis sa source dans la ROM.
"""
import glob, os, re, struct, sys

rom = open(sys.argv[1], "rb").read(); OUT = sys.argv[2]
COPIES = [tuple(int(v, 0) for v in a.split(":")) for a in sys.argv[3:]]
B = 0x08000000; FIN_CODE = 0x150000; EXTRA = (0x6DB000, 0x760000)      # code d'origine, puis code ajoute par les essais
u16 = lambda a: struct.unpack_from("<H", rom, a - B)[0]
u32 = lambda a: struct.unpack_from("<I", rom, a - B)[0]
sx = lambda v, n: v - (1 << n) if v >> (n - 1) & 1 else v
dans = lambda a: B <= a < B + len(rom) - 4
CC = ["ZN==0", "ZN!=0", "CF", "!CF", "(s32)ZN<0", "(s32)ZN>=0", "VF", "!VF", "CF&&ZN!=0", "!CF||ZN==0", "NV==0", "NV!=0", "ZN!=0&&NV==0", "ZN==0||NV!=0"]
CC = [c.replace("NV", "((ZN>>31)^VF)") for c in CC]
# apres une soustraction ZN peut valoir 0 avec N=0 : coherent, car N et Z viennent du meme resultat


INTERNE = {}
def interne(a):
    """Vrai si `bl a` est un saut long a l'interieur d'une fonction : le code en a depile plus qu'il n'a empile."""
    if a in INTERNE: return INTERNE[a]
    INTERNE[a] = False
    if u16(a) >> 8 == 0xB5: return False
    vus = {}; pile = [(a, 0)]
    while pile:
        p, d = pile.pop()
        while p not in vus and dans(p):
            vus[p] = d; h = u16(p); o = h >> 11
            if h >> 9 == 0x5A: d += 4 * bin(h & 0x1FF).count("1")
            elif h >> 9 == 0x5E:
                d -= 4 * bin(h & 0x1FF).count("1")
                if d < 0: INTERNE[a] = True; return True
                if h & 256: break
            elif h >> 8 == 0xB0:
                d += (h & 127) * (4 if h & 128 else -4)
                if d < 0: INTERNE[a] = True; return True
            elif h >> 7 == 0x8E or h & 0xFF87 == 0x4687: break                     # bx, mov pc
            elif h >> 12 == 13 and h >> 8 & 15 < 14: pile.append((p + 4 + sx(h & 255, 8) * 2, d))
            elif h >> 12 == 13 and h >> 8 & 15 == 14: break
            elif o == 28: p += 4 + sx(h & 0x7FF, 11) * 2; continue
            elif o == 30 and u16(p + 2) >> 11 == 31:
                c = p + 4 + (sx(h & 0x7FF, 11) << 12) + ((u16(p + 2) & 0x7FF) << 1)
                if dans(c) and abs(c - p) < 0x4000 and interne(c): p = c; continue
                p += 2
            p += 2
    return False


# notre code place en tete d'une fonction du jeu
CROCHETS = {a: "{extern int saute;if(saute)return;}" for a in (0x0812B7E0, 0x0812B7EC)}      # le son attend pendant un passage de zone escamote
CROCHETS[0x080C7144] = "{void note_place(int);note_place(1);}"; CROCHETS[0x080C6DE0] = "{void note_place(int);note_place(0);}"      # vraie place des morceaux de personnages, avant que le jeu ne cache ceux qui sortent de son petit ecran


class Fonction:
    """Une fonction : parcours des blocs, puis texte C."""
    def __init__(s, a, thumb, dec=0):
        s.a, s.t, s.dec = a, thumb, dec; s.ins = {}; s.cibles = set(); s.appels = set(); s.parcours()

    def parcours(s):
        pile = [s.a]
        while pile:
            p = pile.pop()
            while p not in s.ins and dans(p):
                txt, n, sauts, suite = (s.thumb if s.t else s.arm)(p)
                s.ins[p] = (txt, n, suite)
                for c in sauts: s.cibles.add(c); pile.append(c)
                if not suite: break
                p += n

    # -------------------------------------------------------------- Thumb
    def table_saut(s, p, r):
        """mov pc, r : cherche la table (dernier litteral charge) et sa taille (cmp precedent)."""
        base = n = None; q = p - 2; k = 0
        while k < 14 and q >= s.a:
            h = u16(q)
            if base is None and h >> 11 == 9:
                v = u32((q + 4 & ~3) + (h & 255) * 4)
                if dans(v) and v % 4 == 0: base = v
            if n is None and h >> 11 == 5: n = (h & 255) + 1
            q -= 2; k += 1
        if base is None: return []
        r = []; i = 0
        while i < (n or 256):
            if not dans(base + 4 * i): break
            v = u32(base + 4 * i)
            if not (abs(v - p) < 0x8000 and v % 2 == 0 and dans(v)): break
            if n is None and r and base + 4 * i >= min(x for x in r if x > base or True) > base: break
            r.append(v); i += 1
        return r

    def thumb(s, p):
        h = u16(p); d, m, n3 = h & 7, h >> 3 & 7, h >> 6 & 7; i5 = h >> 6 & 31; pc = p + 4 + s.dec; o = h >> 11
        N = lambda t: (t, 2, [], True)
        if o < 3:
            if o == 0:
                if i5 == 0: return N(f"ZN=R[{d}]=R[{m}];")
                return N(f"CF=R[{m}]>>{32-i5}&1;ZN=R[{d}]=R[{m}]<<{i5};")
            if o == 1: return N(f"CF=R[{m}]>>{(i5 or 32)-1}&1;ZN=R[{d}]={'0' if i5 == 0 else f'R[{m}]>>{i5}'};")
            return N(f"CF=R[{m}]>>{(i5 or 32)-1}&1;ZN=R[{d}]=(u32)((s32)R[{m}]>>{i5 or 31});")
        if o == 3:
            b = str(n3) if h >> 10 & 1 else f"R[{n3}]"
            return N(("SUBS" if h >> 9 & 1 else "ADDS") + f"(R[{d}],R[{m}],{b});")
        if o < 8:
            r, i = h >> 8 & 7, h & 255
            return N([f"ZN=R[{r}]={i};", f"CMP(R[{r}],{i});", f"ADDS(R[{r}],R[{r}],{i});", f"SUBS(R[{r}],R[{r}],{i});"][o - 4])
        if h >> 10 == 0x10:
            k = h >> 6 & 15; D, M = f"R[{d}]", f"R[{m}]"
            return N([f"ZN={D}&={M};", f"ZN={D}^={M};", f"LSLR({D},{M});", f"LSRR({D},{M});", f"ASRR({D},{M});", f"ADCS({D},{D},{M});", f"SBCS({D},{D},{M});", f"RORR({D},{M});",
                      f"ZN={D}&{M};", f"SUBS({D},0,{M});", f"CMP({D},{M});", f"CMN({D},{M});", f"ZN={D}|={M};", f"ZN={D}*={M};", f"ZN={D}&=~{M};", f"ZN={D}=~{M};"][k])
        if h >> 10 == 0x11:
            k = h >> 8 & 3; D = d | h >> 4 & 8; M = h >> 3 & 15; vm = f"{pc:#x}u" if M == 15 else f"R[{M}]"
            if k == 3:
                if M == 14: return "RETOUR_BX(R[14]);", 2, [], False
                fixe = pc & ~3 if M == 15 else None                      # passage Thumb -> ARM vers une adresse connue
                if M < 8 and p - 2 in s.ins and u16(p - 2) >> 8 == 0xA0 + M: fixe = (p + 2 + s.dec & ~3) + (u16(p - 2) & 255) * 4
                if fixe is not None:
                    if not s.dec: s.appels.add((fixe & ~1, bool(fixe & 1)))
                    return f"suite=ret;appel({fixe:#x}u);return;", 2, [], False
                return f"RETOUR_BX(R[{M}]);", 2, [], False
            if D == 15:
                if k == 2:
                    t = s.table_saut(p, M)
                    if t: return f"switch(R[{M}]&~1u){{" + "".join(f"case {c:#x}u:goto L{c:08X};" for c in sorted(set(t))) + f"default:saut_inconnu({p:#x}u,R[{M}]);}}", 2, sorted(set(t)), False
                    return f"RETOUR_BX(R[{M}]|1);", 2, [], False
                return f"saut_inconnu({p:#x}u,0);", 2, [], False
            vd = f"R[{D}]"
            return N([f"{vd}+={vm};", f"CMP({vd},{vm});", f"{vd}={vm};"][k])
        if o == 9: a = (p + 4 & ~3) + (h & 255) * 4; return N(f"R[{h >> 8 & 7}]={u32(a):#x}u;" if dans(a) else "invalide();")
        if h >> 12 == 5:
            A = f"R[{m}]+R[{n3}]"
            return N([f"w32({A},R[{d}]);", f"w16({A},R[{d}]);", f"w8({A},R[{d}]);", f"R[{d}]=(u32)(s32)(s8)r8({A});", f"R[{d}]=r32({A});", f"R[{d}]=r16({A});", f"R[{d}]=r8({A});", f"R[{d}]=(u32)(s32)(s16)r16({A});"][h >> 9 & 7])
        if o in (12, 13): A = f"R[{m}]+{i5*4}"; return N(f"R[{d}]=r32({A});" if o & 1 else f"w32({A},R[{d}]);")
        if o in (14, 15): A = f"R[{m}]+{i5}"; return N(f"R[{d}]=r8({A});" if o & 1 else f"w8({A},R[{d}]);")
        if o in (16, 17): A = f"R[{m}]+{i5*2}"; return N(f"R[{d}]=r16({A});" if o & 1 else f"w16({A},R[{d}]);")
        if o in (18, 19): A = f"R[13]+{(h & 255)*4}"; r = h >> 8 & 7; return N(f"R[{r}]=r32({A});" if o & 1 else f"w32({A},R[{r}]);")
        if o == 20: return N(f"R[{h >> 8 & 7}]={(pc & ~3) + (h & 255)*4:#x}u;")
        if o == 21: return N(f"R[{h >> 8 & 7}]=R[13]+{(h & 255)*4};")
        if h >> 8 == 0xB0: return N(f"R[13]{'-' if h & 128 else '+'}={(h & 127)*4};")
        if h >> 9 == 0x5A:
            l = [i for i in range(8) if h >> i & 1] + ([14] if h & 256 else [])
            return N(f"R[13]-={4*len(l)};" + "".join(f"w32(R[13]+{4*i},R[{r}]);" for i, r in enumerate(l)))
        if h >> 9 == 0x5E:
            l = [i for i in range(8) if h >> i & 1]; t = "".join(f"R[{r}]=r32(R[13]+{4*i});" for i, r in enumerate(l))
            if h & 256: return "{" + t + f"u32 t=r32(R[13]+{4*len(l)});R[13]+={4*len(l)+4};RETOUR_BX(t|1);}}", 2, [], False
            return N(t + f"R[13]+={4*len(l)};")
        if o in (24, 25):
            b = h >> 8 & 7; l = [i for i in range(8) if h >> i & 1]
            if not l: return "invalide();return;", 2, [], False
            if o & 1: return N(f"{{u32 a=R[{b}];" + ("" if b in l else f"R[{b}]=a+{4*len(l)};") + "".join(f"R[{r}]=r32(a+{4*i});" for i, r in enumerate(l)) + "}")
            return N(f"{{u32 a=R[{b}];" + "".join(f"w32(a+{4*i},R[{r}]);" for i, r in enumerate(l)) + f"R[{b}]=a+{4*len(l)};}}")
        if h >> 12 == 13:
            k = h >> 8 & 15
            if k == 15: return N(f"swi({h & 255});")
            if k == 14: return "invalide();return;", 2, [], False
            c = p + 4 + sx(h & 255, 8) * 2; return f"if({CC[k]}){'BOUCLE' if c <= p else 'goto'}{'(' if c <= p else ' '}L{c:08X}{')' if c <= p else ''};", 2, [c], True
        if o == 28:
            c = p + 4 + sx(h & 0x7FF, 11) * 2; return f"{'BOUCLE(' if c <= p else 'goto '}L{c:08X}{')' if c <= p else ''};", 2, [c], False
        if o == 30 and u16(p + 2) >> 11 == 31:
            c = p + 4 + (sx(h & 0x7FF, 11) << 12) + ((u16(p + 2) & 0x7FF) << 1); ret = p + 4 + s.dec | 1
            if not dans(c): return "invalide();return;", 4, [], False
            if s.dec: return f"R[14]={ret:#x}u;appel({c + s.dec | 1:#x}u);", 4, [], True
            if abs(c - p) < 0x4000 and interne(c): return (f"BOUCLE(L{c:08X});" if c <= p else f"goto L{c:08X};"), 4, [c], False
            s.appels.add((c, True)); return f"R[14]={ret:#x}u;f_{c:08X}();", 4, [], True
        return "invalide();return;", 2, [], False

    # -------------------------------------------------------------- ARM
    def op2(s, w, p, drap):
        """(preparation, valeur, retenue)"""
        reg = lambda r, e=8: f"{p + e + s.dec:#x}u" if r == 15 else f"R[{r}]"
        if w >> 25 & 1:
            v, r = w & 255, (w >> 8 & 15) * 2; v = (v >> r | v << (32 - r)) & 0xFFFFFFFF if r else v
            return "", f"{v:#x}u", str(v >> 31) if r else "CF"
        m = w & 15; t = w >> 5 & 3
        if w >> 4 & 1: return f"u32 sh=R[{w >> 8 & 15}]&255,o2=decale({t},{reg(m, 12)},sh,CF),oc=decale_c({t},{reg(m, 12)},sh,CF);", "o2", "oc"
        n = w >> 7 & 31; M = reg(m)
        if t == 0: return "", M if n == 0 else f"({M}<<{n})", "CF" if n == 0 else f"({M}>>{32-n}&1)"
        if t == 1: return "", f"({M}>>{n})" if n else "0", f"({M}>>{(n or 32)-1}&1)"
        if t == 2: return "", f"(u32)((s32){M}>>{n or 31})", f"({M}>>{(n or 32)-1}&1)"
        return "", f"(({M}>>{n})|({M}<<{32-n}))" if n else f"(({M}>>1)|(CF<<31))", f"({M}>>{n-1}&1)" if n else f"({M}&1)"

    def arm(s, p):
        w = u32(p); c = w >> 28; t, n, sauts, suite = s.arm2(w, p)
        if c == 15: return "invalide();return;", 4, [], False
        if c != 14: return f"if({CC[c]}){{{t}}}", n, sauts, True
        return t, n, sauts, suite

    def arm2(s, w, p):
        N = lambda t: (t, 4, [], True); pc = p + 8 + s.dec; reg = lambda r: f"{pc:#x}u" if r == 15 else f"R[{r}]"
        rn, rd, rs, rm = w >> 16 & 15, w >> 12 & 15, w >> 8 & 15, w & 15; L = w >> 20 & 1
        lie = p - 4 >= s.a and p - 4 in s.ins and (u32(p - 4) == 0xE1A0E00F or u32(p - 4) & 0xFFFFFF00 == 0xE28FE000)
        if w & 0x0FFFFFF0 == 0x012FFF10:
            if lie: return N(f"appel({reg(rm)});")
            return f"RETOUR_BX({reg(rm)});", 4, [], False
        if w >> 25 & 7 == 5:
            c = p + 8 + sx(w & 0xFFFFFF, 24) * 4
            if not dans(c): return "invalide();return;", 4, [], False
            if w >> 24 & 1:
                if s.dec: return N(f"R[14]={p + 4 + s.dec:#x}u;appel({c + s.dec:#x}u);")
                s.appels.add((c, False)); return N(f"R[14]={p + 4:#x}u;f_{c:08X}();")
            return f"{'BOUCLE(' if c <= p else 'goto '}L{c:08X}{')' if c <= p else ''};", 4, [c], False
        if w & 0x0FC000F0 == 0x00000090:
            t = f"R[{rn}]=R[{rm}]*R[{rs}]" + (f"+R[{rd}]" if w >> 21 & 1 else "") + ";"; return N(t + (f"ZN=R[{rn}];" if L else ""))
        if w & 0x0F8000F0 == 0x00800090:
            ty = "s64" if w >> 22 & 1 else "u64"; c1 = "(s64)(s32)" if w >> 22 & 1 else "(u64)"
            t = f"{{u64 q=(u64)({c1}R[{rm}]*{c1}R[{rs}]);" + (f"q+=((u64)R[{rn}]<<32)|R[{rd}];" if w >> 21 & 1 else "") + f"R[{rd}]=(u32)q;R[{rn}]=(u32)(q>>32);" + (f"ZN=(u32)(q>>32)|((u32)q!=0);" if L else "") + "}"
            return N(t)
        if w & 0x0FB00FF0 == 0x01000090:
            b = w >> 22 & 1; return N(f"{{u32 a=R[{rn}],v=R[{rm}];R[{rd}]=" + (f"r8(a);w8(a,v);" if b else "r32(a);w32(a,v);") + "}")
        if w & 0x0E000090 == 0x90 and w & 0x60:
            off = f"{(w >> 4 & 0xF0) | w & 15}" if w >> 22 & 1 else f"R[{rm}]"; up = "+" if w >> 23 & 1 else "-"; P, W = w >> 24 & 1, w >> 21 & 1; k = w >> 5 & 3
            t = f"{{u32 b={reg(rn)},a=b" + (f"{up}{off}" if P else "") + ";"; wb = (f"R[{rn}]=" + ("a" if P else f"b{up}{off}") + ";") if not P or W else ""
            if L: v = {1: "r16(a)", 2: "(u32)(s32)(s8)r8(a)", 3: "(u32)(s32)(s16)r16(a)"}[k]; return N(t + f"u32 v={v};{wb}R[{rd}]=v;}}")
            return N(t + (f"w16(a,{reg(rd)});" if k == 1 else "invalide();") + wb + "}")
        if w & 0x0FBF0FFF == 0x010F0000: return N(f"R[{rd}]=lire_psr({w >> 22 & 1},ZN,CF,VF);")
        if w & 0x0DB0F000 == 0x0120F000:
            a, v, _ = s.op2(w, p, False); return N(f"{{{a}ecrire_psr({w >> 22 & 1},{w >> 16 & 15},{v});}}")
        if w >> 26 & 3 == 0:
            op = w >> 21 & 15; a, v, c = s.op2(w, p, L); A = f"{p + (12 if not w >> 25 & 1 and w >> 4 & 1 else 8) + s.dec:#x}u" if rn == 15 else f"R[{rn}]"; D = f"R[{rd}]"
            if rd == 15 and op not in (8, 9, 10, 11):
                e = {13: v, 4: f"{A}+{v}", 2: f"{A}-{v}", 15: f"~{v}", 12: f"{A}|{v}", 0: f"{A}&{v}"}.get(op)
                return (f"{{{a}RETOUR_BX(({e})&~1u);}}" if e else "invalide();return;"), 4, [], False
            if op in (0, 1, 8, 9, 12, 13, 14, 15):
                e = {0: f"{A}&{v}", 1: f"{A}^{v}", 8: f"{A}&{v}", 9: f"{A}^{v}", 12: f"{A}|{v}", 13: v, 14: f"{A}&~{v}", 15: f"~{v}"}[op]
                if op in (8, 9): return N(f"{{{a}u32 k={c};ZN={e};CF=k;}}")
                return N(f"{{{a}" + (f"u32 k={c};ZN={D}={e};CF=k;" if L else f"{D}={e};") + "}")
            if op in (10, 11): return N(f"{{{a}{'CMP' if op == 10 else 'CMN'}({A},{v});}}")
            if L: return N(f"{{{a}" + {2: f"SUBS({D},{A},{v})", 3: f"SUBS({D},{v},{A})", 4: f"ADDS({D},{A},{v})", 5: f"ADCS({D},{A},{v})", 6: f"SBCS({D},{A},{v})", 7: f"SBCS({D},{v},{A})"}[op] + ";}")
            return N(f"{{{a}{D}=" + {2: f"{A}-{v}", 3: f"{v}-{A}", 4: f"{A}+{v}", 5: f"{A}+{v}+CF", 6: f"{A}-{v}-!CF", 7: f"{v}-{A}-!CF"}[op] + ";}")
        if w >> 26 & 3 == 1:
            if w >> 25 & 1 and w >> 4 & 1: return "invalide();return;", 4, [], False
            off = s.op2(w & ~(1 << 25), p, False)[1] if w >> 25 & 1 else str(w & 0xFFF); up = "+" if w >> 23 & 1 else "-"; P, W, b = w >> 24 & 1, w >> 21 & 1, w >> 22 & 1
            if rn == 15 and L and not b and not w >> 25 & 1 and P and rd != 15:
                a = p + 8 + (int(off) if up == "+" else -int(off)); return N(f"R[{rd}]={u32(a):#x}u;") if dans(a) else N("invalide();")
            t = f"{{u32 b={reg(rn)},a=b" + (f"{up}{off}" if P else "") + ";"; wb = (f"R[{rn}]=" + ("a" if P else f"b{up}{off}") + ";") if not P or W else ""
            if L:
                if rd == 15: return t + f"u32 v=r32(a);{wb}RETOUR_BX(v&~1u);}}", 4, [], False
                return N(t + f"u32 v={'r8' if b else 'r32'}(a);{wb}R[{rd}]=v;}}")
            return N(t + f"{'w8' if b else 'w32'}(a,{f'{pc + 4:#x}u' if rd == 15 else f'R[{rd}]'});{wb}}}")
        if w >> 25 & 7 == 4:
            l = [i for i in range(16) if w >> i & 1]; P, U, S, W = w >> 24 & 1, w >> 23 & 1, w >> 22 & 1, w >> 21 & 1; n = len(l)
            if not n: return "invalide();return;", 4, [], False
            bas = (0 if not P else 4) if U else (-4 * n + (0 if P else 4)); t = f"{{u32 b=R[{rn}],a=b+{bas}u;" if bas >= 0 else f"{{u32 b=R[{rn}],a=b-{-bas}u;"; wb = f"R[{rn}]=b{'+' if U else '-'}{4*n};" if W else ""
            if L:
                if rn in l: wb = ""
                t += wb + "".join(f"R[{r}]=r32(a+{4*i});" for i, r in enumerate(l) if r != 15)
                if 15 in l: return t + f"u32 v=r32(a+{4*(n-1)});RETOUR_BX(v&~1u);}}", 4, [], False
                return N(t + "}")
            return N(t + "".join(f"w32(a+{4*i},{f'{pc + 4:#x}u' if r == 15 else f'R[{r}]'});" for i, r in enumerate(l)) + wb + "}")
        if w >> 24 & 15 == 15: return N(f"swi({w >> 16 & 255});")
        return "invalide();return;", 4, [], False

    def texte(s, nom):
        l = [f"void {nom}(void){{RETOUR;u32 ZN=0,CF=0,VF=0;ENTREE({s.a + s.dec:#x}u);" + CROCHETS.get(s.a, "")]
        ordre = sorted(s.ins)
        if ordre[0] != s.a: l.append(f"goto L{s.a:08X};"); s.cibles.add(s.a)
        k = 0
        for i, p in enumerate(ordre):
            txt, n, suite = s.ins[p]; k += 1
            if p in s.cibles: l.append(f"L{p:08X}:;")
            if not suite or p + n in s.cibles or "BOUCLE" in txt or "f_" in txt or "appel" in txt or "swi" in txt or "goto" in txt: l.append(f"T({k});"); k = 0
            txt = re.sub(r"BOUCLE\(L([0-9A-F]{8})\)|goto L([0-9A-F]{8})", lambda m: m[0] if int(m[1] or m[2], 16) in s.ins else "{invalide();return;}", txt)
            l.append(txt)
            if suite and (i + 1 == len(ordre) or ordre[i + 1] != p + n):
                l.append(f"goto L{p + n:08X};" if p + n in s.ins else "invalide();return;")
                if p + n in s.ins and p + n not in s.cibles: s.cibles.add(p + n); return s.texte(nom)
        l.append("}"); return "\n".join(l)


def valide(a, thumb):
    """Debut de fonction plausible."""
    if not dans(a): return False
    if thumb: h = u16(a); return h not in (0, 0xFFFF) and Fonction_ok(a)
    return a % 4 == 0 and u32(a) >> 28 == 14
def Fonction_ok(a):
    f = object.__new__(Fonction); f.a, f.t, f.dec = a, True, 0; f.ins = {}; f.cibles = set(); f.appels = set(); p = a
    for _ in range(12):
        if not dans(p + 4): return False
        txt, n, sauts, suite = f.thumb(p); f.ins[p] = (txt, n, suite)
        if "invalide" in txt or "saut_inconnu" in txt: return False
        if not suite: return True
        p += n
    return True


fonctions = {}; faire = [(B, False), (0x08000104, False)]
code = lambda a: B <= a < B + FIN_CODE or B + EXTRA[0] <= a < B + EXTRA[1]
# pointeurs de fonctions dans les donnees et les litteraux
for o in range(0, len(rom) - 3, 4):
    v = struct.unpack_from("<I", rom, o)[0]
    if v & 1 and code(v & ~1) and valide(v & ~1, True): faire.append((v & ~1, True))
if os.path.exists("entrees.txt"): faire += [(int(v, 0) & ~1, bool(int(v, 0) & 1)) for v in open("entrees.txt").read().split()]
print(len(faire), "points d'entree candidats")
while faire:
    a, t = faire.pop()
    if (a, t) in fonctions or not dans(a): continue
    f = fonctions[a, t] = Fonction(a, t)
    faire += list(f.appels)
seuls = {}
for (a, t), f in fonctions.items():
    if a in seuls and seuls[a].t: continue
    seuls[a] = f
print(sum(INTERNE.values()), "sauts longs internes :", " ".join(f"{a:08X}" for a in sorted(INTERNE) if INTERNE[a])[:600])
print(len(seuls), "fonctions,", sum(len(f.ins) for f in seuls.values()), "instructions")

os.makedirs(OUT, exist_ok=True)
class Sortie:
    """Fichier ecrit seulement si son contenu change, pour ne recompiler que le necessaire."""
    def __init__(s, nom): s.p = os.path.join(OUT, nom); s.t = []
    def write(s, x): s.t.append(x)
    def __enter__(s): return s
    def __exit__(s, *a):
        t = "".join(s.t)
        if not os.path.exists(s.p) or open(s.p, newline="").read() != t: open(s.p, "w", newline="").write(t)
liste = sorted(seuls); N = 96; blocs = [[] for _ in range(N)]; zone = (FIN_CODE + N - 5) // (N - 4)
for a in liste:
    o = a - B; blocs[o // zone if o < FIN_CODE else N - 4 + min(3, (o - FIN_CODE) // 0x80000)].append(a)
with Sortie("fonctions.h") as h:
    for a in liste: h.write(f"void f_{a:08X}(void);\n")
for i, b in enumerate(blocs):
    with Sortie(f"code{i:02d}.c") as c:
        c.write('#include "../src/jeu.h"\n#include "fonctions.h"\n'); c.write("\n".join(seuls[a].texte(f"f_{a:08X}") for a in b)); c.write("\n")
with Sortie("table.c") as c:
    c.write('#include "../src/jeu.h"\n#include "fonctions.h"\n')
    ram = []
    for src, dst, n in COPIES:
        dec = dst - src; faire = [(src, True), (src, False)] if False else []; vus = {}
        ent = [(int(x, 0)) for x in []]
        ram.append((src, dst, n))
    c.write("const Entree table_fonctions[]={\n" + "".join(f"{{{a:#x}u,f_{a:08X}}},\n" for a in liste) + f"}};\nconst int nb_fonctions={len(liste)};\n")
# code execute en RAM : entrees donnees sous la forme src:dst:entree (bit 0 = Thumb)
with Sortie("ram.c") as c:
    c.write('#include "../src/jeu.h"\n#include "fonctions.h"\n'); noms = []
    for src, dst, ent in COPIES:
        t = bool(ent & 1); a = ent & ~1; f = Fonction(a, t, dst - src); nom = f"ram_{a + dst - src:08X}"; c.write(f.texte(nom) + "\n"); noms.append((a + dst - src, nom))
    c.write("const Entree table_ram[]={\n" + "".join(f"{{{a:#x}u,{n}}},\n" for a, n in noms) + f"{{0,0}}}};\nconst int nb_ram={len(noms)};\n")
print("C genere :", sum(os.path.getsize(p) for p in glob.glob(os.path.join(OUT, "*.c"))) // 1024, "Ko")
