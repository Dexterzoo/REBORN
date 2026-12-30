# By DexterZoo
"""monde_plat.py x y l h zoom sortie.png : decoupe du monde a plat (pixels), grille de 64 px facultative ; lit essais/monde.bin"""
import sys, struct, zlib
x,y,l,h,z=map(int,sys.argv[1:6]); d=open('essais/monde.bin','rb').read(); o=1<<20; r=b''
for j in range(h):
    s=d[o+((y+j)*4096+x)*2:][:l*2]; q=b''
    for i in range(l):
        c=s[2*i]|s[2*i+1]<<8; q+=bytes(((c&31)*8,(c>>5&31)*8,(c>>10&31)*8))*z
    r+=(b'\0'+q)*z
def c(n,b): return struct.pack('>I',len(b))+n+b+struct.pack('>I',zlib.crc32(n+b))
open(sys.argv[6],'wb').write(b'\x89PNG\r\n\x1a\n'+c(b'IHDR',struct.pack('>IIBBBBB',l*z,h*z,8,2,0,0,0))+c(b'IDAT',zlib.compress(r))+c(b'IEND',b''))
