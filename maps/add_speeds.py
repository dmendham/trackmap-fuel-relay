#!/usr/bin/env python3
"""Give tracks and unsealed roads with no mapped limit a realistic speed, before Valhalla.

Usage: python3 -I add_speeds.py IN.osm.pbf OUT.osm.pbf      (needs pyosmium)

Valhalla assumes 2 km/h on most tracks and 17-30 km/h on unsealed roads, so times were far
too long and routes went a long way round to stay on seal. This writes the speeds below as
maxspeed:practical, which Valhalla uses as the road's speed without treating it as a limit.
Mapped limits always win. The app has the same table (OfflineRouter.usualSpeed) for packs
built before this; it recognises those by their old speeds (10 or less on tracks; 12, 15, 17,
18, 20, 25, 30 or 37 on unsealed roads), so don't use those numbers here for roads.
"""
import sys
import osmium

SEALED = {"paved", "asphalt", "concrete", "concrete:plates", "concrete:lanes", "chipseal", "paving_stones", "sett",
          "metal", "wood", "bricks", "brick", "cobblestone"}
SOFT = {"sand", "mud", "rock", "stone", "rocks"}
ROUGH = {"very_bad", "horrible", "very_horrible", "impassable"}
TRACK = {"grade1": 45, "grade2": 40, "grade3": 30, "grade4": 20, "grade5": 15}
ROAD = {"trunk": 80, "primary": 80, "secondary": 80, "tertiary": 70, "unclassified": 60, "residential": 35}
LIMITS = ("maxspeed", "maxspeed:forward", "maxspeed:backward", "maxspeed:practical", "maxspeed:advisory")


def speed(t):
    """Practical speed in km/h for a way's tags, or None to leave it alone."""
    kind = t.get("highway")
    if kind != "track" and kind not in ROAD or any(k in t for k in LIMITS):
        return None
    surface = t.get("surface", "").split(";")[0]
    rough = surface in SOFT or t.get("smoothness") in ROUGH or t.get("4wd_only") in ("yes", "recommended")
    if kind == "track":
        if rough:
            return 15
        return TRACK.get(t.get("tracktype")) or (40 if surface in SEALED else 25)
    if not surface or surface in SEALED:
        return None
    return min(28, ROAD[kind]) if rough else ROAD[kind]


def main(src, dst):
    n = 0
    with osmium.SimpleWriter(dst, overwrite=True) as out:
        for o in osmium.FileProcessor(src):
            if o.is_way():
                v = speed({k: x for k, x in o.tags}) if "highway" in o.tags else None
                if v:
                    tags = {k: x for k, x in o.tags}
                    tags["maxspeed:practical"] = str(v)
                    o = o.replace(tags=tags)
                    n += 1
            out.add(o)
    print(f"{n} roads and tracks given a practical speed")
    if n < 1000 and "--small" not in sys.argv:
        sys.exit("Far too few: has the input changed?")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
