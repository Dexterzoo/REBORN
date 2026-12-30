# By DexterZoo
"""Entre par chaque porte du jeu, joue au hasard, liste les arrets."""
import subprocess, re, collections, concurrent.futures as cf, os, sys
l=open('essais/ent.txt').read().split('mem 3000000 8000 essais/e1.iw')[0]; N=int(sys.argv[1]) if len(sys.argv)>1 else 5000; os.makedirs('essais/ent',exist_ok=True)
def essai(k):
    n=f'essais/ent/{k:02x}.txt'; open(n,'w').write(l.replace('touches HAUT 60',f'force 3002c4c {k:x} 1\ntouches HAUT 60')+f'touches RIEN 200\nforce 0 0 1\nsalle\nphoto essais/ent/{k:02x}.bmp\nhasard {k*977+5} {N}\nphoto essais/ent/{k:02x}b.bmp\nsalle\n')
    try: s=subprocess.run(['./zelda.exe','../essais/alttp_minish_essai6.gba','--essai',n],capture_output=True,text=True,timeout=100,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS); return k,s.stdout+s.stderr
    except subprocess.TimeoutExpired: return k,'BLOQUE'
er=collections.defaultdict(list); salles={}
with cf.ThreadPoolExecutor(6) as e:
    for k,s in e.map(essai,range(0x85)):
        salles[k]=re.findall(r'SALLE (\w+) module (\d+)',s)
        if 'fin du script' not in s: er[re.sub(r'image \d+ ligne \d+ : |sp=\w+','',s[s.find('ARRET'):])[:260] if 'ARRET' in s else 'BLOQUE'].append(f'{k:02x}')
print(sum(bool(v) for v in salles.values()),'entrees,',len({v[0][0] for v in salles.values() if v}),'salles differentes ; en echec :',sum(map(len,er.values())))
for m,v in er.items(): print(v,m)
print('modules a la fin',collections.Counter(v[-1][1] for v in salles.values() if v))
