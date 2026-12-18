#!/usr/bin/env python3
"""Fetch NSW and Tasmanian fuel prices from NSW FuelCheck and write one compact file.

Run hourly by .github/workflows/fuel-relay.yml. Needs FUELCHECK_KEY and FUELCHECK_SECRET
(from api.nsw.gov.au) in the environment. Writes <out>/fuel/east.json for the TrackMap app,
which reads it instead of calling the API itself, so the API key never ships in the app.
Uses only the Python standard library.
"""
import base64, datetime, json, os, sys, urllib.request, uuid

API = "https://api.onegov.nsw.gov.au"
STATES = ["NSW", "TAS"]


def get(url, headers):
    # The API's firewall refuses Python's default User-Agent.
    req = urllib.request.Request(url, headers={"User-Agent": "TrackMap-fuel-relay/1.0", **headers})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main(out_dir):
    key, secret = os.environ["FUELCHECK_KEY"], os.environ["FUELCHECK_SECRET"]
    basic = base64.b64encode(f"{key}:{secret}".encode()).decode()
    token = get(f"{API}/oauth/client_credential/accesstoken?grant_type=client_credentials",
                {"Authorization": "Basic " + basic})["access_token"]

    stations = []
    for state in STATES:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %I:%M:%S %p")
        d = get(f"{API}/FuelPriceCheck/v2/fuel/prices?states={state}", {
            "apikey": key, "Authorization": "Bearer " + token,
            "Content-Type": "application/json; charset=utf-8",
            "transactionid": str(uuid.uuid4()), "requesttimestamp": stamp})
        prices, updated = {}, {}
        for p in d.get("prices", []):
            if not p.get("price") or p["price"] <= 0:
                continue
            code = str(p["stationcode"])
            prices.setdefault(code, {})[p["fueltype"]] = p["price"]
            if p.get("lastupdated"):
                updated.setdefault(code, {})[p["fueltype"]] = p["lastupdated"]
        for s in d.get("stations", []):
            loc = s.get("location") or {}
            lat, lon, code = loc.get("latitude"), loc.get("longitude"), str(s.get("code"))
            if not lat or not lon or code not in prices:
                continue
            stations.append({
                "name": s.get("name") or "Service station", "brand": s.get("brand") or "",
                "address": s.get("address") or "", "state": s.get("state") or state,
                "latitude": round(lat, 6), "longitude": round(lon, 6),
                "prices": prices[code], "updated": updated.get(code, {})})

    if len(stations) < 1000:  # something's wrong upstream: keep the last good file
        sys.exit(f"Only {len(stations)} stations returned; not publishing")

    now = datetime.datetime.now(datetime.timezone.utc)
    result = {
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "attribution": "Fuel prices: FuelCheck, NSW Government (NSW, ACT and Tasmania)",
        "stations": stations,
    }
    os.makedirs(os.path.join(out_dir, "fuel"), exist_ok=True)
    with open(os.path.join(out_dir, "fuel", "east.json"), "w") as f:
        json.dump(result, f, separators=(",", ":"))
    with open(os.path.join(out_dir, "index.html"), "w") as f:
        f.write("<!doctype html><title>TrackMap fuel prices</title>"
                "<p>Fuel prices for the TrackMap app, relayed hourly from "
                "<a href='https://api.nsw.gov.au'>NSW FuelCheck</a> (NSW Government). "
                f"Last updated {result['generated']}.</p>")
    print(f"Wrote {len(stations)} stations at {result['generated']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "site")
