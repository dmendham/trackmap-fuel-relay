"""Writes src/pages.js: the public privacy, terms and support pages, from the same text
files the app shows. Run after changing them, then deploy.
Usage: python3 make_pages.py ~/Developer/TrackMap/TrackMap"""
import html, json, os, sys

app = os.path.expanduser(sys.argv[1])
CSS = ("body{font:17px/1.5 -apple-system,system-ui,sans-serif;max-width:42rem;margin:0 auto;padding:2rem 1.2rem;"
       "color:#1c1c1e;background:#fff}h1{font-size:1.7rem}h2{font-size:1.15rem;margin-top:1.8rem}li{margin:.4rem 0}"
       "a{color:#0066cc}nav{font-size:.95rem}@media(prefers-color-scheme:dark){body{color:#eee;background:#111}a{color:#6cb4ff}}")
NAV = '<nav><a href="/support">Support</a> · <a href="/privacy">Privacy</a> · <a href="/terms">Terms</a></nav>'

def page(text):
    out, items, title = [], [], None
    def flush():
        if items: out.append("<ul>" + "".join(items) + "</ul>"); items.clear()
    for line in filter(None, (l.strip() for l in text.splitlines())):
        if line.startswith("- "): items.append(f"<li>{html.escape(line[2:])}</li>"); continue
        flush()
        if line.startswith("# "):
            t = html.escape(line[2:])
            out.append(f"<h2>{t}</h2>" if title else f"<h1>{t}</h1>"); title = title or t
        else: out.append(f"<p>{html.escape(line)}</p>")
    flush()
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{title}</title><style>{CSS}</style></head><body>{NAV}{''.join(out)}<!--CONTACT--></body></html>")

SUPPORT = """# BushPilot support
BushPilot is a touring map for Australia, on iPhone, iPad and CarPlay.
# Common questions
- Directions say a state isn't downloaded: open … > Offline downloads and get directions for each state you'll drive in. Wi-Fi is best.
- The track stopped by itself: BushPilot saves the trip after 30 minutes without moving. Opening it again starts a new one.
- The track has gaps with the phone in a pocket: set Location to Always for BushPilot in the iPhone's Settings.
- A map won't import: BushPilot reads MBTiles, GeoTIFF, GeoPDF and OziExplorer maps, and pictures you line up yourself.
- Change or cancel a subscription: open Settings on your iPhone, tap your name, then Subscriptions.
# A mistake on the map
Roads, tracks and gates come mostly from OpenStreetMap, which anyone can correct at openstreetmap.org.
"""
pages = {"/privacy": page(open(app + "/Privacy.txt").read()), "/terms": page(open(app + "/Terms.txt").read()), "/support": page(SUPPORT)}
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src/pages.js"), "w").write(
    "// Written by make_pages.py; don't edit.\nexport const PAGES = " + json.dumps(pages, ensure_ascii=False, indent=1) + ";\n")
