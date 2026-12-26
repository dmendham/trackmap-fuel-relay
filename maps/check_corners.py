"""The last word on place_scans.py's results: finds the four printed corners of each map and
compares them with where the fit puts them.

    python3 check_corners.py RESULTS.jsonl SHARD/SHARDS OUT.jsonl [NUMBER ...]

A corner is where the frame's two lines meet and stop, with at least 70 pixels of each running
into the map. That also picks the right frame on sheets from about 2000 on, which print two: the
heavy one on the new datum, and short thin ones showing where the old datum's corners were.
Adds "corners": how far each is from the fit [right, down] in pixels, or null if not found.
"verdict" is "fits" (at least three corners are where they should be), "refitted" (the corners
agree with each other and not with the fit, so they replace it) or "unsure" (left out of the app).

On two-frame sheets the top right corner drawn is the old datum's, about 200 m from the new one's,
so it's compared with where that should be: a strict test of the datum as well as the position.
"""
import sys, os, json, time, signal
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_scans as P, scans_to_app as A
R, ARM = 75, 75   # how far to look, and how much line to ask for

def corner(src, x, y, right, down):
    """The corner near (x, y) of a map lying to its right/left and below/above it."""
    x, y = int(round(x)), int(round(y)); h = R + ARM + 12
    xs, ys = np.arange(x - h, x + h + 1), np.arange(y - h, y + h + 1)
    if xs[0] < 0 or xs[-1] >= src.w or ys[0] < 0 or ys[-1] >= src.h:
        px = np.clip(xs, 0, src.w - 1); py = np.clip(ys, 0, src.h - 1)
    else: px, py = xs, ys
    im = P.dark(src.rows(py)[:, px]).copy()
    im[(ys < 0) | (ys >= src.h)] = 0; im[:, (xs < 0) | (xs >= src.w)] = 0
    if not right: im = im[:, ::-1]
    if not down: im = im[::-1]
    V = P.fat(P.ln(im, 1, 5), 1, 1); H = P.fat(P.ln(im, 0, 5), 1, 0)   # lines running down, across
    cv = np.pad(np.cumsum(V, 0), ((1, 0), (0, 0))); ch = np.pad(np.cumsum(H, 1), ((0, 0), (1, 0)))
    best = near = (0, 0, 0); c = np.arange(h - R, h + R + 1)
    # The page may be turned a little, so the lines can lean a few pixels over their length.
    for lean in (-2, -1, 0, 1, 2):
        half = ARM // 2; j = np.clip(c + lean, 0, im.shape[1] - 1)
        v = np.minimum((cv[c + half] [:, c] - cv[c][:, c]) / half, (cv[c + ARM][:, j] - cv[c + half][:, j]) / (ARM - half))
        w = np.minimum((ch[:, c + half][c] - ch[:, c][c]) / half, (ch[:, c + ARM][j] - ch[:, c + half][j]) / (ARM - half))
        out = np.maximum((cv[c - 4][:, c] - cv[c - 24][:, c]) / 20, (ch[:, c - 4][c] - ch[:, c - 24][c]) / 20)
        s = np.minimum(v, w) - out
        i, k = np.unravel_index(s.argmax(), s.shape)
        if s[i, k] > best[0]: best = (float(s[i, k]), c[k] - h, c[i] - h)
        z = s[R - 6:R + 7, R - 6:R + 7]; i, k = np.unravel_index(z.argmax(), z.shape)
        if z[i, k] > near[0]: near = (float(z[i, k]), k - 6, i - 6)
    # A corner where it's expected beats a slightly stronger one somewhere else.
    s, dx, dy = near if near[0] > max(12, best[0] * .55) else best
    return (s, x + (dx if right else -dx), y + (dy if down else -dy))

def agd_in_gda(lat, lon):
    """Where an AGD66 position is on GDA94 (national three-number shift, good to about 5 m)."""
    (a, f), (a2, f2) = P.ELL["ANS"], P.ELL["GRS80"]; p, l = np.radians(lat), np.radians(lon)
    e = f * (2 - f); v = a / np.sqrt(1 - e * np.sin(p) ** 2)
    x, y, z = v * np.cos(p) * np.cos(l) - 127.8, v * np.cos(p) * np.sin(l) - 52.3, v * (1 - e) * np.sin(p) + 152.9
    e = f2 * (2 - f2); q = np.hypot(x, y); t = np.arctan2(z, q * (1 - e))
    for _ in range(4): t = np.arctan2(z + e * a2 / np.sqrt(1 - e * np.sin(t) ** 2) * np.sin(t), q)
    return np.degrees(t), np.degrees(np.arctan2(y, x))

def check(r, src):
    W, S, E, N = r["box"]; mpp = 6.35 if "-" not in r["num"] else 3.175
    d = r["datum"] = A.datum(r)
    if not d: r["verdict"] = "unsure"; r["corner_problem"] = "datum not read"; return r
    ell = "GRS80" if d == "GDA94" else "ANS"; K = A.on(r, d)   # metres on the sheet's own datum -> pixels
    la = np.array([N, N, S, S]); lo = np.array([W, E, W, E])
    def metres(la, lo): x, y = P.utm(la, lo, r["cm"], ell); return np.stack([x, y, np.ones(4)])
    m = metres(la, lo); q = K @ m
    found = [corner(src, q[0, i], q[1, i], i % 2 == 0, i < 2) for i in range(4)]
    got = np.array([f[0] > 12 for f in found]); t = np.array([[f[1], f[2]] for f in found], float).T
    r["corner_scores"] = [round(float(f[0]), 1) for f in found]
    ways = [("one frame", m)]
    if d == "GDA94":
        a, b = agd_in_gda(la, lo); w = m.copy(); w[:, 1] = metres(a, b)[:, 1]; ways.append(("two frames", w))
    best = None
    for name, w in ways:
        dev = np.abs(K @ w - t).max(0); n = int((got & (dev <= 6.5)).sum())
        o = w.mean(1) * [1, 1, 0]; sc = np.array([1e-4, 1e-4, 1])
        B = np.linalg.lstsq((w.T - o) * sc, t.T, rcond=None)[0].T * sc; B[:, 2] -= B[:, :2] @ o[:2]
        mis = float(np.abs(B @ w - t).max()); fit = [float(np.hypot(*B[:, k]) * mpp) for k in (0, 1)]
        shear = float(np.degrees((B[0, 0] * B[0, 1] + B[1, 0] * B[1, 1]) / (np.hypot(*B[:, 0]) * np.hypot(*B[:, 1]))))
        v = dict(frames=name, corners=[[round(float(z), 1) for z in (t - K @ w)[:, i]] if got[i] else None for i in range(4)], corner_misfit=round(mis, 1))
        sane = all(abs(f - 1) < .008 for f in fit) and abs(fit[0] - fit[1]) < .005 and abs(shear) < .4
        # Both frames' corners can't be told apart by three alone, so those sheets need all four.
        if n == 4 or (n == 3 and (d == "AGD66" or (r["year"] or 0) >= 2004) and not (got.all() and mis < 6.5)): v.update(verdict="fits", K=K.tolist(), rank=3 + n - mis / 9)
        elif got.all() and mis < 6.5 and sane: v.update(verdict="refitted", K=B.tolist(), fit=[round(f, 5) for f in fit], rank=3 - mis / 9)
        else: v.update(verdict="unsure", K=None, rank=n / 9 - mis / 99)
        if best is None or v["rank"] > best["rank"]: best = v
    r.update(best); return r

def job(r):
    def late(*_): raise TimeoutError("took too long")
    signal.signal(signal.SIGALRM, late); signal.alarm(200)
    try:
        if r["ok"] and not r.get("verdict"): r = check(r, P.Remote(r["url"]))
    except Exception as x: r["corner_problem"] = repr(x)[:120]
    signal.alarm(0); return r

if __name__ == "__main__":
    import multiprocessing as mp
    i, n = map(int, sys.argv[2].split("/")); want = set(sys.argv[4:])
    J = [json.loads(l) for l in open(sys.argv[1])]; J = sorted((r for r in J if not want or r["num"] in want), key=lambda r: r["url"])[i::n]
    with mp.Pool(5) as p, open(sys.argv[3], "w") as f:
        for r in p.imap_unordered(job, J):
            f.write(json.dumps(r) + "\n"); f.flush()
            print(r["num"], r["year"], r.get("verdict"), r.get("frames"), r.get("corners") or r.get("corner_problem") or r.get("why"), r.get("corner_scores"), r.get("corner_misfit"), r.get("fit"), flush=True)
