#!/usr/bin/env python3
"""State topographic base maps as one MBTiles file each, for TrackMap's server.

Usage: python3 make_topo_states.py OUT_DIR tas|qld [TEST_ZOOM]      (needs numpy and GDAL's Python module with WebP)
Tiles are re-saved as WebP. Safe to stop and run again: it carries on where it left off.
Run every December by .github/workflows/topo-maps.yml. TEST_ZOOM stops early, to try it out.
It refuses to finish a map that's suspiciously small (a service that has changed) or too big for R2.

tas: theLIST Basemaps/Topographic, CC BY 3.0 AU © State of Tasmania. To 1:18 000 (zoom 15); zoomed in
     past 12, tiles that are only open sea are left out.
qld: QldMap_Topo, CC BY 4.0 © State of Queensland. To 1:72 000 (zoom 13): one more level adds 2.2 GB,
     which doesn't fit R2's free 10 GB. See-through outside the state, and empty tiles are left out.
Both services allow tile export, but bulk export takes hours for a small area, so this asks for
ready-made tiles, 6 at a time. Don't point it at the TASMAP scans (Tasmap25K and so on): those are
BY-NC-ND, with export off.
"""
import concurrent.futures as cf, http.client, math, multiprocessing as mp, os, sqlite3, sys, threading, time

STATES = {
    "tas": dict(host="services.thelist.tas.gov.au", path="/arcgis/rest/services/Basemaps/Topographic/MapServer/tile",
                box=(143.75, -43.75, 148.55, -39.40),   # with King Island and the Furneaux Group
                zooms=(6, 15), prune_from=12, margin=0, quality=85, tiles_at_least=105_000, mb_at_most=1050,
                name="Topographic · Tasmania", description="Tasmania topographic (theLIST)",
                attribution="Topographic base map from theLIST © State of Tasmania, CC BY 3.0 AU"),
    "qld": dict(host="spatial-gis.information.qld.gov.au", path="/arcgis/rest/services/Basemaps/QldMap_Topo/MapServer/tile",
                box=(137.95, -29.20, 153.65, -9.00),
                zooms=(5, 13), prune_from=9, margin=1, quality=80, tiles_at_least=105_000, mb_at_most=1100,
                name="Topographic · Queensland", description="Queensland topographic (QldMap)",
                attribution="Topographic base map © State of Queensland (Department of Natural Resources and Mines, "
                            f"Manufacturing and Regional and Rural Development) {time.strftime('%Y')}, CC BY 4.0"),
}
local = threading.local()


def tile_xy(lon, lat, z):
    n = 1 << z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def fetch(cfg, t):
    z, x, y = t
    for attempt in range(6):
        try:
            if not getattr(local, "c", None):
                local.c = http.client.HTTPSConnection(cfg["host"], timeout=30)
            local.c.request("GET", f"{cfg['path']}/{z}/{y}/{x}", headers={"User-Agent": "TrackMap-tools/1.0"})
            r = local.c.getresponse()
            body = r.read()
            if r.status == 200:
                return t, body
            if r.status == 404:
                return t, b""
        except Exception:
            pass
        local.c = None
        time.sleep(2 * (attempt + 1))
    return t, None


def convert(job):
    """PNG → (WebP, whether there's anything there but sea or nothing at all)."""
    from osgeo import gdal
    import numpy as np
    gdal.UseExceptions()
    quality, t, png = job
    if not png:
        return t, png, False
    name = "/vsimem/%d-%d-%d" % t
    gdal.FileFromMemBuffer(name + ".png", png)
    src = gdal.Open(name + ".png")
    if src.RasterCount == 1 and src.GetRasterBand(1).GetColorTable():
        src = gdal.Translate("", src, format="MEM", rgbExpand="rgba")
    a = src.ReadAsArray()
    clear = a[3] == 0 if len(a) == 4 else np.zeros((256, 256), bool)
    bands = 4 if clear.any() else 3
    a = a[:bands].astype(int)
    # Sea is a smooth blue-green, always much bluer than it is red. Inland that's a lake.
    land = int(((a[2] - a[0] < 30) & ~clear).sum())
    if clear.all():
        gdal.Unlink(name + ".png")
        return t, b"", False
    mem = gdal.GetDriverByName("MEM").Create("", 256, 256, bands)
    if bands == 4:
        mem.GetRasterBand(4).SetColorInterpretation(gdal.GCI_AlphaBand)
    mem.WriteArray(a.astype("uint8"))
    gdal.GetDriverByName("WEBP").CreateCopy(name + ".webp", mem, options=[f"QUALITY={quality}"])
    f = gdal.VSIFOpenL(name + ".webp", "rb")
    out = bytes(gdal.VSIFReadL(1, gdal.VSIStatL(name + ".webp").size, f))
    gdal.VSIFCloseL(f)
    for ext in (".png", ".webp", ".webp.aux.xml"):
        if gdal.VSIStatL(name + ext):
            gdal.Unlink(name + ext)
    return t, out, land >= 12


def main():
    state = sys.argv[2]
    cfg = STATES[state]
    W, S, E, N = cfg["box"]
    lo, hi = cfg["zooms"]
    test = len(sys.argv) > 3
    if test:
        hi = min(hi, int(sys.argv[3]))
    path = os.path.join(sys.argv[1], f"topo-{state}.mbtiles")
    work = path + ".part"
    db = sqlite3.connect(work)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE IF NOT EXISTS metadata (name TEXT, value TEXT);
        CREATE TABLE IF NOT EXISTS tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);
        CREATE UNIQUE INDEX IF NOT EXISTS tile_index ON tiles (zoom_level, tile_column, tile_row);
        CREATE TABLE IF NOT EXISTS seen (z INTEGER, x INTEGER, y INTEGER, land INTEGER, PRIMARY KEY (z, x, y));""")
    failed = 0
    with cf.ThreadPoolExecutor(6) as net, mp.Pool(6) as pool:
        for z in range(lo, hi + 1):
            x0, y0 = tile_xy(W, N, z); x1, y1 = tile_xy(E, S, z)
            want = [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
            if z > cfg["prune_from"]:
                parents = set(db.execute("SELECT x, y FROM seen WHERE z=? AND land=1", (z - 1,)))
                m = cfg["margin"]
                parents = {(x + i, y + j) for x, y in parents for i in range(-m, m + 1) for j in range(-m, m + 1)}
                want = [t for t in want if (t[1] >> 1, t[2] >> 1) in parents]
            have = set(db.execute("SELECT z, x, y FROM seen WHERE z=?", (z,)))
            todo = [t for t in want if t not in have]
            start, n = time.time(), 0
            for i in range(0, len(todo), 600):
                got = list(net.map(lambda t: fetch(cfg, t), todo[i:i + 600]))
                failed += sum(b is None for _, b in got)
                for (tz, x, y), webp, land in pool.imap_unordered(convert, [(cfg["quality"], *g) for g in got if g[1] is not None], 25):
                    db.execute("INSERT OR REPLACE INTO seen VALUES (?,?,?,?)", (tz, x, y, int(land)))
                    if webp and (land or z <= cfg["prune_from"]):
                        db.execute("INSERT OR REPLACE INTO tiles VALUES (?,?,?,?)", (tz, x, (1 << tz) - 1 - y, webp))
                db.commit()
                n += len(got)
                print(f"zoom {z}: {n}/{len(todo)}  {n / max(time.time() - start, 1):.0f}/s", flush=True)
    if failed:
        sys.exit(f"{failed} tiles failed; run it again to fetch them.")
    count, size = db.execute("SELECT count(*), sum(length(tile_data)) FROM tiles").fetchone()
    print(f"{count} tiles, {size >> 20} MB of pictures")
    if not test and (count < cfg["tiles_at_least"] or size >> 20 > cfg["mb_at_most"]):
        sys.exit("That's not the size this map should be, so it isn't finished off. Look at the service first.")
    meta = {"name": cfg["name"], "type": "overlay", "description": cfg["description"],
            "version": time.strftime("%Y%m%d"), "format": "webp", "bounds": f"{W},{S},{E},{N}",
            "minzoom": str(lo), "maxzoom": str(hi), "attribution": cfg["attribution"]}
    db.execute("DELETE FROM metadata")
    db.executemany("INSERT INTO metadata VALUES (?,?)", meta.items())
    db.execute("DROP TABLE seen")
    db.commit()
    db.execute("VACUUM")
    db.close()
    os.replace(work, path)
    print(f"{path}: {os.path.getsize(path) >> 20} MB")


if __name__ == "__main__":
    main()
