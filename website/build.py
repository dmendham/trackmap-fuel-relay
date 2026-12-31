#!/usr/bin/env python3
"""Writes the website into public/. The terms and privacy pages come from the same text files
the app shows. Usage: python3 build.py ~/Developer/TrackMap/TrackMap"""
import html, json, os, re, subprocess, sys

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
.ipad{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:clamp(28px,5vw,72px);align-items:center}
.ipad figure{margin:0}.ipad img{border:14px solid #1b0f0b;border-radius:34px;width:100%;box-shadow:0 24px 50px #2a171255}
.sage{background:#e3ead0}.ticks{padding-left:20px;margin:18px 0}.ticks li{margin:9px 0}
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
 .plan,.ipad,.land .in{grid-template-columns:minmax(0,1fr)}.ipad img{border-width:8px;border-radius:22px}.plan>.phone,.land .phone{width:min(290px,80vw);margin:auto}.land .phone{order:1}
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
NAV = '<a href="/#carplay">CarPlay</a><a class="wide" href="/#plan">Trip plan</a><a class="wide" href="/#walks">Walks</a><a href="/maps">Maps</a><a href="/#plus">What’s free</a><a href="/support">Support</a>'

# Tells search engines the site's name. The app's own details go in once it's in the App Store.
SITE = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": "BushPilot",
    "alternateName": "BushPilot: Offline Explorer", "url": "https://bushpilot.app/", "inLanguage": "en-AU"}) + "</script>"

def shell(title, about, body, extra="", path="/"):
    return f"""<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{about}">
{'<meta name="robots" content="noindex">' if path == "/404" else f'<link rel="canonical" href="https://bushpilot.app{path}">'}
<link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:title" content="{title}"><meta property="og:description" content="{about}"><meta property="og:url" content="https://bushpilot.app{path}">
<meta property="og:type" content="website"><meta property="og:site_name" content="BushPilot"><meta property="og:locale" content="en_AU"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="BushPilot: an eagle over desert ranges"><meta property="og:image" content="https://bushpilot.app/share.png"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#e9a03a">
{SITE if path == '/' else ''}<style>{CSS}{extra}</style></head><body>
{body}
<footer class="band dark"><div class="in"><nav><a href="/support">Support</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="mailto:{EMAIL}">{EMAIL}</a></nav>
<p class="small">Maps and data in the pictures: AUSTopo, the 1:1&nbsp;000&nbsp;000 map and the Alice Springs sheet (CC BY) © Commonwealth of Australia (Geoscience Australia). NSW 1:25 000 map © State of New South Wales (Spatial Services). Tasmanian map from theLIST © State of Tasmania (CC BY 3.0 AU). Land tenure: ABARES. Reserves: NSW Crown Lands and NSW National Parks and Wildlife Service, which also supplies the walking track. All <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> unless shown. Street map: OpenFreeMap © OpenMapTiles, data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. Topo map: © OpenTopoMap (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>). Weather: Apple Weather. Tides: WorldTides, not for navigation. Fuel prices: NSW FuelCheck, on the day of the picture. No publisher or government endorses BushPilot. BushPilot shows general information: check official sources, and obey road signs and closures.</p>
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
<p>Offline maps of Australia for road trips, caravanning, 4WD touring and bushwalks.</p>
<span class="soon">Coming soon to iPhone, iPad and CarPlay</span></div>
{shot("phone-map", "BushPilot on an iPhone: a topographic map around Thredbo, with arrows to nearby peaks and towns")}</div></div>
<main>
<section class="band dark" id="carplay"><div class="in car"><div class="top"><h2>Built for CarPlay</h2>
<p>A full moving map on your car’s screen, not just the road ahead. Follow directions, search, and check the weather, fuel and your trip plan without picking up your phone. The map fills the whole display, wide or tall, so the big screen in a newer car shows you more country.</p></div>
<figure><img src="/car.webp" width="1400" height="694" alt="BushPilot in CarPlay: a turn card and the route north from Barrengarry over a topographic map, with speed and elevation"><figcaption class="small">Climbing out of Kangaroo Valley, NSW, in CarPlay. A staged trip.</figcaption></figure></div></section>
<section class="band sage" id="ipad"><div class="in ipad"><div><h2>Any iPad can come along</h2>
<p class="lead">Most iPads have no GPS, so away from Wi-Fi they lose track of where you are. BushPilot fixes that: your iPhone sends its position to your iPad, and the iPad becomes the big map on the passenger’s lap or the camp table.</p>
<ul class="ticks"><li>It works over Bluetooth, so you need no signal, hotspot or extra gadget.</li>
<li>Type a code once. After that, they find each other whenever they’re close.</li>
<li>Leave the iPhone locked in your pocket or running CarPlay while you use the iPad.</li></ul>
<p class="note">You need BushPilot on both, and the iPad needs iPadOS 17 or later. Save your maps on the iPad before you go. Using your iPhone’s GPS is part of BushPilot Plus, and one subscription covers both devices if they use the same Apple Account.</p></div>
<figure><img src="/ipad.webp" width="1400" height="1050" loading="lazy" alt="BushPilot on an iPad: walking beside Wilpena Pound on a topographic map, with nearby peaks, lookouts and towns"><figcaption class="small">Wilpena Pound, SA, on an iPad. A staged walk.</figcaption></figure></div></section>
<section class="band" id="plan"><div class="in plan"><div><h2>A trip plan that knows when you’ll get there</h2>
<p class="lead">Pick a destination and BushPilot lists the towns on the way. Each one shows when you’ll arrive, the weather at that hour and the cheapest fuel in town, where prices are published. By the sea, it shows the tide too.</p>
<p class="lead">Stop for a long lunch and the times and forecasts move with you. Leaving tomorrow? Choose the time and see the day before you set off.</p>
<figure><img src="/car-plan.webp" width="1400" height="694" loading="lazy" alt="The trip plan in CarPlay, from Frederickton to Lennox Head, with arrival times, weather, fuel prices and high tides"><figcaption class="small">The same plan on the car’s screen.</figcaption></figure></div>
{shot("phone-plan", "The trip plan on an iPhone: arrival time, weather, cheapest fuel and tide for Woolgoolga, Tucabia and Maclean", 1431, lazy=LAZY)}</div></section>
<section class="band dark"><div class="in two">{shot("phone-directions", "Directions drawn over the topographic map near Thredbo")}{shot("phone-here", "What’s here: the next 12 hours of weather and the land tenure for a spot on the map")}
<div class="text"><h2>Read the landscape as you go</h2><div class="list">
<div><h3>Know what you’re looking at</h3><p>The nearest peaks, waterfalls, caves and lookouts by name, each with an arrow pointing the way.</p></div>
<div><h3>Ask “What’s here?”</h3><p>Hold a finger on the map for the weather, tides, soil, climate and who manages the land.</p></div>
<div><h3>Directions without a signal</h3><p>Download a state and get spoken, turn-by-turn directions worked out on your iPhone or iPad. Or follow a GPX track, or your own track back the way you came.</p></div>
</div></div></div></section>
<section class="band" id="walks"><div class="in plan"><div><h2>Leave the car and follow a track</h2>
<p class="lead">Touch a walking track to see where it goes, then follow it with turns, distance to go and your position on the map. Going somewhere new? BushPilot can direct you to the start first.</p>
<div class="list">
<div><h3>Paths already on the map</h3><p>Walking paths across Australia from OpenStreetMap. Touch one on the street map to follow it.</p></div>
<div><h3>National park tracks</h3><p>About 6,500 park tracks and track sections in NSW and South Australia are built in, with their length and, where the park lists it, the grade.</p></div>
<div><h3>Tracks you find online</h3><p>Walking clubs, park websites and other walkers share tracks as GPX or KML files. Import one and follow it.</p></div>
<div><h3>Your own</h3><p>Record a walk, keep it, and follow it again or back the way you came.</p></div></div>
<p class="note">Tracks close and signs move. Check with the park before you go, and follow the markers on the ground.</p></div>
{shot("phone-walk", "The Grand Canyon Walking Track in the Blue Mountains highlighted on a topographic map, with its grade, its length of 4.1 km and a button to follow it", 1431, lazy=LAZY)}</div></section>
<section class="band maps" id="maps"><div class="in"><h2>Any map, from your paddock to the planet</h2>
<p class="lead">Use the clean street map to get through the city. Out bush, stay with it or switch to a topographic map, and step between maps of the same place as you go. <a href="/maps">See every map and where it comes from</a></p>
<ul class="scales">
<li>{shot("map-city", "The street map in central Sydney", 1214, 560, LAZY)}<h3>City streets</h3><p>A sharp vector map with streets, buildings and transport.</p></li>
<li>{shot("map-million", "A 1:1 000 000 map of the Blue Mountains", 1214, 560, LAZY)}<h3>The big picture</h3><p>The Blue Mountains at 1:1&nbsp;000&nbsp;000, for seeing how the country fits together.</p></li>
<li>{shot("map-state", "The Tasmanian topographic map at Cradle Mountain", 1214, 560, LAZY)}<h3>State maps</h3><p>Cradle Mountain on Tasmania’s own topographic map.</p></li>
<li>{shot("map-detail", "A 1:25 000 map of Katoomba and the Three Sisters", 1214, 560, LAZY)}<h3>Close detail</h3><p>Katoomba at 1:25&nbsp;000, with walking tracks, lookouts and cliff lines.</p></li>
</ul><div class="cols">
<div><h3>Good maps built in</h3><p>Street and topographic maps are ready when you open the app. Add Geoscience Australia maps of the whole country, or government sheets for the spot you’re looking at.</p></div>
<div><h3>Bring your own</h3><p>A farm plan, an old parish map or a map of the world: import GeoTIFF, GeoPDF, OziExplorer and MBTiles files, or line up a photo of a paper map yourself.</p></div>
<div><h3>Offline maps, no signal needed</h3><p>Downloaded and imported maps stay on your iPhone or iPad, along with street maps for each state.</p></div>
<div><h3>Fuel and charging</h3><p>Fuel prices in WA, SA, NSW, the ACT, Tasmania and Victoria, and EV chargers around Australia.</p></div>
<div><h3>The road ahead</h3><p>Weather for when you’ll reach each town, plus known gates and NSW park closures along your route.</p></div>
<div><h3>Every trip recorded</h3><p>Tracks save themselves when you stop, sync through your own iCloud, and export as GPX.</p></div>
</div></div></section>
<section class="band land" id="land"><div class="in">{shot("phone-land", "The Nature and reserves overlay near Nundle, NSW: Ben Halls Gap National Park and Nature Reserve, The Hanging Rock Reserve and Sheeba Dam Reserve coloured and named on a topographic map", 1431, lazy=LAZY)}
<div><h2>Find the public land worth exploring</h2>
<p class="lead">Turn on the Nature and reserves overlay and many of Australia’s national parks, nature reserves, public forests and Crown reserves stand out in colour, named and drawn at their real boundaries. Nothing else gets in the way.</p>
<p class="lead">Hold a finger on one to see what it is and who manages it. It’s an easy way to notice the little reserve by the river that you’d otherwise drive straight past.</p>
<p class="note">Being on the map doesn’t mean it’s open. Some Crown land is leased, fenced or closed, so check with whoever manages it before you go in.</p></div></div></section>
<section class="band" id="plus"><div class="in"><h2>Start free. Add Plus when you travel.</h2><div class="price">
<div class="free"><h3>Free</h3><ul><li>Online street and topographic maps</li><li>Fuel prices on the map</li><li>Track recording</li><li>Your own tracks, places and imported maps</li><li>Peaks, towns and “What’s here?”: soil, climate and who manages the land</li></ul></div>
<div class="plus"><h3>BushPilot Plus</h3><ul><li>Turn-by-turn directions, with or without a signal, including along walking tracks</li><li>CarPlay</li><li>Maps to download by state</li><li>Weather, tides, and the trip plan</li><li>Your iPhone’s GPS on your iPad</li></ul>
<p style="margin-top:22px">Monthly or yearly, with one month free for new subscribers.</p></div></div>
<p style="margin-top:26px">No account, no ads and no tracking. Your location is only used to give you the features you use: we don’t keep it, see it or sell it. <a href="/privacy">How BushPilot handles your data</a></p></div></section>
</main>"""

MAPS_CSS = """
header{background:var(--sky)}
.top{background:var(--sun)}.top p{font-size:clamp(18px,1.6vw,20px);max-width:38em;margin-top:18px}
.jump{display:flex;flex-wrap:wrap;gap:4px 26px;margin-top:22px;font-weight:600}.jump a{padding:8px 0}
.lead{max-width:40em;margin-top:14px}
.rows{margin:30px 0 0;padding:0;list-style:none}
.rows li{display:grid;grid-template-columns:minmax(0,15em) minmax(0,1fr) minmax(0,14em);gap:6px clamp(20px,4vw,56px);padding:20px 0;border-top:1px solid #2a171233}
.rows h3{margin:0}.rows span{display:block}
.src{font-size:15px}
.with{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,230px);gap:clamp(28px,5vw,72px);align-items:start}
.with .phone{border-width:7px;border-radius:32px}.with .phone img{border-radius:25px;width:100%}
.here{background:#fdeed3}
.dark .rows li{border-color:#fdeed344}
.halves{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:30px clamp(28px,5vw,72px);margin-top:30px}
.halves ul{margin:8px 0 0;padding-left:20px}.halves li{margin:7px 0}
.after{max-width:44em;margin-top:24px}
.cal{display:grid;grid-template-columns:minmax(0,1fr) repeat(2,minmax(0,230px));gap:clamp(24px,4vw,52px);align-items:center;margin:56px 0 40px}
.cal h3{font-size:24px}.cal p{margin-top:12px}.cal ol{margin:14px 0 0;padding-left:22px}.cal li{margin:9px 0}
.cal figure{margin:0}.cal figcaption{margin-top:14px;text-align:center;font-weight:600}
.cal .phone{border-width:7px;border-radius:32px}.cal .phone img{border-radius:25px;width:100%}
@media(max-width:820px){.rows li,.with,.halves{grid-template-columns:minmax(0,1fr)}.with .phone{width:min(230px,70vw);margin:0 auto}
.cal{grid-template-columns:repeat(2,minmax(0,1fr));gap:26px 16px;align-items:start}.words2{grid-column:1/-1}.cal .phone{border-width:5px;border-radius:26px;max-width:230px;margin:0 auto}.cal .phone img{border-radius:21px}}
"""
def rows(*items):
    return '<ul class="rows">' + "".join(f'<li><h3>{n}</h3><p>{t}</p><p class="src">{c}</p></li>' for n, t, c in items) + "</ul>"

MAPS = f"""{head()}<main>
<section class="band top"><div class="in"><h1>The maps, and where they come from</h1>
<p>BushPilot opens with maps of the whole country. You can add free government maps from inside the app, bring maps you’ve bought elsewhere, or line up a photo of a paper one.</p>
<nav class="jump" aria-label="On this page"><a href="#included">In the app</a><a href="#here">From “What’s here?”</a><a href="#buy">Sold separately</a><a href="#import">Any other map</a><a href="#overlays">Overlays</a><a href="#walks">Walking tracks</a></nav></div></section>
<section class="band" id="included"><div class="in with"><div><h2>Ready when you open the app</h2>
<p class="lead">These three show wherever you have a signal, with nothing to set up.</p>
{rows(
("Street map", "A sharp vector map of streets, buildings, tracks and paths. It stays clear at any zoom.", '<a href="https://openfreemap.org/">OpenFreeMap</a>, from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'),
("Topographic map", "Contours, hill shading, tracks and creeks.", '<a href="https://opentopomap.org/about">OpenTopoMap</a>, from OpenStreetMap and SRTM heights'),
("Aerial view", "Satellite and aerial photos, for planning on your iPhone or iPad. It isn’t shown in CarPlay.", "Apple Maps"))}
<h2 style="margin-top:56px">Download a state for offline use</h2>
<p class="lead">Found under Offline downloads. Get them on Wi-Fi before you leave, and they work with no signal. Downloads are part of BushPilot Plus.</p>
{rows(
("Street map", "Every state and territory, one at a time. From about 90 MB for the NT to 560 MB for NSW.", "OpenFreeMap, from OpenStreetMap"),
("AUSTopo 1:250&nbsp;000", "The national touring map, covering every state and territory. From about 95 MB for Tasmania to 1.2 GB for WA.", '<a href="https://www.ga.gov.au/scientific-topics/national-location-information/topographic-maps">Geoscience Australia</a>'),
("Tasmania’s topographic map", "The whole state in close detail, with contours, walking tracks and creeks. About 920 MB.", '<a href="https://www.thelist.tas.gov.au">theLIST</a>, State of Tasmania'),
("Queensland’s topographic map", "The whole state, with contours, tracks, creeks and parks, plus the reefs and islands. About 980 MB.", "State of Queensland"))}
</div>
{shot("map-state", "Tasmania’s topographic map at Cradle Mountain", 1214, 560)}</div></section>
<section class="band here" id="here"><div class="in with"><div><h2>Free sheets for the spot you touch</h2>
<p class="lead">Hold a finger on the map, open “What’s here?” and choose Maps to download. BushPilot lists the government map sheets that cover that spot. They come straight from the publisher to your iPhone or iPad, already in position. Adding them is part of BushPilot Plus.</p>
{rows(
("NSW and the ACT", "1:25&nbsp;000, 1:50&nbsp;000 and 1:100&nbsp;000 sheets, about 1,100 in all. The most detailed ones cover the more settled parts of the state.", '<a href="https://portal.spatial.nsw.gov.au">NSW Spatial Services</a>'),
("Queensland", "QTopo sheets at 1:25&nbsp;000, 1:50&nbsp;000 and 1:100&nbsp;000, where the state publishes them.", '<a href="https://qtopo.information.qld.gov.au/">QTopo</a>, State of Queensland'),
("National 1:50&nbsp;000 and 1:100&nbsp;000", "About 4,100 scanned sheets from around Australia. They’re full of detail, but many are decades old, so roads and tracks may have changed.", "Geoscience Australia"),
("National 1:1&nbsp;000&nbsp;000", "49 sheets covering all of Australia, for seeing how the country fits together.", "Geoscience Australia"))}</div>
{shot("map-detail", "A 1:25 000 NSW map of Katoomba and the Three Sisters", 1214, 560, LAZY)}</div></section>
<section class="band" id="buy"><div class="in"><h2>Maps you can buy separately</h2>
<p class="lead">These come from their own publishers, not from us, and we earn nothing from the links. Buy the digital file, save it to your iPhone or iPad, then import it. Importing is free.</p>
{rows(
("Tasmania: TASMAP", "Digital maps at scales from 1:25&nbsp;000 to 1:500&nbsp;000, plus national park and walking maps. Each purchase includes a GeoTIFF and a GeoPDF; either can be imported.", '<a href="https://tasmapshop.au">TASMAP shop</a><br><a href="https://tasmapshop.au/collections/1-25-0000-topographic-cadastral-maps">1:25&nbsp;000 maps</a><br><a href="https://tasmapshop.au/collections/national-park-walk-recreation">Park and walking maps</a>'),
("Victoria: Vicmap", "More than 10,000 topographic maps of the state, or make your own for any spot in Victoria. Choose the digital version, which is a GeoPDF.", '<a href="https://vicmaptopo.land.vic.gov.au/">Vicmap Topographic Maps Online</a><br><a href="https://www.land.vic.gov.au/maps-and-spatial/maps/how-to-access-a-map">How to choose a map</a>'),
("South Australia: Mapland", "1:50&nbsp;000 topographic maps of the farming and settled areas. Ask which digital formats they offer before you buy.", '<a href="https://www.environment.sa.gov.au/topics/science/mapland/maps/topographic-cadastral">Mapland topographic maps</a>'))}
<p class="after">Some maps are sold only for use inside another company’s app, such as ExplorOz’s EOTopo in its Traveller app. Those can’t be brought into BushPilot, so check that you’ll get a file in one of the formats below.</p></div></section>
<section class="band dark" id="import"><div class="in"><h2>Any other map, if the format fits</h2>
<p class="lead">A farm plan, a club map, an old parish map or a map of somewhere overseas. Choose My maps, then Import maps, and pick the file from your device or iCloud Drive.</p>
<div class="halves">
<div><h3>Goes straight in</h3><ul><li>GeoTIFF</li><li>GeoPDF</li><li>OziExplorer: the .map file with its picture (JPG, PNG, BMP, TIFF or OZF2)</li><li>MBTiles made of pictures</li><li>JPG, PNG or TIFF with a world file</li><li>KMZ and KML picture overlays</li></ul></div>
<div><h3>Line it up yourself</h3><ul><li>A photo of a paper map or a trackhead sign</li><li>A scan or screenshot</li><li>An ordinary PDF with no position in it</li></ul><p style="margin-top:10px">Match a few points on the picture to the same points on the map, and BushPilot places it for you.</p></div>
<div><h3>Needs converting first</h3><ul><li>ECW and MrSID</li><li>OziExplorer OZF3 and OZF4</li><li>Vector MBTiles</li></ul><p style="margin-top:10px">A few overseas maps use a grid BushPilot doesn’t know. Free software such as <a href="https://qgis.org">QGIS</a> can convert most of these on a computer.</p></div>
</div>
<div class="cal"><div class="words2"><h3>Lining up a paper map</h3>
<p>This is a scan of a printed 1:50&nbsp;000 sheet of Alice Springs. It has no position of its own, so BushPilot needs a few matching points.</p>
<ol><li>Put the red cross on something you can find on both maps, such as a road junction.</li><li>Put the blue cross on the same spot on BushPilot’s map, and tap Add point.</li><li>Do that at least twice. Three or more points, spread towards the corners, are better.</li><li>Check your map sits neatly over ours, then tap Make map.</li></ol>
<p>If your map has a printed grid, you can type the coordinates instead. BushPilot shows how closely the points agree, so a wrong one stands out.</p></div>
<figure>{shot("phone-calibrate", "The calibration screen: a scanned Alice Springs map with five numbered points, above BushPilot’s own map with the same five points and the scan laid over it", 1431, lazy=LAZY)}<figcaption>Match the points</figcaption></figure>
<figure>{shot("phone-calibrated", "The finished Alice Springs map in use, with the position arrow on the Stuart Highway south of Heavitree Gap", 1431, lazy=LAZY)}<figcaption>Then see where you are on it</figcaption></figure></div>
<p class="after">Imported maps stay on your device. Use them under their publisher’s terms, and remember that an old map shows old roads.</p></div></section>
<section class="band here" id="overlays"><div class="in"><h2>Lay your own information on top</h2>
<p class="lead">Overlays draw over whichever map you’re using: a friend’s track, a list of campsites, a property boundary. Bring them in the same way, with Import maps. It’s free.</p>
{rows(
("GPX", "Tracks, routes and waypoints. Tracks and routes go into Tracks, ready to follow either way. Waypoints go into Places.", "From GPS units, watches and other mapping apps"),
("KML and KMZ", "Points, lines and areas, or a picture laid over the map.", "From Google Earth and many council and park websites"),
("GeoJSON", "Points, lines and areas.", "From mapping software and open data websites"))}
<p class="after">Tap a point, line or area to see its details. You can change a layer’s colour, rename it or hide it.</p>
<h2 style="margin-top:56px">Overlays already in the app</h2>
{rows(
("Nature and reserves", "Parks, nature reserves, public forests, travelling stock reserves and other public reserves, named and drawn at their real boundaries. Coverage depends on what each state publishes.", "State and territory governments"),
("Land tenure", "Who holds the land, across Australia: freehold, pastoral lease, Crown land and more, with reserves drawn over the top.", '<a href="https://doi.org/10.25814/89rx-zs30">ABARES</a>'),
("Soil", "Estimates of what’s underfoot.", '<a href="https://www.csiro.au/soil-and-landscape-grid">Soil and Landscape Grid</a>, CSIRO and TERN'),
("Climate", "Average rainfall from 1991 to 2020.", '<a href="https://www.longpaddock.qld.gov.au/silo/">SILO</a>, State of Queensland'))}</div></section>
<section class="band" id="walks"><div class="in with"><div><h2>Walking tracks to follow</h2>
<p class="lead">Touch a track, then choose to follow it from where you are or drive to its start first. Seeing and importing tracks is free; following them is part of BushPilot Plus.</p>
{rows(
("Paths on the street map", "Walking paths, bush tracks and fire trails right across Australia.", '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'),
("NSW park tracks", "About 4,000 tracks and track sections, drawn over any map. Many link to the park’s own page for the walk.", '<a href="https://datasets.seed.nsw.gov.au/dataset/asset-infrastructure-track-section8bfcf">NSW National Parks and Wildlife Service</a>'),
("South Australian park trails", "About 2,500 trails and trail sections, drawn over any map.", "SA Department for Environment and Water (CC BY 3.0 AU)"),
("Tracks from the internet", "GPX or KML files from walking clubs, park websites and track-sharing sites. Import them the same way as a map. Tracks from a GPX file can be followed in either direction.", "Whoever shared it, so check it’s recent"),
("Your own tracks", "Walks and drives you recorded. Follow one again, or back the way you came.", "You"))}
<p class="after">Track lines can be a few metres out, and tracks close. Check with the park before you go, and follow the signs on the ground.</p></div>
{shot("phone-walk", "The Grand Canyon Walking Track in the Blue Mountains, with its grade and length", 1431, lazy=LAZY)}</div></section>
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
- A map won't import: BushPilot reads MBTiles, GeoTIFF, GeoPDF and OziExplorer maps, and pictures you line up yourself. The Maps page lists what works.
- My iPad doesn't know where it is: most iPads have no GPS. On your iPhone, open … > iCloud, iPad and screen > GPS for an iPad and turn it on. On the iPad, open … > Use an iPhone's GPS and type the code. The iPad needs BushPilot Plus.
- Change or cancel a subscription: open Settings on your iPhone, tap your name, then Subscriptions.
# A mistake on the map
Roads, tracks and gates come mostly from OpenStreetMap, which anyone can correct at openstreetmap.org.
"""
contact = f'<p><a href="mailto:{EMAIL}">{EMAIL}</a></p>'
PRIVACY = open(app + "/Privacy.txt").read()
def doc(src): return f"{head()}<main>{text(src)}</main>"
pages = {
    "index": shell("BushPilot: offline touring maps for Australia, with CarPlay", "Offline topographic and street maps of Australia for iPhone, iPad and CarPlay. For road trips, 4WD touring and walks, with peaks, reserves, fuel and weather.", home, HOME_CSS),
    "support": shell("BushPilot support", "Help with BushPilot: offline directions, track recording, fuel prices, importing maps, using an iPad without GPS, and how to contact us.", doc(SUPPORT).replace("<p>&lt;&lt;EMAIL&gt;&gt;</p>", contact), TEXT_CSS, "/support"),
    "privacy": shell("BushPilot privacy policy", "BushPilot has no account, no ads and no tracking. What it does with your location and your data, and what it doesn’t.", doc(PRIVACY).replace("</main>", "<h2>Contact</h2>" + contact + "</main>"), TEXT_CSS, "/privacy"),
    "terms": shell("BushPilot terms of use", "The terms for using BushPilot.", doc(open(app + "/Terms.txt").read()).replace("</main>", "<h2>Contact</h2>" + contact + "</main>"), TEXT_CSS, "/terms"),
    "maps": shell("Topographic maps of Australia for iPhone and CarPlay | BushPilot", "Which topographic maps of Australia work offline in BushPilot: free government maps by state, maps sold separately, and importing GeoTIFF, GeoPDF and OziExplorer.", MAPS, MAPS_CSS, "/maps"),
    "404": shell("Page not found", "That page isn’t here.", f'{head()}<main><h1>Off the map</h1><p>There’s no page here. <a href="/">Go to BushPilot’s home page</a></p></main>', TEXT_CSS, "/404"),
}
for name, page in pages.items():
    open(f"{here}/public/{name}.html", "w").write(page)
open(f"{here}/share.svg", "w").write(SCENE.replace('class="scene" ', 'xmlns="http://www.w3.org/2000/svg" width="1200" height="630" ').replace('viewBox="0 0 1440 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true">', 'viewBox="0 144 1440 756"><rect y="0" width="1440" height="900" fill="#E9A03A"/>').replace("</svg>", '<g font-family="Avenir Next,Avenir,sans-serif" fill="#2A1712"><text x="80" y="290" font-size="104" font-weight="800">BushPilot</text><text x="84" y="356" font-size="42" font-weight="600">See what’s over the next ridge</text></g></svg>'))
subprocess.run(["rsvg-convert", f"{here}/share.svg", "-o", f"{here}/public/share.png"], check=True)
os.remove(f"{here}/share.svg")

# For search engines. The .txt key only proves the site is ours to IndexNow, so it's meant to be public.
INDEXNOW = "9c45c258c8d9c4fdb29e145c6ca4826f"
open(f"{here}/public/{INDEXNOW}.txt", "w").write(INDEXNOW)
open(f"{here}/public/robots.txt", "w").write("User-agent: *\nAllow: /\n\nSitemap: https://bushpilot.app/sitemap.xml\n")
open(f"{here}/public/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>https://bushpilot.app/{'' if n == 'index' else n}</loc></url>\n" for n in ("index", "maps", "support", "privacy", "terms")) + "</urlset>\n")
