# TrackMap fuel price relay

Fetches NSW, ACT and Tasmanian fuel prices from the NSW Government's FuelCheck API every
hour and publishes them as one file on GitHub Pages, at `/fuel/east.json`. The TrackMap
app reads that file, so the API key never ships inside the app and the API's monthly
request limit doesn't grow with the number of users.

## Setup

1. Repository secrets (Settings → Secrets and variables → Actions):
   `FUELCHECK_KEY` and `FUELCHECK_SECRET`, from a FuelCheck app registered at api.nsw.gov.au
   used only for this relay (hourly runs make about 2,200 requests a month).
2. Settings → Pages → Source: **GitHub Actions**.
3. Actions → Fuel price relay → **Run workflow**, once, to publish the first file.

Fuel prices: FuelCheck, NSW Government.

## Cloudflare Worker (current)

`worker/` is the live relay at https://trackmap-fuel.trackmap.workers.dev. It serves
fuel prices near a point and the map files below, and needs the app's key
(`X-TrackMap-Key`). Setup: `worker/setup.sh` (after `npx wrangler login`); secrets live
in `worker/.dev.vars`, which is never committed. Usage counts for state schemes:
`worker/usage-report.sh "South Australia"`.

## Map files (R2 bucket `trackmap-maps`)

One MBTiles file per state for AUSTopo 1:250 000 and for the street map:

    cd maps
    python3 -I make_street_states.py out                  # street-<state>.mbtiles from OpenFreeMap's planet
    python3 -I make_austopo_states.py "…/AUSTopo 250K.mbtiles" out   # austopo-<state>.mbtiles
    python3 make_topo_states.py out tas                   # topo-tas.mbtiles (about 20 minutes)
    python3 make_topo_states.py out qld                   # topo-qld.mbtiles (about 50 minutes)
    python3 -I upload_maps.py out                         # uploads changed files, rewrites index.json

Re-run the street map now and then (OpenFreeMap rebuilds weekly). Map data ©
OpenStreetMap contributors (ODbL), OpenMapTiles, OpenFreeMap; AUSTopo © Commonwealth of
Australia (Geoscience Australia), CC BY 4.0. `topo-tas.mbtiles` is the topographic base map
from theLIST © State of Tasmania, CC BY 3.0 AU; `topo-qld.mbtiles` is © State of Queensland,
CC BY 4.0. Keep the bucket under R2's free 10 GB. Hema maps must never go here, nor the TASMAP
scans (CC BY-NC-ND).

The workflow `topo-maps.yml` rebuilds both state topographic maps every 5 December and uploads
them; to try it without uploading, run it from the Actions tab with **test_zoom: 10**. The
monthly workflow commits `maps/last-refresh.txt` so GitHub doesn't switch the schedules off.

### Scanned map sheets

Geoscience Australia's scanned 1:100 000 and 1:50 000 sheets (`maps/scans.json`) aren't hosted here:
phones fetch them from the publisher. `maps/place_scans.py` measures where each map sits on its scan,
reading about 18 MB of each 300 MB file. Run it with the workflow `place-scans.yml`, then run the
workflow again with `check_run` set to that run's number: `maps/check_corners.py` finds each map's
four printed corners and corrects or rejects the position. `maps/place_odd.py` handles sheets whose
edges the catalogue rounds. Download the checked results, then `maps/scans_to_app.py` makes the app's
`GAScans.txt`. In December 2026, 4,026 of 4,176 sheets passed. The other 150 were placed by reading their
printed corners by eye (`maps/placed_by_hand.jsonl`), and the script adds them.

### Turn lanes (`lanes.bin`)

The monthly workflow (`street-maps.yml`, job `lanes`) also rebuilds TrackMap's turn-lane
file from Geofabrik's OpenStreetMap extract for Australia and uploads it as `lanes.bin`,
with its data date in `lanes.json`. The app checks weekly and downloads it (about 2 MB)
when it's newer than its own copy. Run just this part from the Actions tab with
**only: lanes**. By hand (needs osmium-tool):

    osmium tags-filter australia-latest.osm.pbf w/turn:lanes w/turn:lanes:forward w/turn:lanes:backward -o lanes.osm.pbf --overwrite
    osmium export lanes.osm.pbf -f geojsonseq -o lanes.geojsonseq --overwrite
    python3 -I make_lanes.py lanes.geojsonseq lanes.bin
    python3 -I upload_lanes.py lanes.bin YYYYMMDD

`make_lanes.py` is a copy of `Tools/make_lanes.py` in the TrackMap repository; keep them the same.

## Offline directions packs

The monthly job also builds Valhalla routing tiles (pyvalhalla 3.9.3, matching the app's
valhalla-mobile 0.6.6) for all of Australia from the same OpenStreetMap extract, then
`maps/make_routing_packs.py` splits them into `routing-<state>.tar.gz`: every tile that
touches the state's Geofabrik boundary, with about 25 km to spare. Being one build, packs
join at the borders. `maps/upload_maps.py packs` uploads them and lists them in index.json
with kind "routing". About 580 MB for all seven.

