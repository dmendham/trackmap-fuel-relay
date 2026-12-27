#!/usr/bin/env python3
"""Build places.sqlite: every named place and street in Australia from OpenStreetMap, for
searching on the phone with no signal.

Usage: python3 -I make_places.py AU_OSM_PBF WORK_DIR OUT_SQLITE DATE
Needs osmium-tool and shapely. DATE is the OpenStreetMap data date, YYYYMMDD.

Tables: s(id, name, area, c, st, x, y)  one row per place, and per street in each suburb;
                                    x and y are degrees x 1e5, c is a category below,
                                    st is the state's place in STATES (-1: none)
        f                           full-text index of the names and suburbs (rowid = s.id)
        w(w, n)                     every word used, for spelling mistakes
        meta(k, v)                  version, counts
"""
import collections, json, os, re, sqlite3, subprocess, sys, unicodedata
import numpy as np
import shapely
from shapely.geometry import shape

# Category numbers are used by the app (PlaceIndex.swift): add new ones at the end.
STREET = 0
CATS = {"fuel": 1, "charger": 2, "food": 3, "cafe": 4, "camping": 5, "park": 6, "stay": 7, "health": 8, "toilets": 9,
        "shop": 10, "groceries": 11, "sight": 12, "nature": 13, "transport": 14, "education": 15, "sport": 16,
        "service": 17, "pub": 18, "rest": 19}
FILTERS = ["nwr/amenity", "nwr/shop", "nwr/tourism", "nwr/leisure", "nwr/office", "nwr/healthcare", "nwr/historic",
           "nwr/natural=peak,beach,bay,cape,cave_entrance,spring,hot_spring,gorge,valley,cliff,water,ridge,arch,rock,bare_rock,stone,peninsula,mountain_range,volcano,sinkhole,dune,glacier,reef", "nwr/place=island,islet",
           "nwr/aeroway=aerodrome,terminal", "nwr/railway=station,halt,tram_stop", "nwr/waterway=waterfall",
           "nwr/craft", "nwr/club", "nwr/man_made=lighthouse,pier,tower,communications_tower,observatory,windmill,obelisk", "nwr/highway=rest_area,services",
           "nwr/boundary=national_park,protected_area", "nwr/emergency=ambulance_station", "nwr/landuse=cemetery"]
ROADS = "motorway,trunk,primary,secondary,tertiary,unclassified,residential,living_street,service,track,pedestrian,road"
STATES = ["Western Australia", "Northern Territory", "South Australia", "Queensland", "New South Wales", "Victoria",
          "Tasmania", "Australian Capital Territory"]   # the app's order: add, don't rearrange
# Worth listing without a name, by category only.
UNNAMED = {"toilets": "Toilets", "fuel": "Fuel", "charger": "EV charger", "camping": "Camp site", "rest": "Rest area"}
SKIP = {"parking", "parking_space", "bench", "waste_basket", "recycling", "bicycle_parking", "shelter", "grave_yard_plot",
        "vending_machine", "post_box", "telephone", "bbq", "drinking_water", "parking_entrance", "motorcycle_parking",
        "taxi", "waste_disposal", "loading_dock", "clock", "table", "lounger"}


def category(t):
    a, s, u, l, n = t.get("amenity"), t.get("shop"), t.get("tourism"), t.get("leisure"), t.get("natural")
    if a == "fuel": return "fuel"
    if a == "charging_station": return "charger"
    if a in ("cafe", "ice_cream"): return "cafe"
    if a in ("pub", "bar", "biergarten"): return "pub"
    if a in ("restaurant", "fast_food", "food_court") or s in ("bakery", "pastry"): return "food"
    if s in ("supermarket", "convenience", "greengrocer", "butcher", "general"): return "groceries"
    if u in ("camp_site", "caravan_site", "camp_pitch"): return None if u == "camp_pitch" else "camping"
    if u in ("hotel", "motel", "hostel", "guest_house", "chalet", "apartment", "alpine_hut", "wilderness_hut"): return "stay"
    if a in ("hospital", "pharmacy", "clinic", "doctors", "dentist", "veterinary") or t.get("healthcare"): return "health"
    if a == "toilets": return "toilets"
    if t.get("highway") in ("rest_area", "services"): return "rest"
    if a in ("school", "university", "college", "kindergarten", "childcare", "library"): return "education"
    if t.get("aeroway") or t.get("railway") or a in ("ferry_terminal", "bus_station", "car_rental"): return "transport"
    if t.get("boundary") or l in ("park", "nature_reserve", "garden", "dog_park", "playground", "recreation_ground"): return "park"
    if n or t.get("waterway") or t.get("place"): return "nature"
    if u in ("artwork", "information"): return None
    if u or t.get("historic") or t.get("man_made") or a in ("theatre", "cinema", "arts_centre", "place_of_worship"): return "sight"
    if s: return "shop"
    if l: return "sport"
    if a in SKIP: return None
    if a or t.get("office") or t.get("craft") or t.get("club") or t.get("emergency") or t.get("landuse"): return "service"
    return None


def run(*a): subprocess.run(a, check=True)


def features(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip("\x1e\n")
            if line: yield json.loads(line)


def middle(g):
    """A point on or in the thing."""
    if g["type"] == "Point": return g["coordinates"]
    if g["type"] == "LineString": return g["coordinates"][len(g["coordinates"]) // 2]
    p = shape(g).representative_point()
    return p.x, p.y


def finder(path, levels):
    """Which boundary of these admin levels is around a point; the smallest one wins."""
    geoms, names = [], []
    for f in features(path):
        t = f["properties"]
        if t.get("admin_level") in levels and t.get("name") and "Polygon" in f["geometry"]["type"]:
            geoms.append(shape(f["geometry"])); names.append(t["name"])
    print("boundaries", levels, len(names), flush=True)
    geoms = np.array(geoms); size = shapely.area(geoms); shapely.prepare(geoms)
    tree = shapely.STRtree(geoms)

    def find(xy):
        out = [""] * len(xy); best = np.full(len(xy), np.inf); xy = np.asarray(xy, float)
        # Boxes first, then each boundary (prepared, so it's quick) against its own points.
        pi, gi = tree.query(shapely.points(xy)); order = np.argsort(gi, kind="stable"); pi, gi = pi[order], gi[order]
        for part in np.split(np.arange(len(gi)), np.flatnonzero(np.diff(gi)) + 1):
            if not len(part): continue
            g, ps = gi[part[0]], pi[part]
            for p in ps[shapely.contains_xy(geoms[g], xy[ps, 0], xy[ps, 1])]:
                if size[g] < best[p]: best[p] = size[g]; out[p] = names[g]
        return out
    return find


def words(text):
    """Lower-case words without accents: "Uluṟu" is found by typing uluru."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def main(pbf, work, out, date):
    os.makedirs(work, exist_ok=True)
    j = lambda n: os.path.join(work, n)
    for name, filt in () if os.environ.get("REUSE") else (("poi", FILTERS), ("roads", ["w/highway=" + ROADS]), ("adm", ["r/boundary=administrative"])):
        run("osmium", "tags-filter", pbf, *filt, "-o", j(name + ".osm.pbf"), "--overwrite")
        run("osmium", "export", j(name + ".osm.pbf"), "-f", "geojsonseq", "-o", j(name + ".seq"), "--overwrite",
            *(["--geometry-types=polygon"] if name == "adm" else ["--geometry-types=linestring"] if name == "roads" else []))
    find = finder(j("adm.seq"), ("9", "10"))
    in_state = finder(j("adm.seq"), ("4",))
    states = lambda pts: [STATES.index(n) if n in STATES else -1 for n in in_state(pts)]

    # Places. The same place is often drawn twice (a point and a building): keep one.
    got, xy = [], []
    for f in features(j("poi.seq")):
        t = f["properties"]; c = category(t)
        if not c: continue
        name = t.get("name") or t.get("brand") or (t.get("operator") if c in ("fuel", "charger") else None)
        # A station is mapped as "Flinders Street": people type "Flinders Street Station".
        if name and t.get("railway") in ("station", "halt") and "station" not in name.lower(): name += " Station"
        plain = name or UNNAMED.get(c)
        if not plain or t.get("access") == "private": continue
        if f["geometry"]["type"] == "LineString" and c not in ("nature", "sight", "transport"): continue
        extra = " ".join(filter(None, (t.get("name:en") if t.get("name:en") != name else None, t.get("alt_name"), t.get("old_name"), t.get("official_name"), t.get("short_name"), t.get("brand") if t.get("brand") != name else None)))
        got.append((plain, CATS[c], extra, bool(name))); xy.append(middle(f["geometry"]))
    areas, sts = find(xy), states(xy)
    rows, seen = [], {}
    for (name, c, extra, named), (x, y), area, st in zip(got, xy, areas, sts):
        key = (name.lower(), c); near = seen.setdefault(key, [])
        if any(abs(x - a) < 0.003 and abs(y - b) < 0.003 for a, b in near) and named: continue
        near.append((x, y)); rows.append((name, area, c, round(x * 1e5), round(y * 1e5), extra if named else None, st))
    print("places", len(rows), collections.Counter(r[2] for r in rows), flush=True)

    # Streets: one row per name in each suburb, at the point nearest its middle there.
    names, pts = [], []
    for f in features(j("roads.seq")):
        t = f["properties"]; n = t.get("name")
        if not n: continue
        co = f["geometry"]["coordinates"]; step = max(1, len(co) // 6)
        for p in co[step // 2::step]: names.append(n); pts.append(p)
    G = collections.defaultdict(list)
    for n, p, a, st in zip(names, pts, find(pts), states(pts)): G[(n, a, st)].append(p)
    for (n, a, st), P in G.items():
        q = np.array(P); m = np.median(q, axis=0); x, y = q[((q - m) ** 2).sum(1).argmin()]
        rows.append((n, a, STREET, round(x * 1e5), round(y * 1e5), "", st))
    print("streets", len(G), flush=True)

    rows.sort(key=lambda r: (r[2], r[4], r[3]))
    if os.path.exists(out): os.remove(out)
    db = sqlite3.connect(out)
    db.executescript("pragma page_size=4096;"
                     "create table s(id integer primary key, name text, area text, c int, st int, x int, y int);"
                     "create virtual table f using fts5(t, content='', prefix='2 3', detail='none');"
                     "create table w(w text primary key, n int) without rowid;"
                     "create table meta(k text primary key, v text);")
    W = collections.Counter()
    for i, (name, area, c, x, y, extra, st) in enumerate(rows, 1):
        db.execute("insert into s values(?,?,?,?,?,?,?)", (i, name, area, c, st, x, y))
        if extra is None: continue
        w = words(f"{name} {extra} {area}"); W.update(set(w))
        db.execute("insert into f(rowid, t) values(?,?)", (i, " ".join(w)))
    db.executemany("insert into w values(?,?)", W.items())
    db.execute("create index sc on s(c, y)")
    db.executemany("insert into meta values(?,?)", [("version", date), ("format", "1"), ("rows", str(len(rows))), ("streets", str(len(G)))])
    db.execute("insert into f(f) values('optimize')"); db.commit(); db.execute("vacuum"); db.close()
    print(f"{out}: {len(rows)} rows, {os.path.getsize(out) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
