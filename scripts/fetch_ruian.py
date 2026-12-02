import json, re, sqlite3, requests
from shapely.geometry import shape, mapping
from shapely.ops import transform
from pyproj import Transformer

BASE = "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/Prohlizeci_sluzba_nad_daty_RUIAN/MapServer"
meta = requests.get(BASE, params={"f": "json"}, timeout=30).json()
layer_id = next((l["id"] for l in meta.get("layers", []) if "obvod" in l["name"].lower()), None)
assert layer_id is not None, f"Vrstvy: {[(l['id'], l['name']) for l in meta.get('layers', [])]}"
print("Vrstva ID:", layer_id)
r = requests.get(f"{BASE}/{layer_id}/query", params={"where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson"}, timeout=60)
data = r.json()
t = Transformer.from_crs(4326, 5514, always_xy=True).transform
feats, areas = [], {}
for f in data["features"]:
    nazev = next((str(v) for v in f["properties"].values() if isinstance(v, str) and re.match(r"^Praha\s+\d+$", v.strip())), "")
    m = re.match(r"Praha\s+(\d+)", nazev)
    if not m: continue
    n = int(m.group(1))
    g = shape(f["geometry"])
    km2 = round(transform(t, g).area / 1e6, 2)
    areas[n] = km2
    print(f"Praha {n}: {km2} km2")
    feats.append({"type": "Feature", "properties": {"n": n, "name": f"Praha {n}"}, "geometry": mapping(g.simplify(1e-4, preserve_topology=True))})
feats.sort(key=lambda x: x["properties"]["n"])
assert len(feats) == 22, f"Stazeno {len(feats)}"
json.dump({"type": "FeatureCollection", "features": feats}, open("data/praha.geojson", "w", encoding="utf-8"))
db = sqlite3.connect("data/game.db")
for n, km2 in areas.items(): db.execute("update districts set area=? where n=?", (km2, n))
db.commit()
print("HOTOVO!")
