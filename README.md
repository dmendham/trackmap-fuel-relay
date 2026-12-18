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
