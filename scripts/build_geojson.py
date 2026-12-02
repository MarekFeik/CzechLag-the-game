#!/usr/bin/env python3
"""Stáhne 57 městských částí (IPR Praha, ArcGIS), sloučí je do 22 správních obvodů
a uloží data/praha.geojson (vlastnost "n" = číslo obvodu). Vypíše i rozlohy v km².
Použití:  pip install requests shapely pyproj  &&  python scripts/build_geojson.py [cílový_soubor]"""
import json,re,sys,unicodedata,requests
from shapely.geometry import shape,mapping
from shapely.ops import unary_union,transform
from pyproj import Transformer
URL="https://services-eu1.arcgis.com/Pw9uwkAZqkfeml1t/ArcGIS/rest/services/PrahaFeatureService/FeatureServer/14/query"
# správní obvod -> městské části (normalizované názvy bez „Praha“ a diakritiky)
SO={1:["1"],2:["2"],3:["3"],4:["4","kunratice"],5:["5","slivenec"],
6:["6","predni kopanina","lysolaje","nebusice","suchdol"],7:["7","troja"],
8:["8","dolni chabry","brezinoves","dablice"],9:["9"],10:["10"],
11:["11","seberov","ujezd","kreslice"],12:["12","libus"],13:["13","reporyje"],14:["14","dolni pocernice"],
15:["15","dolni mecholupy","dubec","petrovice","sterboholy"],
16:["16","lipence","lochkov","velka chuchle","zbraslav"],17:["17","zlicin"],18:["18","cakovice"],
19:["19","satalice","vinor"],20:["20"],21:["21","klanovice","bechovice","kolodeje"],
22:["22","benice","kolovraty","kralovice","nedvezi"]}
EXPECT=[1,1,1,2,2,5,2,4,1,1,4,2,2,2,5,5,2,2,3,1,4,5]  # počty MČ v obvodech podle ČSÚ
def norm(s):
    s=unicodedata.normalize("NFD",str(s)).encode("ascii","ignore").decode().lower()
    s=" ".join(re.sub(r"[^a-z0-9]+"," ",s).split())
    return re.sub(r"^praha ","",s)
assert [len(SO[i]) for i in range(1,23)]==EXPECT
ALL={m:n for n,ms in SO.items() for m in ms}
out=sys.argv[1] if len(sys.argv)>1 else "data/praha.geojson"
r=requests.get(URL,params={"where":"1=1","outFields":"*","outSR":4326,"f":"geojson"},timeout=60);r.raise_for_status()
fs=r.json()["features"];print(len(fs),"městských částí staženo (očekáváno 57)")
keys=fs[0]["properties"].keys()
key=max(keys,key=lambda k:sum(norm(f["properties"].get(k)) in ALL for f in fs))
print("Sloupec s názvem:",key)
groups={n:[] for n in SO}
bad=[]
for f in fs:
    n=ALL.get(norm(f["properties"].get(key)))
    (groups[n].append(shape(f["geometry"])) if n else bad.append(f["properties"].get(key)))
if bad:sys.exit(f"Nezařazené městské části: {bad} – doplň je do slovníku SO")
miss=[n for n in SO if len(groups[n])!=len(SO[n])]
if miss:sys.exit(f"Počty MČ nesedí u obvodů {miss} – zkontroluj názvy ve sloupci {key}")
t=Transformer.from_crs(4326,5514,always_xy=True).transform
feats=[]
for n in range(1,23):
    g=unary_union(groups[n]);km2=transform(t,g).area/1e6
    print(f"Praha {n}: {km2:.2f} km²")
    feats.append({"type":"Feature","properties":{"n":n,"name":f"Praha {n}"},"geometry":mapping(g.simplify(1e-4,preserve_topology=True))})
import os;os.makedirs(os.path.dirname(out) or ".",exist_ok=True)
json.dump({"type":"FeatureCollection","features":feats},open(out,"w"),ensure_ascii=False)
print("Uloženo:",out)