#!/usr/bin/env python3
"""Upload a rebuilt lane file (make_lanes.py) to R2 as lanes.bin, with lanes.json beside it.

Usage: python3 -I upload_lanes.py LANES_BIN DATE
DATE is the OpenStreetMap data date, YYYYMMDD. The app checks lanes.json now and then and
downloads lanes.bin when its date is newer than the copy it has (about 2 MB).
Refuses a file that looks broken (wrong header, or far fewer roads than expected), so a bad
month leaves last month's file in place.
"""
import json, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upload_maps import call  # noqa: E402

MIN_WAYS = 30000


def main(path, date):
    data = open(path, "rb").read()
    if data[:4] != b"TMLN" or len(data) < 14:
        sys.exit("Not a lane file")
    ways = struct.unpack_from("<I", data, 10)[0]
    if ways < MIN_WAYS:
        sys.exit(f"Only {ways} roads with lanes (expected at least {MIN_WAYS}); not uploading")
    if not (len(date) == 8 and date.isdigit()):
        sys.exit("DATE must be YYYYMMDD")
    call("PUT", "put", {"key": "lanes.bin"}, data, "application/octet-stream")
    meta = {"date": date, "bytes": len(data), "ways": ways}
    call("PUT", "put", {"key": "lanes.json"}, json.dumps(meta).encode(), "application/json")
    print(f"lanes.bin: {ways} roads, {len(data) >> 10} KB, data of {date}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
