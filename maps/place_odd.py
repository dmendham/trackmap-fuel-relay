"""Places the 1:100 000 sheets whose area isn't a plain half degree: the catalogue rounds their
edges (115.4 for 115°25'), so this tries each whole minute nearby and keeps the clearest fit.

    python3 place_odd.py OUT.jsonl NUMBER [...]
"""
import sys, os, json, itertools, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_scans as P, scans_to_app as A

def near(v, normal):
    if abs(v - normal) < .002: return [normal]
    m = round(v * 60); return [k / 60 for k in range(m - 4, m + 5)]

def job(s):
    best = None
    try:
        src = P.Remote(s["url"])
        for ell in (("GRS80",) if (s["year"] or 0) >= 2000 else ("ANS",)):
            for b in itertools.product(*(near(v, n) for v, n in zip(s["box"], A.box(s["num"])))):
                try: r = P.place(src, list(b), ell=ell)
                except Exception: continue
                if not r["ok"]: continue
                r.update(s, box=list(b), ell=ell, notes=["Horizontal Datum GDA94"] if ell == "GRS80" else None)
                # The printed 1 km grid settles it: the wrong minute puts the grid between the lines.
                score = r["grid_x"][0] * max(0, 2.2 - r["grid_x"][2])
                if not A.problem(r) and (best is None or score > best["score"]): best = dict(r, score=score)
    except Exception as x: return dict(s, ok=False, why=repr(x)[:120])
    return best or dict(s, ok=False, why="no clear fit")

if __name__ == "__main__":
    want = set(sys.argv[2:]); S = [s for s in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scans.json"))) if s["num"] in want]
    with mp.Pool(5) as p, open(sys.argv[1], "w") as f:
        for r in p.imap_unordered(job, S):
            f.write(json.dumps(r, default=float) + "\n"); f.flush()
            print(r["num"], r["year"], r["title"][:26], [round(v, 4) for v in r["box"]], r.get("why") or (r["edge"], r["top"], r["bot"], r["dcy"], r["fit"], r["shear"], r["edge_x"], r["edge_y"], r["grid_x"], r["grid_y"]), flush=True)
