#!/usr/bin/env python3
"""Writes the website into public/. The terms and privacy pages come from the same text files
the app shows. Usage: python3 build.py ~/Developer/TrackMap/TrackMap"""
import html, os, subprocess, sys

app = os.path.expanduser(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
EMAIL = "bushpilotoffline@gmail.com"

CSS = """
:root{color-scheme:light;--sky:#e9a03a;--sun:#fbdd96;--far:#c9602a;--mid:#96391a;--near:#5b1f0e;--dark:#2a1712;--road:#f58a2e}
*{box-sizing:border-box;min-width:0}
html{scroll-behavior:smooth;scroll-padding-top:24px}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:#fff;color:var(--dark);font:17px/1.55 "Avenir Next",Avenir,system-ui,"Segoe UI",Roboto,sans-serif;overflow-x:clip}
img{display:block;max-width:100%;height:auto}
a{color:inherit;text-underline-offset:.2em}
a:focus-visible{outline:3px solid var(--dark);outline-offset:4px;border-radius:4px}
.dark a:focus-visible{outline-color:var(--sun)}
h1,h2{font-weight:800;line-height:1.05;letter-spacing:-.02em;margin:0;text-wrap:balance}
h1{font-size:clamp(38px,6vw,68px)}h2{font-size:clamp(30px,4vw,46px)}
h3{font-size:20px;line-height:1.25;margin:0 0 6px}p{margin:0}
.in{max-width:1180px;margin:auto}
.band{padding:clamp(52px,7vw,96px) max(5vw,20px)}
.dark{background:var(--near);color:#fdeed3}
header{display:flex;align-items:center;gap:8px 26px;flex-wrap:wrap;padding:16px max(5vw,20px);font-weight:600}
header .logo{display:flex;align-items:center;gap:10px;margin-right:auto;font-weight:800;font-size:20px;text-decoration:none}
header img{width:40px;border-radius:9px}
header a:not(.logo){padding:10px 0;text-decoration:none}header a:not(.logo):hover{text-decoration:underline}
.phone{border:9px solid #1b0f0b;border-radius:44px;background:#1b0f0b;box-shadow:0 24px 50px #2a171255}
.phone img{border-radius:35px}
.small{font-size:14px}
footer{background:var(--dark);color:#f3dcc0}footer .in{display:grid;gap:18px}
footer nav{display:flex;flex-wrap:wrap;gap:4px 26px}footer nav a{padding:8px 0}
@media(max-width:520px){header .logo{flex-basis:100%}header .wide{display:none}}
"""
HOME_CSS = """
.hero{position:relative;background:var(--sky);overflow:hidden}
.hero header{position:relative;z-index:2}
.scene{position:absolute;inset:0;width:100%;height:100%}
.pitch{position:relative;z-index:1;display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,300px);gap:40px 7vw;padding:clamp(20px,3vw,44px) max(5vw,20px) 0;max-width:1300px;margin:auto}
.pitch p{font-size:clamp(18px,1.7vw,21px);max-width:31em;margin-top:20px}
.pitch .phone{margin-bottom:-150px;align-self:end}
.soon{display:inline-block;margin-top:26px;background:var(--dark);color:#fff3da;padding:13px 22px;border-radius:14px;font-weight:700}
.words{padding-bottom:clamp(240px,27vw,360px)}
.car{display:grid;gap:34px}
.car .top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px 6vw;align-items:end}
.car figure{margin:0}.car img{border-radius:26px;border:10px solid #1b0f0b;width:100%}
figcaption{margin-top:12px;opacity:.85}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,270px)) minmax(0,1fr);gap:clamp(20px,3.5vw,48px);align-items:center}
.two .phone:nth-child(2){margin-top:70px}
.list{display:grid;gap:26px;margin-top:30px}
.maps{background:var(--sun)}
.scales{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:34px clamp(14px,2.4vw,34px);margin:40px 0 0;padding:0;list-style:none}
.scales .phone{border-width:7px;border-radius:32px;margin-bottom:18px}.scales .phone img{border-radius:25px;width:100%}
.lead{font-size:clamp(18px,1.6vw,20px);max-width:38em;margin-top:18px}
.plan{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,290px);gap:clamp(28px,5vw,80px);align-items:center}
.plan figure{margin:36px 0 0}.plan figure img{border-radius:22px;border:8px solid #1b0f0b;width:100%}
.land{background:#e3ead0}.land .in{display:grid;grid-template-columns:minmax(0,290px) minmax(0,1fr);gap:clamp(28px,6vw,96px);align-items:center}
.note{border-left:4px solid var(--mid);padding-left:16px;margin-top:28px}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:34px 4vw;margin-top:36px}
.cols>div{border-top:4px solid var(--mid);padding-top:16px}
.price{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0;margin-top:36px;border-radius:26px;overflow:hidden}
.price>div{padding:clamp(24px,3.4vw,44px)}.price ul{margin:16px 0 0;padding:0;list-style:none;display:grid;gap:10px}
.price li{padding-left:28px;position:relative}.price li::before{content:"";position:absolute;left:3px;top:.3em;width:7px;height:12px;border:solid currentColor;border-width:0 3px 3px 0;transform:rotate(42deg)}
.free{background:#fdeed3}.plus{background:var(--mid);color:#fff3da}
.price h3{font-size:28px}
@media(max-width:820px){
 .pitch,.car .top,.price{grid-template-columns:minmax(0,1fr)}
 .words{padding-bottom:0}.pitch .phone{width:min(270px,74vw);margin:14px auto -120px}
 .two{grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.two .text{grid-column:1/-1;order:-1}
 .two .phone{border-width:6px;border-radius:30px}.two .phone img{border-radius:25px}.two .phone:nth-child(2){margin-top:0}
 .plan,.land .in{grid-template-columns:minmax(0,1fr)}.plan>.phone,.land .phone{width:min(290px,80vw);margin:auto}.land .phone{order:1}
 .scales{grid-template-columns:repeat(2,minmax(0,1fr))}.scales .phone{border-width:5px;border-radius:26px}.scales .phone img{border-radius:22px}
 .cols{grid-template-columns:minmax(0,1fr)}header{gap:0 20px}
 .car img{border-width:6px;border-radius:18px}
}
"""
# The icon's eagle and landscape, widened to fill the top of the page.
EAGLE = ('<path fill="#2A1712" d="M0 -150 C30 -150 44 -122 42 -84 C150 -128 268 -182 392 -150 C440 -138 478 -112 512 -66 L436 -82 L522 6 L428 -34 L492 70 L392 14 L420 92 C352 34 190 36 72 72 C64 110 54 136 46 156 L96 262 L0 330Z'
         'M0 -150 C-30 -150 -44 -122 -42 -84 C-150 -128 -268 -182 -392 -150 C-440 -138 -478 -112 -512 -66 L-436 -82 L-522 6 L-428 -34 L-492 70 L-392 14 L-420 92 C-352 34 -190 36 -72 72 C-64 110 -54 136 -46 156 L-96 262 L0 330Z"/>'
         '<path fill="#F4EBDC" d="M-20 -140C-18 -160 -4 -176 14 -176C10 -166 16 -152 20 -140C8 -148 -8 -148 -20 -140Z"/>')
SCENE = f"""<svg class="scene" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
<circle cx="1090" cy="410" r="262" fill="#FBDD96"/>
<path fill="#DB7F31" d="M0 640L120 590L250 622L420 540L560 600L700 560L860 610L1040 520L1190 588L1330 548L1440 580V900H0Z"/>
<path fill="#C9602A" d="M0 700L160 640L300 690L470 610L650 684L830 620L1010 690L1180 622L1320 676L1440 640V900H0Z"/>
<path fill="#96391A" d="M0 780L190 716L380 772L600 700L820 772L1050 706L1260 770L1440 724V900H0Z"/>
<path fill="#5B1F0E" d="M0 842C260 780 520 776 780 796S1240 850 1440 812V900H0Z"/>
<path fill="#F58A2E" d="M606 787H630C720 812 540 830 566 858C580 874 640 880 640 900H440C440 874 420 846 500 824C570 806 620 800 606 787Z"/>
<g transform="translate(690 560) rotate(-10) scale(.24)">{EAGLE}</g></svg>"""
NAV = '<a href="/#carplay">CarPlay</a><a class="wide" href="/#plan">Trip plan</a><a href="/#maps">Maps</a><a href="/#plus">What’s free</a><a href="/support">Support</a>'

def shell(title, about, body, extra="", path="/"):
    return f"""<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{about}">
<link rel="canonical" href="https://bushpilot.app{path}">
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:title" content="{title}"><meta property="og:description" content="{about}"><meta property="og:url" content="https://bushpilot.app{path}">
<meta property="og:type" content="website"><meta property="og:image" content="https://bushpilot.app/share.png"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#e9a03a">
<style>{CSS}{extra}</style></head><body>
{body}
<footer class="band dark"><div class="in"><nav><a href="/support">Support</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="mailto:{EMAIL}">{EMAIL}</a></nav>
<p class="small">Maps and data in the pictures: AUSTopo and the 1:1&nbsp;000&nbsp;000 map (CC BY) © Commonwealth of Australia (Geoscience Australia). NSW 1:25 000 map © State of New South Wales (Spatial Services). Tasmanian map from theLIST © State of Tasmania (CC BY 3.0 AU). Land tenure: ABARES. Reserves: NSW Crown Lands and NSW National Parks and Wildlife Service. All <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> unless shown. Street map: OpenFreeMap © OpenMapTiles, data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. Topo map: © OpenTopoMap (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>). Weather: Apple Weather. Tides: WorldTides, not for navigation. Fuel prices: NSW FuelCheck, on the day of the picture. No publisher or government endorses BushPilot. BushPilot shows general information: check official sources, and obey road signs and closures.</p>
<p class="small">Apple, iPhone, iPad and CarPlay are trademarks of Apple Inc., registered in the US and other countries. App Store is a service mark of Apple Inc.</p></div></footer>
</body></html>
"""

def head(logo_only=False):
    return f'<header><a class="logo" href="/"><img src="/icon.svg" alt="" width="40" height="40">BushPilot</a>{NAV}</header>'

def shot(name, alt, h=1434, w=660, lazy=""):
    return f'<div class="phone"><img src="/{name}.webp" width="{w}" height="{h}" alt="{alt}"{lazy}></div>'
LAZY = ' loading="lazy"'

home = f"""<div class="hero">{SCENE}{head()}
<div class="pitch"><div class="words"><h1>See what’s over the next ridge</h1>
<p>Most maps give you a line to follow. BushPilot shows you the country you’re travelling through: the peaks, gorges and lookouts around you, the towns nearby, and what’s at any spot you touch, even when the signal runs out.</p>
<span class="soon">Coming soon to iPhone, iPad and CarPlay</span></div>
{shot("phone-map", "BushPilot on an iPhone: a topographic map around Thredbo, with arrows to nearby peaks and towns")}</div></div>
<main>
<section class="band dark" id="carplay"><div class="in car"><div class="top"><h2>Built for CarPlay</h2>
<p>A full moving map on your car’s screen, not just the road ahead. Follow directions, search, and check the weather, fuel and your trip plan without picking up your phone. The map fills the whole display, wide or tall, so the big screen in a newer car shows you more country.</p></div>
<figure><img src="/car.webp" width="1400" height="694" alt="BushPilot in CarPlay: a turn card and the route north from Barrengarry over a topographic map, with speed and elevation"><figcaption class="small">Climbing out of Kangaroo Valley, NSW, in CarPlay. A staged trip.</figcaption></figure></div></section>
<section class="band" id="plan"><div class="in plan"><div><h2>A trip plan that knows when you’ll get there</h2>
<p class="lead">Pick a destination and BushPilot lists the towns on the way. Each one shows when you’ll arrive, the weather at that hour and the cheapest fuel in town, where prices are published. By the sea, it shows the tide too.</p>
<p class="lead">Stop for a long lunch and the times and forecasts move with you. Leaving tomorrow? Choose the time and see the day before you set off.</p>
<figure><img src="/car-plan.webp" width="1400" height="694" loading="lazy" alt="The trip plan in CarPlay, from Frederickton to Lennox Head, with arrival times, weather, fuel prices and high tides"><figcaption class="small">The same plan on the car’s screen.</figcaption></figure></div>
{shot("phone-plan", "The trip plan on an iPhone: arrival time, weather, cheapest fuel and tide for Woolgoolga, Tucabia and Maclean", 1431, lazy=LAZY)}</div></section>
<section class="band dark"><div class="in two">{shot("phone-directions", "Directions drawn over the topographic map near Thredbo")}{shot("phone-here", "What’s here: the next 12 hours of weather and the land tenure for a spot on the map")}
<div class="text"><h2>Read the landscape as you go</h2><div class="list">
<div><h3>Know what you’re looking at</h3><p>The nearest peaks, waterfalls, caves and lookouts by name, each with an arrow pointing the way.</p></div>
<div><h3>Ask “What’s here?”</h3><p>Hold a finger on the map for the weather, tides, soil, climate and who manages the land.</p></div>
<div><h3>Directions without a signal</h3><p>Download a state and get spoken, turn-by-turn directions worked out on your phone. Or follow a GPX track, or your own track back the way you came.</p></div>
</div></div></div></section>
<section class="band maps" id="maps"><div class="in"><h2>Any map, from your paddock to the planet</h2>
<p class="lead">Use the clean street map to get through the city. Out bush, stay with it or switch to a topographic map, and step between maps of the same place as you go.</p>
<ul class="scales">
<li>{shot("map-city", "The street map in central Sydney", 1214, 560, LAZY)}<h3>City streets</h3><p>A sharp vector map with streets, buildings and transport.</p></li>
<li>{shot("map-million", "A 1:1 000 000 map of the Blue Mountains", 1214, 560, LAZY)}<h3>The big picture</h3><p>The Blue Mountains at 1:1&nbsp;000&nbsp;000, for seeing how the country fits together.</p></li>
<li>{shot("map-state", "The Tasmanian topographic map at Cradle Mountain", 1214, 560, LAZY)}<h3>State maps</h3><p>Cradle Mountain on Tasmania’s own topographic map.</p></li>
<li>{shot("map-detail", "A 1:25 000 map of Katoomba and the Three Sisters", 1214, 560, LAZY)}<h3>Close detail</h3><p>Katoomba at 1:25&nbsp;000, with walking tracks, lookouts and cliff lines.</p></li>
</ul><div class="cols">
<div><h3>Good maps built in</h3><p>Street and topographic maps are ready when you open the app. Add Geoscience Australia maps of the whole country, or government sheets for the spot you’re looking at.</p></div>
<div><h3>Bring your own</h3><p>A farm plan, an old parish map or a map of the world: import GeoTIFF, GeoPDF, OziExplorer and MBTiles files, or line up a photo of a paper map yourself.</p></div>
<div><h3>There without a signal</h3><p>Downloaded and imported maps stay on your phone, along with street maps for each state.</p></div>
<div><h3>Fuel and charging</h3><p>Fuel prices in WA, SA, NSW, the ACT, Tasmania and Victoria, and EV chargers around Australia.</p></div>
<div><h3>The road ahead</h3><p>Weather for when you’ll reach each town, plus known gates and NSW park closures along your route.</p></div>
<div><h3>Every trip recorded</h3><p>Tracks save themselves when you stop, sync through your own iCloud, and export as GPX.</p></div>
</div></div></section>
<section class="band land" id="land"><div class="in">{shot("phone-land", "Public land near Nundle, NSW: Sheeba Dam Reserve and Ben Halls Gap National Park coloured and named on a topographic map", 1431, lazy=LAZY)}
<div><h2>Find the public land worth exploring</h2>
<p class="lead">Turn on the land layer and many of Australia’s national parks, nature reserves and Crown land reserves stand out in colour, with their names on the map.</p>
<p class="lead">Hold a finger on one to see what it is and who manages it. It’s an easy way to notice the little reserve by the river that you’d otherwise drive straight past.</p>
<p class="note">Being on the map doesn’t mean it’s open. Some Crown land is leased, fenced or closed, so check with whoever manages it before you go in.</p></div></div></section>
<section class="band" id="plus"><div class="in"><h2>Start free. Add Plus when you travel.</h2><div class="price">
<div class="free"><h3>Free</h3><ul><li>Online street and topographic maps</li><li>Fuel prices on the map</li><li>Track recording</li><li>Your own tracks, places and imported maps</li><li>Peaks, towns and “What’s here?”</li></ul></div>
<div class="plus"><h3>BushPilot Plus</h3><ul><li>Turn-by-turn directions, with or without a signal</li><li>CarPlay</li><li>Maps to download by state</li><li>Weather, and the trip plan</li></ul>
<p style="margin-top:22px">Monthly or yearly, with one month free for new subscribers.</p></div></div>
<p style="margin-top:26px">No account, no ads and no tracking. Your location is only used to give you the features you use: we don’t keep it, see it or sell it. <a href="/privacy">How BushPilot handles your data</a></p></div></section>
</main>"""

TEXT_CSS = "header{background:var(--sky)}main{max-width:760px;margin:auto;padding:clamp(36px,6vw,72px) 20px}main h1{font-size:clamp(32px,5vw,46px);margin-bottom:20px}main h2{font-size:23px;letter-spacing:0;margin:36px 0 10px}main p{margin:10px 0}main ul{padding-left:22px}main li{margin:7px 0}"

def text(src):
    out, items, first = [], [], True
    def flush():
        if items: out.append("<ul>" + "".join(items) + "</ul>"); items.clear()
    for line in filter(None, (l.strip() for l in src.splitlines())):
        if line.startswith("- "): items.append(f"<li>{html.escape(line[2:])}</li>"); continue
        flush()
        if line.startswith("# "):
            out.append(f"<{'h1' if first else 'h2'}>{html.escape(line[2:])}</{'h1' if first else 'h2'}>"); first = False
        else: out.append(f"<p>{html.escape(line)}</p>")
    flush()
    return "".join(out)

SUPPORT = """# Support
Something not working, or a question? Email us and say which iPhone or iPad you have, and what you were doing.
<<EMAIL>>
# Common questions
- Directions say a state isn't downloaded: open … > Offline downloads and get directions for each state you'll drive in. Wi-Fi is best.
- The track stopped by itself: BushPilot saves the trip after 30 minutes without moving. Opening it again starts a new one.
- The track has gaps with the phone in a pocket: set Location to Always for BushPilot in the iPhone's Settings.
- A station shows no fuel price: BushPilot shows a price only if it was confirmed in the last 48 hours.
- A map won't import: BushPilot reads MBTiles, GeoTIFF, GeoPDF and OziExplorer maps, and pictures you line up yourself.
- Change or cancel a subscription: open Settings on your iPhone, tap your name, then Subscriptions.
# A mistake on the map
Roads, tracks and gates come mostly from OpenStreetMap, which anyone can correct at openstreetmap.org.
"""
contact = f'<p><a href="mailto:{EMAIL}">{EMAIL}</a></p>'
def doc(src): return f"{head()}<main>{text(src)}</main>"
pages = {
    "index": shell("BushPilot: touring maps for Australia", "Touring maps for iPhone, iPad and CarPlay that show you the country you’re travelling through, even when the signal runs out.", home, HOME_CSS),
    "support": shell("BushPilot support", "Help with BushPilot, and how to contact us.", doc(SUPPORT).replace("<p>&lt;&lt;EMAIL&gt;&gt;</p>", contact), TEXT_CSS, "/support"),
    "privacy": shell("BushPilot privacy policy", "What BushPilot does and doesn’t do with your data.", doc(open(app + "/Privacy.txt").read()).replace("</main>", "<h2>Contact</h2>" + contact + "</main>"), TEXT_CSS, "/privacy"),
    "terms": shell("BushPilot terms of use", "The terms for using BushPilot.", doc(open(app + "/Terms.txt").read()).replace("</main>", "<h2>Contact</h2>" + contact + "</main>"), TEXT_CSS, "/terms"),
    "404": shell("Page not found", "That page isn’t here.", f'{head()}<main><h1>Off the map</h1><p>There’s no page here. <a href="/">Go to BushPilot’s home page</a></p></main>', TEXT_CSS, "/404"),
}
for name, page in pages.items():
    open(f"{here}/public/{name}.html", "w").write(page)
open(f"{here}/share.svg", "w").write(SCENE.replace('class="scene" ', 'xmlns="http://www.w3.org/2000/svg" width="1200" height="630" ').replace('viewBox="0 0 1440 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true">', 'viewBox="0 144 1440 756"><rect y="0" width="1440" height="900" fill="#E9A03A"/>').replace("</svg>", '<g font-family="Avenir Next,Avenir,sans-serif" fill="#2A1712"><text x="80" y="290" font-size="104" font-weight="800">BushPilot</text><text x="84" y="356" font-size="42" font-weight="600">See what’s over the next ridge</text></g></svg>'))
subprocess.run(["rsvg-convert", f"{here}/share.svg", "-o", f"{here}/public/share.png"], check=True)
os.remove(f"{here}/share.svg")
