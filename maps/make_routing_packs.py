#!/usr/bin/env python3
"""Split one Valhalla tile set for all of Australia into a routing pack per state.

Usage: python3 -I make_routing_packs.py TILE_DIR POLY_DIR OUT_DIR YYYYMMDD

Because every pack comes from the same build, their tiles join at the borders: with two
states downloaded, routes cross from one to the other. Each pack holds the tiles of every
level that touch the state (its boundary from Geofabrik, with about 25 km to spare).
Writes routing-<state>.tar.gz (a gzipped tar of tiles/<level>/...), ready for upload_maps.py.
"""
import json, os, sys, tarfile

STATES = {"wa": "western-australia", "nt": "northern-territory", "sa": "south-australia",
          "qld": "queensland", "nsw": "new-south-wales", "vic": "victoria", "tas": "tasmania"}
SIZE = {0: 4.0, 1: 1.0, 2: 0.25}
MARGIN = 0.25


def read_poly(path):
    rings, cur = [], None
    for line in open(path).read().split("\n")[1:]:
        line = line.strip()
        if not line:
            continue
        if line == "END":
            if cur is not None:
                rings.append(cur)
                cur = None
            continue
        parts = line.split()
        if cur is not None and len(parts) == 2:
            cur.append((float(parts[0]), float(parts[1])))
        else:
            cur = []
    return rings


def inside(x, y, ring):
    c = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def touches(box, rings):
    """True if the box (grown by MARGIN) overlaps the polygon."""
    x0, y0, x1, y1 = box[0] - MARGIN, box[1] - MARGIN, box[2] + MARGIN, box[3] + MARGIN
    for ring in rings:
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in ring):
            return True
        n = 5
        for i in range(n):
            for j in range(n):
                if inside(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * j / (n - 1), ring):
                    return True
    return False


def tiles(tile_dir):
    for level in (0, 1, 2):
        base = os.path.join(tile_dir, str(level))
        size = SIZE[level]
        cols = int(360 / size)
        for root, _, files in os.walk(base):
            for f in files:
                if not f.endswith(".gph"):
                    continue
                path = os.path.join(root, f)
                rel = os.path.relpath(path, tile_dir)
                digits = "".join(rel.split(os.sep)[1:]).removesuffix(".gph")
                tid = int(digits)
                row, col = divmod(tid, cols)
                lon, lat = -180 + col * size, -90 + row * size
                yield level, rel, path, (lon, lat, lon + size, lat + size)


def main(tile_dir, poly_dir, out, date):
    os.makedirs(out, exist_ok=True)
    all_tiles = list(tiles(tile_dir))
    report = {"date": date}
    for code, name in STATES.items():
        rings = read_poly(os.path.join(poly_dir, name + ".poly"))
        chosen = [t for t in all_tiles if touches(t[3], rings)]
        dest = os.path.join(out, f"routing-{code}.tar.gz")
        with tarfile.open(dest, "w:gz", compresslevel=6) as tar:
            for _, rel, path, _ in sorted(chosen, key=lambda t: t[1]):
                tar.add(path, arcname=os.path.join("tiles", rel))
        report[code] = {"tiles": len(chosen), "bytes": os.path.getsize(dest)}
        print(f"{code}: {len(chosen)} tiles, {os.path.getsize(dest) >> 20} MB")
    json.dump(report, open(os.path.join(out, "routing-packs.json"), "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:5])
