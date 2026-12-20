#!/usr/bin/env python3
"""Split the joined AUSTopo 250K MBTiles into one file per state (with the app's state
boxes, which overlap a little at the borders), for download by state from R2.

Usage: python3 -I make_austopo_states.py "AUSTopo 250K.mbtiles" OUT_DIR [state ...]
AUSTopo 1:250 000 © Commonwealth of Australia (Geoscience Australia), CC BY 4.0.
"""
import math, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_street_states import BOUNDS, NAMES, tile_xy  # noqa: E402


def main():
    src, out_dir = sys.argv[1], sys.argv[2]
    states = sys.argv[3:] or list(BOUNDS)
    s_db = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    meta = dict(s_db.execute("SELECT name, value FROM metadata"))
    zooms = [z for (z,) in s_db.execute("SELECT DISTINCT zoom_level FROM tiles ORDER BY 1")]
    for st in states:
        w, s, e, n = BOUNDS[st]
        path = os.path.join(out_dir, f"austopo-{st}.mbtiles")
        tmp = path + ".part"
        if os.path.exists(tmp):
            os.remove(tmp)
        db = sqlite3.connect(tmp)
        db.executescript("""
            PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
            CREATE TABLE metadata (name TEXT, value TEXT);
            CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);
            CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row);""")
        m = dict(meta)
        m["name"] = f"AUSTopo 250K · {NAMES[st]}"
        m["bounds"] = f"{w},{s},{e},{n}"
        db.executemany("INSERT INTO metadata VALUES (?, ?)", m.items())
        count = 0
        for z in zooms:
            x0, y0 = tile_xy(w, n, z); x1, y1 = tile_xy(e, s, z)
            r0, r1 = (1 << z) - 1 - y1, (1 << z) - 1 - y0   # MBTiles rows count from the south
            rows = s_db.execute("SELECT zoom_level, tile_column, tile_row, tile_data FROM tiles "
                                "WHERE zoom_level=? AND tile_column BETWEEN ? AND ? AND tile_row BETWEEN ? AND ?",
                                (z, x0, x1, r0, r1))
            while True:
                batch = rows.fetchmany(2000)
                if not batch:
                    break
                db.executemany("INSERT INTO tiles VALUES (?, ?, ?, ?)", batch)
                count += len(batch)
        db.commit(); db.close()
        os.replace(tmp, path)
        print(f"{st}: {count} tiles, {os.path.getsize(path) >> 20} MB")


if __name__ == "__main__":
    main()
