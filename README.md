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
    python3 -I upload_maps.py out                         # uploads changed files, rewrites index.json

Re-run the street map now and then (OpenFreeMap rebuilds weekly). Map data ©
OpenStreetMap contributors (ODbL), OpenMapTiles, OpenFreeMap; AUSTopo © Commonwealth of
Australia (Geoscience Australia), CC BY 4.0. Hema maps must never go here.
