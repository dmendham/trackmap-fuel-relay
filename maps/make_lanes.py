#!/usr/bin/env python3
"""Build TrackMap/Lanes.bin: OpenStreetMap's turn-lane tags for Australia.

The monthly job in trackmap-fuel-relay runs this (a copy, maps/make_lanes.py) and the app
fetches the result; rebuild here only to update the copy bundled in the app.

Usage (osmium-tool from Homebrew, and Geofabrik's Australia extract):
    osmium tags-filter australia-latest.osm.pbf w/turn:lanes w/turn:lanes:forward \
        w/turn:lanes:backward -o lanes.osm.pbf --overwrite
    osmium export lanes.osm.pbf -f geojsonseq -o lanes.geojsonseq --overwrite
    python3 -I Tools/make_lanes.py lanes.geojsonseq TrackMap/Lanes.bin

Each road piece is stored with the lanes for travel along its points (forward) and,
for two-way roads, against them (backward). Data © OpenStreetMap contributors (ODbL).

Format, little-endian:
    "TMLN" u16 version=1, u32 string count, u32 way count
    strings: u16 length + UTF-8 bytes each
    ways: u32 forward string index (0xFFFFFFFF = none), u32 backward index,
          u8 point count, then i32 lat*1e6, i32 lon*1e6 per point
"""
import json
import struct
import sys

NONE = 0xFFFFFFFF


def main(src, dst):
    strings, index, ways = [], {}, []

    def sid(value):
        if value is None:
            return NONE
        if value not in index:
            index[value] = len(strings)
            strings.append(value)
        return index[value]

    with open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            feature = json.loads(line)
            geom = feature.get("geometry") or {}
            if geom.get("type") != "LineString":
                continue
            tags = feature.get("properties") or {}
            pts = geom["coordinates"]
            oneway = tags.get("oneway", "yes" if tags.get("junction") == "roundabout" else "no")
            forward = tags.get("turn:lanes:forward")
            backward = tags.get("turn:lanes:backward")
            plain = tags.get("turn:lanes")
            if oneway in ("yes", "true", "1"):
                forward = forward or plain
            elif oneway == "-1":
                pts = pts[::-1]
                forward, backward = (backward or plain), None
            if not forward and not backward:
                continue
            # Long roads are split into pieces of at most 255 points.
            for start in range(0, len(pts) - 1, 254):
                piece = pts[start:start + 255]
                if len(piece) >= 2:
                    ways.append((sid(forward), sid(backward), piece))

    out = bytearray(b"TMLN")
    out += struct.pack("<HII", 1, len(strings), len(ways))
    for s in strings:
        b = s.encode("utf-8")
        out += struct.pack("<H", len(b)) + b
    for fwd, back, pts in ways:
        out += struct.pack("<IIB", fwd, back, len(pts))
        for lon, lat in pts:
            out += struct.pack("<ii", round(lat * 1e6), round(lon * 1e6))
    with open(dst, "wb") as f:
        f.write(out)
    print(f"{len(ways)} road pieces, {len(strings)} lane patterns, {len(out) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
