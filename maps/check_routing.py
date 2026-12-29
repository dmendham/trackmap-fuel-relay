#!/usr/bin/env python3
"""Stop the upload if a new directions build gives silly answers.

Usage: python3 check_routing.py valhalla.json     (needs pyvalhalla)
Each trip has a sensible range of minutes and kilometres.
"""
import json, sys
import valhalla

TRIPS = [
    ("Canberra to Nerrin Lane (gravel and a track)", (-35.2322, 149.1584), (-35.09055, 149.35607), (18, 32), (27, 34)),
    ("Canberra to Yass", (-35.2322, 149.1584), (-34.842, 148.911), (33, 50), (50, 65)),
    ("Hobart to Launceston", (-42.8821, 147.3272), (-41.4391, 147.1358), (120, 175), (190, 215)),
    ("Melbourne to Sydney", (-37.8136, 144.9631), (-33.8688, 151.2093), (480, 640), (840, 920)),
    ("Adelaide to Perth", (-34.9285, 138.6007), (-31.9523, 115.8613), (1500, 2000), (2600, 2850)),
    ("Darwin to Alice Springs", (-12.4634, 130.8456), (-23.698, 133.8807), (780, 1080), (1450, 1550)),
    ("Brisbane to Cairns", (-27.4698, 153.0251), (-16.9186, 145.7781), (1020, 1400), (1600, 1800)),
]

config = json.load(open(sys.argv[1]))
config["mjolnir"]["tile_extract"] = ""
actor = valhalla.Actor(config)
bad = 0
for name, a, b, minutes, km in TRIPS:
    try:
        s = json.loads(actor.route(json.dumps({"costing": "auto", "locations": [
            {"lat": a[0], "lon": a[1]}, {"lat": b[0], "lon": b[1]}]})))["trip"]["summary"]
        m, k = s["time"] / 60, s["length"]
        ok = minutes[0] <= m <= minutes[1] and km[0] <= k <= km[1]
        print(f"{'ok ' if ok else 'BAD'} {name}: {k:.0f} km, {m:.0f} min")
    except Exception as e:
        ok = False
        print(f"BAD {name}: {e}")
    bad += not ok
sys.exit(f"{bad} trips look wrong: not uploading" if bad else 0)
