#!/usr/bin/env python3
"""Cut each Australian state's street (vector) map from OpenFreeMap's weekly planet PMTiles
into an MBTiles file, the same way the TrackMap app does on the phone, so the files can be
hosted on R2 and downloaded whole.

Usage: python3 -I make_street_states.py OUT_DIR [state ...]     (states: wa nt sa qld nsw vic tas)
Writes OUT_DIR/street-<state>.mbtiles. Uses at most 4 parallel requests, as OpenFreeMap asks.
Map data © OpenStreetMap contributors (ODbL); tiles © OpenMapTiles (CC BY) via OpenFreeMap.
"""
import concurrent.futures as cf, gzip, math, os, sqlite3, struct, sys, time, urllib.request

UA = "TrackMap-tools/1.0 (state extracts for the TrackMap app)"
BOUNDS = {  # west, south, east, north (as in the app's AusState)
    "wa": (112.9, -35.2, 129.1, -13.6), "nt": (128.9, -26.1, 138.1, -10.8),
    "sa": (128.9, -38.2, 141.1, -25.9), "qld": (137.9, -29.3, 153.7, -9.0),
    "nsw": (140.9, -37.6, 153.7, -28.1), "vic": (140.9, -39.2, 150.1, -33.9),
    "tas": (143.8, -43.7, 148.5, -39.5),
}
NAMES = {"wa": "Western Australia", "nt": "Northern Territory", "sa": "South Australia",
         "qld": "Queensland", "nsw": "New South Wales and ACT", "vic": "Victoria", "tas": "Tasmania"}


def get(url, rng=None, tries=6):
    for attempt in range(tries):
        try:
            h = {"User-Agent": UA}
            if rng:
                h["Range"] = f"bytes={rng[0]}-{rng[1]}"
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=300) as r:
                data = r.read()
            if rng and len(data) != rng[1] - rng[0] + 1:
                raise IOError(f"short read {len(data)}")
            return data
        except Exception as e:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def tile_id(z, x, y):
    acc = sum(1 << (2 * i) for i in range(z))
    n = 1 << z
    d, s = 0, n // 2
    while s > 0:
        rx = 1 if x & s else 0
        ry = 1 if y & s else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x, y = n - 1 - x, n - 1 - y
            x, y = y, x
        s //= 2
    return acc + d


def parse_dir(d):
    i = 0
    def varint():
        nonlocal i
        r = shift = 0
        while True:
            c = d[i]; i += 1
            r |= (c & 0x7F) << shift
            if c < 0x80:
                return r
            shift += 7
    n = varint()
    ids, last = [], 0
    for _ in range(n):
        last += varint(); ids.append(last)
    runs = [varint() for _ in range(n)]
    lens = [varint() for _ in range(n)]
    offs = []
    for k in range(n):
        v = varint()
        offs.append(offs[k - 1] + lens[k - 1] if v == 0 and k > 0 else v - 1)
    return [(ids[k], offs[k], lens[k], runs[k]) for k in range(n)]


def tile_xy(lon, lat, z):
    n = 1 << z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def coalesce(ranges, gap, max_size=64 << 20):
    out, start, end, parts = [], 0, 0, []
    for o, l in sorted(ranges):
        if parts and o <= end + gap and o + l - start <= max_size:
            end = max(end, o + l); parts.append((o, l))
        else:
            if parts:
                out.append((start, end, parts))
            start, end, parts = o, o + l, [(o, l)]
    if parts:
        out.append((start, end, parts))
    return out


def extract(state, out_dir, source, map_date, header):
    root_off, root_len, leaf_off, data_off = (struct.unpack_from("<Q", header, o)[0] for o in (8, 16, 40, 56))
    max_zoom = min(header[101], 14)
    w, s, e, n = BOUNDS[state]
    wanted = {}
    for z in range(max_zoom + 1):
        x0, y0 = tile_xy(w, n, z); x1, y1 = tile_xy(e, s, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                wanted[tile_id(z, x, y)] = (z, x, y)
    ids = sorted(wanted)
    import bisect
    def any_wanted(a, b):
        i = bisect.bisect_left(ids, a)
        return i < len(ids) and ids[i] < b

    tiles = []
    level = parse_dir(gzip.decompress(get(source, (root_off, root_off + root_len - 1))))
    for _ in range(4):
        leaves = []
        for i, (tid, off, ln, run) in enumerate(level):
            end = level[i + 1][0] if i + 1 < len(level) else 1 << 64
            if run == 0:
                if any_wanted(tid, end):
                    leaves.append((off, ln))
            elif any_wanted(tid, tid + run):
                tiles.append((tid, off, ln, run))
        if not leaves:
            break
        nxt = []
        for start, end, parts in coalesce(leaves, 1 << 20):
            data = get(source, (leaf_off + start, leaf_off + end - 1))
            for o, l in parts:
                nxt += parse_dir(gzip.decompress(data[o - start:o - start + l]))
        level = sorted(nxt)

    blobs = {}
    for tid, off, ln, run in tiles:
        i = bisect.bisect_left(ids, tid)
        while i < len(ids) and ids[i] < tid + run:
            blobs.setdefault(off, [ln, []])[1].append(wanted[ids[i]])
            i += 1
    chunks = coalesce([(o, v[0]) for o, v in blobs.items()], 64 << 10, 16 << 20)
    total = sum(c[1] - c[0] for c in chunks)

    path = os.path.join(out_dir, f"street-{state}.mbtiles")
    tmp = path + ".part"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE metadata (name TEXT, value TEXT);
        CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);
        CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row);""")
    meta = {"name": f"OpenFreeMap {NAMES[state]}", "format": "pbf", "type": "baselayer",
            "bounds": f"{w},{s},{e},{n}", "minzoom": "0", "maxzoom": str(max_zoom), "version": map_date,
            "attribution": "© OpenStreetMap contributors (ODbL); © OpenMapTiles; OpenFreeMap"}
    db.executemany("INSERT INTO metadata VALUES (?, ?)", meta.items())
    done = written = 0
    with cf.ThreadPoolExecutor(4) as pool:
        futures = {pool.submit(get, source, (data_off + c[0], data_off + c[1] - 1)): c for c in chunks}
        for f in cf.as_completed(futures):
            start, end, parts = futures[f]
            data = f.result()
            rows = []
            for o, l in parts:
                blob = data[o - start:o - start + l]
                for z, x, y in blobs[o][1]:
                    rows.append((z, x, (1 << z) - 1 - y, blob))
            db.executemany("INSERT OR REPLACE INTO tiles VALUES (?, ?, ?, ?)", rows)
            written += len(rows)
            done += end - start
            print(f"\r{state}: {done >> 20} of {total >> 20} MB", end="", flush=True)
    db.commit(); db.close()
    os.replace(tmp, path)
    print(f"\r{state}: {written} tiles, {os.path.getsize(path) >> 20} MB, map {map_date}        ")


def main():
    out_dir = sys.argv[1]
    states = sys.argv[2:] or list(BOUNDS)
    os.makedirs(out_dir, exist_ok=True)
    index = get("https://btrfs.openfreemap.com/files.txt").decode()
    path = sorted(p for p in index.split("\n") if p.startswith("areas/planet/") and p.endswith("/tiles.pmtiles"))[-1]
    source = "https://btrfs.openfreemap.com/" + path
    map_date = path.split("/")[2][:8]
    header = get(source, (0, 126))
    print("Planet", map_date)
    for s in states:
        extract(s, out_dir, source, map_date, header)


if __name__ == "__main__":
    main()
