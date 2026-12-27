#!/usr/bin/env python3
"""Upload map files to R2 through the Worker's admin route, then write index.json.

Usage: python3 -I upload_maps.py OUT_DIR [file ...]
Reads ADMIN_KEY from the environment (the monthly GitHub Action) or ../worker/.dev.vars.
Files already in the bucket at the same size are skipped. Parts are 64 MB (a Worker accepts
up to 100 MB a request); 3 go up at once. index.json keeps entries for files that aren't in
OUT_DIR this time (e.g. AUSTopo when only the street map was rebuilt).
"""
import concurrent.futures as cf, gzip, json, os, shutil, sqlite3, sys, tempfile, time, urllib.request

BASE = "https://trackmap-fuel.trackmap.workers.dev/v1/admin/"
PART = 64 << 20
HERE = os.path.dirname(os.path.abspath(__file__))


def admin_key():
    if os.environ.get("ADMIN_KEY"):
        return os.environ["ADMIN_KEY"]
    for line in open(os.path.join(HERE, "..", "worker", ".dev.vars")):
        if line.startswith("ADMIN_KEY="):
            return line.strip().split("=", 1)[1]
    sys.exit("No ADMIN_KEY in worker/.dev.vars")


KEY = admin_key()


def call(method, op, params, body=None, ctype=None, tries=6):
    q = "&".join(f"{k}={urllib.parse.quote(str(v))}" for k, v in params.items())
    h = {"X-Admin-Key": KEY, "User-Agent": "TrackMap-tools/1.0"}
    if ctype:
        h["Content-Type"] = ctype
    for attempt in range(tries):
        try:
            req = urllib.request.Request(f"{BASE}{op}?{q}", data=body, method=method, headers=h)
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.load(r)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


import urllib.parse  # noqa: E402


def upload(path, existing):
    key = os.path.basename(path)
    size = os.path.getsize(path)
    if existing.get(key) == size:
        print(f"{key}: already there")
        return
    up = call("POST", "create", {"key": key})["uploadId"]
    count = (size + PART - 1) // PART

    def part(n):
        with open(path, "rb") as f:
            f.seek((n - 1) * PART)
            data = f.read(PART)
        r = call("PUT", "part", {"key": key, "uploadId": up, "part": n}, data, "application/octet-stream")
        return {"partNumber": r["partNumber"], "etag": r["etag"]}

    parts, done = [], 0
    with cf.ThreadPoolExecutor(3) as pool:
        for p in pool.map(part, range(1, count + 1)):
            parts.append(p)
            done += 1
            print(f"\r{key}: {done}/{count} parts", end="", flush=True)
    r = call("POST", "complete", {"key": key, "uploadId": up}, json.dumps({"parts": parts}).encode(), "application/json")
    print(f"\r{key}: {r['size'] >> 20} MB uploaded          ")


def describe(path):
    name = os.path.basename(path)
    if name.endswith(".tar.gz"):   # routing-<state>.tar.gz from make_routing_packs.py
        kind, state = name.removesuffix(".tar.gz").split("-")
        meta = json.load(open(os.path.join(os.path.dirname(path), "routing-packs.json")))
        return {"file": name, "kind": kind, "state": state, "name": f"Directions {state.upper()}",
                "bytes": os.path.getsize(path), "version": meta.get("date", ""),
                "attribution": "© OpenStreetMap contributors (ODbL)"}
    if name.endswith(".sqlite.gz"):   # places-au.sqlite.gz from make_places.py
        kind, state = name.removesuffix(".sqlite.gz").split("-")
        with tempfile.NamedTemporaryFile(suffix=".sqlite") as t:
            with gzip.open(path) as f:
                shutil.copyfileobj(f, t)
            t.flush()
            db = sqlite3.connect(f"file:{t.name}?mode=ro", uri=True)
            meta = dict(db.execute("SELECT k, v FROM meta"))
            db.close()
        if kind == "places" and int(meta.get("rows", 0)) < 500000:
            sys.exit(f"{name}: only {meta.get('rows')} rows, far fewer than expected; not uploading")
        return {"file": name, "kind": kind, "state": state, "name": "Places and streets",
                "bytes": os.path.getsize(path), "version": meta["version"],
                "attribution": "© OpenStreetMap contributors (ODbL)"}
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    meta = dict(db.execute("SELECT name, value FROM metadata"))
    db.close()
    name = os.path.basename(path)
    kind, state = name.removesuffix(".mbtiles").split("-")
    return {"file": name, "kind": kind, "state": state, "name": meta.get("name"),
            "bytes": os.path.getsize(path), "version": meta.get("version", ""),
            "attribution": meta.get("attribution", "")}


def main():
    out = sys.argv[1]
    ours = lambda f: f.endswith(".mbtiles") or (f.startswith("routing-") and f.endswith(".tar.gz")) or f.endswith(".sqlite.gz")
    files = sys.argv[2:] or sorted(os.path.join(out, f) for f in os.listdir(out) if ours(f))
    existing = {o["key"]: o["size"] for o in call("GET", "list", {"key": "x"})}
    for f in files:
        describe(f)   # stops here if a file looks broken
        upload(f, existing)
    every = sorted(os.path.join(out, f) for f in os.listdir(out) if ours(f))
    entries = {d["file"]: d for d in (describe(f) for f in every)}
    try:
        old = call("GET", "get", {"key": "index.json"}, tries=2)
        in_bucket = {o["key"] for o in call("GET", "list", {"key": "x"})}
        for d in old.get("files", []):
            if d["file"] not in entries and d["file"] in in_bucket:
                entries[d["file"]] = d
    except Exception as e:
        print("No earlier index.json to merge:", e)
    index = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "files": sorted(entries.values(), key=lambda d: d["file"])}
    call("PUT", "put", {"key": "index.json"}, json.dumps(index, indent=1).encode(), "application/json")
    print(f"index.json: {len(index['files'])} files, {sum(f['bytes'] for f in index['files']) >> 20} MB")


if __name__ == "__main__":
    main()
