"""Turns place_scans.py's results into the app's GAScans.txt.

    python3 scans_to_app.py HEADS.json GAScans.txt CHECKED.jsonl [...]     (from check_corners.py)

HEADS.json: {url: [width, height, where the picture starts in the file]}. Only sheets whose four
sides and grid were clearly found are kept, and where a sheet has several editions, the newest.

placed_by_hand.jsonl, beside this script, adds the sheets that couldn't be placed automatically. Their
printed corners were read by eye, because many cover more than the catalogue says. It gives each one's
corners (north-west, north-east, south-west, south-east; null where the page has none) as pixels on the
scan. A start of "z" and a number marks a compressed file and its size, and "x" four bytes to a pixel.
"""
import sys, os, json, re, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from place_scans import utm

def box(n):
    a = n.split("-"); c, r = int(a[0][:2]), int(a[0][2:]); w = 105.5 + c / 2; N = -(97 - r) / 2
    if len(a) == 1: return [w, N - .5, w + .5, N]
    q = int(a[1]); w += .25 if q in (1, 2) else 0; N -= .25 if q in (2, 3) else 0
    return [w, N - .25, w + .25, N]

def problem(r):
    if not r["ok"]: return "not found: " + str(r.get("why"))
    if min(r["edge"], r["top"], r["bot"]) < 18: return "weak edge"
    if any(abs(x - 1) > .008 for x in r["fit"]) or abs(r["fit"][0] - r["fit"][1]) > .004: return "scale"
    if abs(r["shear"]) > .35 or abs(r["dcy"]) > 46: return "shape"

def datum(r):
    """None when a sheet that could be on either doesn't say."""
    if r["year"] and r["year"] < 1994: return "AGD66"
    t = " ".join(r.get("notes") or [])
    # The line that says what the sheet itself uses. Others explain converting to another datum.
    for m in re.finditer(r"horizontal\s*datum(.{0,70})", t, re.I):
        if re.search(r"geocentric|GDA|world geodetic|WGS", m[1], re.I): return "GDA94"
        if re.search(r"australian geodetic|AGD", m[1], re.I): return "AGD66"
    return "GDA94" if (r["year"] or 0) >= 2004 else None

def on(r, d):
    """The fit as numbers for datum d's own ellipsoid, whichever one the sheet was measured with."""
    W, S, E, N = r["box"]; ell = "GRS80" if d == "GDA94" else "ANS"
    la, lo = [g.ravel() for g in np.meshgrid(np.linspace(S, N, 7), np.linspace(W, E, 7))]
    def m(e): return np.stack([*utm(la, lo, r["cm"], e), np.ones(len(la))], 1)
    q = m(r["ell"]) - [r["E0"], r["N0"], 0]; px = q @ np.array(r["A"]).T
    c = m(ell); o = c.mean(0) * [1, 1, 0]
    k = np.linalg.lstsq((c - o) * [1e-4, 1e-4, 1], px, rcond=None)[0].T * [1e-4, 1e-4, 1]
    k[:, 2] -= k[:, :2] @ o[:2]
    return k

if __name__ == "__main__":
    heads = json.load(open(sys.argv[1])); best = {}; why = collections.Counter(); listed = []
    for p in [a for a in sys.argv[3:] if a != "-v"]:
        for line in open(p):
            r = json.loads(line); w = problem(r)
            if not w and not isinstance(heads.get(r["url"]), list): w = "file type"
            d = r.get("datum")
            if not w and r.get("verdict") not in ("fits", "refitted"): w = r.get("corner_problem") or "corners unsure"
            if w: why[w] += 1; listed.append((w, r["num"], r["year"], r.get("notes"))); continue
            k = r["num"]; r["datum"] = d
            if k not in best or (r["year"] or 0) > (best[k]["year"] or 0): best[k] = r
    hand = [json.loads(l) for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "placed_by_hand.jsonl"))]
    for r in hand:
        heads[r["url"]] = [*r["size"], r["start"]]; best.setdefault(r["num"], r)
    out = []
    for k, r in sorted(best.items()):
        (a, b, c), (d, e, f) = r["K"]; w, h, o = heads[r["url"]]
        name = re.sub(r"\s*1:\s*\d+ ?000.*$", "", r["title"]).strip()
        place = "-" if all(abs(p - q) < .002 for p, q in zip(box(k), r["box"])) else ",".join(f"{v:.8g}" for v in r["box"])
        out.append(f"{k} {r['year'] or '-'} {r['url'].split('.net/')[1]} {w} {h} {o} {r['datum']} {place} "
                   f"{a:.9f} {b:.9f} {c:.2f} {d:.9f} {e:.9f} {f:.2f} {name}")
    open(sys.argv[2], "w").write("\n".join(out) + "\n")
    print(len(out), "sheets", dict(why))
    if "-v" in sys.argv or len(listed) < 60:
        for l in listed: print("  ", l)
