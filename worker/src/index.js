// TrackMap fuel price relay, as a Cloudflare Worker.
//
// Hourly (cron): fetch NSW, ACT and Tasmanian prices from NSW FuelCheck, Victoria's from Servo
// Saver and South Australia's from its Fuel Pricing Information Scheme, and store them in KV, split into 4-degree cells so a request only touches the cells near the person.
// GET  /v1/fuel?lat=..&lon=..  prices within about 500 km; needs the app key header.
// POST /v1/hello {"new":bool}  counts one active user for this month (no ID kept), so we
//                              can report monthly active/new/returning users by region,
//                              as some state schemes (e.g. South Australia) require.
// GET  /v1/maps/index.json   the map files on offer (AUSTopo and street map, by state)
// GET  /v1/maps/<file>        a map file, with Range support so downloads can resume
// GET  /v1/tides?lat=..&lon=..&datum=LAT  high and low tides for one spot from WorldTides,
//                              for the one phone asking (Mobile plan: each answer is for one
//                              user, so nothing is cached here or shared). Needs the phone's
//                              X-TrackMap-Device id, used only to limit lookups per phone.
// /v1/admin/...               uploading map files in parts; needs ADMIN_KEY, not the app key
// Secrets: FUELCHECK_KEY, FUELCHECK_SECRET, APP_KEY, ADMIN_KEY, WORLDTIDES_KEY,
//          VIC_FUEL_KEY, SA_FUEL_TOKEN.
// Vars: TIDES_PER_DEVICE_DAY (default 30), TIDES_PER_MONTH (default 18000).
// Bindings: FUEL (KV), USAGE (D1), MAPS (R2).

import { PAGES } from "./pages.js";

const API = "https://api.onegov.nsw.gov.au";
const STATES = ["NSW", "TAS"];
const CELL = 4;            // degrees
const RADIUS_KM = 500;
const ATTRIBUTION = "Fuel prices: FuelCheck, NSW Government (NSW, ACT and Tasmania); Servo Saver, Service Victoria (Victoria, CC BY 4.0, published a day late); SA Fuel Pricing Information Scheme: Based on or contains data provided by the State of South Australia (Office of Consumer and Business Services 2021-2023). Copyright of the State of South Australia";
const VIC_API = "https://api.fuel.service.vic.gov.au/open-data/v1";
// Victoria's codes to FuelCheck's, which the app uses.
const VIC_CODES = { DSL: "DL", PDSL: "PDL" };
const SA_API = "https://fppdirectapi-prod.safuelpricinginformation.com.au";
const SA_AREA = "countryId=21&geoRegionLevel=3&geoRegionId=4";
// South Australia's fuel numbers and brand names to FuelCheck's, which the app uses.
const SA_CODES = { 2: "U91", 12: "E10", 5: "P95", 8: "P98", 3: "DL", 14: "PDL", 4: "LPG", 19: "E85" };
const SA_BRANDS = { "7 Eleven": "7-Eleven", "Puma Energy": "Puma" };

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(refresh(env));
    ctx.waitUntil(tidyTides(env));
  },

  async fetch(request, env) {
    const url = new URL(request.url);
    if (PAGES[url.pathname] && ["GET", "HEAD"].includes(request.method)) return webPage(url.pathname, env);
    if (url.pathname.startsWith("/v1/admin/")) return admin(request, url, env);
    if (request.headers.get("X-TrackMap-Key") !== env.APP_KEY || !env.APP_KEY) {
      return json({ error: "unauthorised" }, 401);
    }
    if (url.pathname === "/v1/fuel" && request.method === "GET") return fuel(url, env);
    if (url.pathname === "/v1/hello" && request.method === "POST") return hello(request, env);
    if (url.pathname === "/v1/tides" && request.method === "GET") return tides(request, url, env);
    if (url.pathname.startsWith("/v1/maps/") && ["GET", "HEAD"].includes(request.method)) return map(request, url, env);
    return json({ error: "not found" }, 404);
  },
};

// MARK: Public pages (privacy, terms, support), linked from the App Store

function webPage(path, env) {
  const mail = env.SUPPORT_EMAIL || "";
  const contact = /^[^@\s<>"]+@[^@\s<>"]+$/.test(mail) ? `<h2>Contact</h2><p><a href="mailto:${mail}">${mail}</a></p>` : "";
  return new Response(PAGES[path].replace("<!--CONTACT-->", contact),
    { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
}

// MARK: Prices for an area

async function fuel(url, env) {
  const lat = Number(url.searchParams.get("lat")), lon = Number(url.searchParams.get("lon"));
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
    return json({ error: "lat and lon needed" }, 400);
  }
  let meta = await env.FUEL.get("meta", { type: "json", cacheTtl: 300 });
  if (!meta) {  // first request after deploying, before the first hourly run
    await refresh(env);
    meta = await env.FUEL.get("meta", { type: "json" });
    if (!meta) return json({ error: "no prices yet" }, 503);
  }
  const dLat = RADIUS_KM / 111, dLon = RADIUS_KM / (111 * Math.max(0.2, Math.cos(lat * Math.PI / 180)));
  const wanted = meta.cells.filter(k => {
    const [, a, b] = k.split(":").map(Number);
    return a * CELL <= lat + dLat && (a + 1) * CELL >= lat - dLat &&
           b * CELL <= lon + dLon && (b + 1) * CELL >= lon - dLon;
  });
  // Cells are stored as JSON arrays of stations; join them without parsing.
  const parts = await Promise.all(wanted.map(k => env.FUEL.get(k, { cacheTtl: 300 })));
  const body = parts.filter(Boolean).map(p => p.slice(1, -1)).filter(p => p.length).join(",");
  return new Response(
    `{"generated":${JSON.stringify(meta.generated)},"confirmed":${JSON.stringify(meta.confirmed || {})},"attribution":${JSON.stringify(meta.attribution)},"stations":[${body}]}`,
    { headers: { "Content-Type": "application/json", "Cache-Control": "private, max-age=300" } });
}

// MARK: Map files

async function map(request, url, env) {
  const name = decodeURIComponent(url.pathname.slice("/v1/maps/".length));
  if (!/^[a-z0-9.-]+$/.test(name)) return json({ error: "not found" }, 404);
  if (request.method === "HEAD") {
    const head = await env.MAPS.head(name);
    if (!head) return json({ error: "not found" }, 404);
    return new Response(null, { headers: fileHeaders(head, head.size) });
  }
  const obj = await env.MAPS.get(name, { range: request.headers, onlyIf: request.headers });
  if (!obj) return json({ error: "not found" }, 404);
  if (!obj.body) return new Response(null, { status: 412 });
  const r = obj.range;
  if (r && request.headers.has("Range")) {
    const start = r.offset ?? (obj.size - r.suffix), length = r.length ?? (obj.size - start);
    const h = fileHeaders(obj, length);
    h.set("Content-Range", `bytes ${start}-${start + length - 1}/${obj.size}`);
    return new Response(obj.body, { status: 206, headers: h });
  }
  return new Response(obj.body, { headers: fileHeaders(obj, obj.size) });
}

function fileHeaders(obj, length) {
  const h = new Headers();
  obj.writeHttpMetadata(h);
  h.set("ETag", obj.httpEtag);
  h.set("Accept-Ranges", "bytes");
  h.set("Content-Length", String(length));
  h.set("Cache-Control", "private, no-store");
  return h;
}

// Uploads (from maps/upload_maps.py): files go up in parts of under 100 MB, the most a
// Worker accepts in one request.
async function admin(request, url, env) {
  if (!env.ADMIN_KEY || request.headers.get("X-Admin-Key") !== env.ADMIN_KEY) return json({ error: "unauthorised" }, 401);
  const key = url.searchParams.get("key") || "";
  if (!/^[a-z0-9.-]+$/.test(key)) return json({ error: "bad key" }, 400);
  const op = url.pathname.slice("/v1/admin/".length);
  if (op === "put" && request.method === "PUT") {          // small files (index.json)
    await env.MAPS.put(key, request.body, { httpMetadata: { contentType: request.headers.get("Content-Type") || "application/octet-stream" } });
    return json({ ok: true });
  }
  if (op === "create" && request.method === "POST") {
    const up = await env.MAPS.createMultipartUpload(key, { httpMetadata: { contentType: "application/x-sqlite3" } });
    return json({ uploadId: up.uploadId });
  }
  const up = env.MAPS.resumeMultipartUpload(key, url.searchParams.get("uploadId") || "");
  if (op === "part" && request.method === "PUT") {
    const part = await up.uploadPart(Number(url.searchParams.get("part")), request.body);
    return json(part);
  }
  if (op === "complete" && request.method === "POST") {
    const obj = await up.complete((await request.json()).parts);
    return json({ ok: true, size: obj.size, etag: obj.httpEtag });
  }
  if (op === "abort" && request.method === "POST") { await up.abort(); return json({ ok: true }); }
  if (op === "get" && request.method === "GET") {
    const obj = await env.MAPS.get(key);
    return obj ? new Response(obj.body, { headers: { "Content-Type": "application/json" } }) : json({ error: "not found" }, 404);
  }
  if (op === "list" && request.method === "GET") {
    const l = await env.MAPS.list();
    return json(l.objects.map(o => ({ key: o.key, size: o.size, uploaded: o.uploaded })));
  }
  return json({ error: "not found" }, 404);
}

// MARK: Usage counts

// Tides: passed straight through to WorldTides with TrackMap's key. Limits stop one phone,
// or a leaked app key, spending the month's credits. The device id is a random number the
// app makes once; only a one-way hash of it is stored, for the day, with a count.
// Stations whose WorldTides predictions are plainly wrong: checked on 30 December 2026 against
// WorldTides' own tide model and the neighbouring stations, North West Solitary Island ran
// about 40 minutes early, Noosa Head about 90 and Cape Sorell about 100. The model is used near
// them instead. (Elsewhere the stations are better than the model, above all in bays and gulfs.)
const BAD_TIDE_STATIONS = ["North West Solitary Island", "Noosa Head", "Cape Sorell (Off)"];

async function tides(request, url, env) {
  if (!env.WORLDTIDES_KEY) return json({ error: "Tides aren't set up on the server." }, 503);
  const lat = Number(url.searchParams.get("lat")), lon = Number(url.searchParams.get("lon"));
  if (!isFinite(lat) || !isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
    return json({ error: "lat and lon needed" }, 400);
  }
  const device = request.headers.get("X-TrackMap-Device") || "";
  if (!/^[A-Za-z0-9-]{16,64}$/.test(device)) return json({ error: "device id needed" }, 400);

  const now = new Date();
  const day = now.toISOString().slice(0, 10), month = day.slice(0, 7);
  const hash = await sha256(device + ":" + env.APP_KEY);
  const perDevice = Number(env.TIDES_PER_DEVICE_DAY || 30), perMonth = Number(env.TIDES_PER_MONTH || 18000);
  const used = await env.USAGE.prepare(
    "SELECT (SELECT COALESCE(SUM(n),0) FROM tide_use WHERE day = ?1 AND device = ?2) AS d, " +
    "(SELECT COALESCE(SUM(n),0) FROM tide_use WHERE day LIKE ?3) AS m").bind(day, hash, month + "%").first();
  if (used.d >= perDevice) return json({ error: "Today's tide lookups for this phone are used up. Try again tomorrow." }, 429);
  if (used.m >= perMonth) return json({ error: "BushPilot's tide lookups for this month are used up." }, 429);

  const q = new URL("https://www.worldtides.info/api/v3");
  q.search = "extremes";
  q.searchParams.set("lat", lat.toFixed(4));
  q.searchParams.set("lon", lon.toFixed(4));
  for (const k of ["start", "length", "datum", "stationDistance"]) {
    const v = url.searchParams.get(k);
    if (v && /^[A-Za-z0-9.-]{1,16}$/.test(v)) q.searchParams.set(k, v);
  }
  q.searchParams.set("key", env.WORLDTIDES_KEY);
  const ask = async () => {
    const r = await fetch(q, { headers: { "User-Agent": "TrackMap-relay/2.0" } });
    const body = await r.text();
    let data = {};
    try { data = JSON.parse(body) || {}; } catch {}
    return { status: r.status, body, station: data.station, credits: Number(data.callCount) || 0 };
  };
  let answer = await ask(), credits = answer.credits;
  if (BAD_TIDE_STATIONS.includes(answer.station)) {
    q.searchParams.set("stationDistance", "0");
    answer = await ask();
    credits += answer.credits;
  }
  await env.USAGE.prepare(
    "INSERT INTO tide_use (day, device, n, credits) VALUES (?1, ?2, 1, ?3) " +
    "ON CONFLICT (day, device) DO UPDATE SET n = n + 1, credits = credits + ?3").bind(day, hash, credits).run();
  return new Response(answer.body, { status: answer.status, headers: { "Content-Type": "application/json", "Cache-Control": "private, no-store" } });
}

// Per-phone tide counts are only needed on the day. After two days they are folded into one
// total per day (device ''), so the monthly limit still adds up but no phone's row remains.
async function tidyTides(env) {
  const before = new Date(Date.now() - 2 * 86400e3).toISOString().slice(0, 10);
  await env.USAGE.batch([
    env.USAGE.prepare("INSERT INTO tide_use (day, device, n, credits) " +
      "SELECT day, '', SUM(n), SUM(credits) FROM tide_use WHERE day < ?1 AND device <> '' GROUP BY day " +
      "ON CONFLICT (day, device) DO UPDATE SET n = n + excluded.n, credits = credits + excluded.credits").bind(before),
    env.USAGE.prepare("DELETE FROM tide_use WHERE day < ?1 AND device <> ''").bind(before),
  ]);
}

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].slice(0, 12).map(b => b.toString(16).padStart(2, "0")).join("");
}

async function hello(request, env) {
  let isNew = false;
  try { isNew = (await request.json()).new === true; } catch {}
  const cf = request.cf || {};
  const month = new Date().toISOString().slice(0, 7);
  // Region and city come from Cloudflare's reading of the IP address; the address itself
  // isn't stored, and nothing identifies the person or device.
  await env.USAGE.prepare(
    `INSERT INTO usage (month, kind, country, region, city, n) VALUES (?, ?, ?, ?, ?, 1)
     ON CONFLICT (month, kind, country, region, city) DO UPDATE SET n = n + 1`)
    .bind(month, isNew ? "new" : "returning", cf.country || "", cf.region || "", cf.city || "")
    .run();
  return json({ ok: true });
}

// MARK: Hourly fetch

// Each source is fetched on its own, so one being down doesn't hold up the others: its last
// good copy stays, with the time its prices were last confirmed ("confirmed" in the answer).
// The app shows only a station's place once that is more than 48 hours ago.
async function refresh(env) {
  const old = await env.FUEL.get("meta", { type: "json" });
  let nsw;
  try {
    nsw = { stations: await fuelCheck(env), fetched: Date.now() };
  } catch (e) {
    if (!old) throw e;
    console.log(`FuelCheck: ${e.message}; using the last good copy`);
    const cells = await Promise.all(old.cells.map(k => env.FUEL.get(k, { type: "json" })));
    nsw = { stations: cells.flat().filter(s => s && s.state !== "VIC" && s.state !== "SA"),
            fetched: Date.parse(old.confirmed?.fuelcheck || old.generated) };
  }
  const vic = await victoria(env), sa = await southAustralia(env);
  const stations = [...nsw.stations, ...vic.stations, ...sa.stations];
  const iso = t => new Date(t || 0).toISOString().replace(/\.\d+Z$/, "Z");
  const confirmed = {
    fuelcheck: iso(nsw.fetched), sa: iso(sa.fetched),
    vic: iso(vic.fetched && vic.fetched - 24 * 3600 * 1000),   // a day old when published
  };

  const cells = {};
  for (const s of stations) {
    const k = `cell:${Math.floor(s.latitude / CELL)}:${Math.floor(s.longitude / CELL)}`;
    (cells[k] ||= []).push(s);
  }
  // Only areas with a changed price are written: the free plan allows 1,000 writes a day, but
  // 100,000 reads. Sorted, because the sources don't always list stations in the same order.
  let written = 0;
  await Promise.all(Object.entries(cells).map(async ([k, list]) => {
    list.sort((a, b) => a.latitude - b.latitude || a.longitude - b.longitude || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    const text = JSON.stringify(list);
    if (await env.FUEL.get(k) === text) return;
    await env.FUEL.put(k, text);
    written++;
  }));
  for (const k of old?.cells || []) if (!cells[k]) await env.FUEL.delete(k);
  await env.FUEL.put("meta", JSON.stringify({
    generated: iso(Date.now()), confirmed,
    attribution: ATTRIBUTION, cells: Object.keys(cells), count: stations.length,
  }));
  console.log(`${stations.length} stations in ${Object.keys(cells).length} cells, ${written} changed`);
}

async function fuelCheck(env) {
  const token = await accessToken(env);
  const stations = [];
  for (const state of STATES) {
    const d = await get(`${API}/FuelPriceCheck/v2/fuel/prices?states=${state}`, {
      apikey: env.FUELCHECK_KEY, Authorization: "Bearer " + token,
      "Content-Type": "application/json; charset=utf-8",
      transactionid: crypto.randomUUID(), requesttimestamp: fuelCheckStamp(),
    });
    const prices = {}, updated = {};
    for (const p of d.prices || []) {
      if (!p.price || p.price <= 0) continue;
      const code = String(p.stationcode);
      (prices[code] ||= {})[p.fueltype] = p.price;
      if (p.lastupdated) (updated[code] ||= {})[p.fueltype] = p.lastupdated;
    }
    for (const s of d.stations || []) {
      const loc = s.location || {}, code = String(s.code);
      if (!loc.latitude || !loc.longitude || !prices[code]) continue;
      stations.push({
        name: s.name || "Service station", brand: s.brand || "", address: s.address || "",
        state: s.state || state, latitude: round6(loc.latitude), longitude: round6(loc.longitude),
        prices: prices[code], updated: updated[code] || {},
      });
    }
  }
  if (stations.length < 1000) throw new Error(`Only ${stations.length} stations; keeping the last good copy`);
  return stations;
}

// Victoria publishes prices a day late, so fetch at most every 3 hours and keep the last good
// copy if Servo Saver is down (it allows 10 requests a minute).
async function victoria(env) {
  const saved = await env.FUEL.get("vic", { type: "json" });
  const last = { stations: saved?.stations || [], fetched: saved?.fetched || 0 };
  if (!env.VIC_FUEL_KEY) return last;
  if (saved && saved.fetched > Date.now() - 3 * 3600 * 1000) return last;
  try {
    const headers = { "x-consumer-id": env.VIC_FUEL_KEY, "User-Agent": "TrackMap/1.0" };
    const brands = {};
    const b = await get(`${VIC_API}/fuel/reference-data/brands`, { ...headers, "x-transactionid": crypto.randomUUID() });
    for (const x of b.brands || []) brands[x.id] = x.name;
    const d = await get(`${VIC_API}/fuel/prices`, { ...headers, "x-transactionid": crypto.randomUUID() });
    const stations = [];
    for (const item of d.fuelPriceDetails || []) {
      const st = item.fuelStation || {}, loc = st.location || {};
      if (!loc.latitude || !loc.longitude) continue;
      const prices = {}, updated = {};
      for (const fp of item.fuelPrices || []) {
        if (!fp.isAvailable || !fp.price || fp.price <= 0) continue;
        const code = VIC_CODES[fp.fuelType] || fp.fuelType;
        prices[code] = fp.price;
        if (fp.updatedAt) updated[code] = melbourneStamp(fp.updatedAt);
      }
      if (!Object.keys(prices).length) continue;
      stations.push({
        name: st.name || "Service station", brand: brands[st.brandId] || "",
        address: vicAddress(st.address || ""), state: "VIC",
        latitude: round6(loc.latitude), longitude: round6(loc.longitude), prices, updated,
      });
    }
    if (stations.length < 500) throw new Error(`Only ${stations.length} Victorian stations`);
    await env.FUEL.put("vic", JSON.stringify({ fetched: Date.now(), stations }));
    return { stations, fetched: Date.now() };
  } catch (e) {
    console.log(`Victoria: ${e.message}; using the last good copy`);
    return last;
  }
}

// South Australian prices are live, so fetch them every hour; the list of stations is large
// and hardly changes, so once a day. If the scheme is down, keep the last good copy.
async function southAustralia(env) {
  if (!env.SA_FUEL_TOKEN) return { stations: [], fetched: 0 };   // no access, nothing shown: the State can end it
  const saved = await env.FUEL.get("sa", { type: "json" });
  try {
    const headers = { Authorization: `FPDAPI SubscriberToken=${env.SA_FUEL_TOKEN}`, "Content-Type": "application/json" };
    let list = await env.FUEL.get("sa-sites", { type: "json" });
    if (!list || list.fetched < Date.now() - 24 * 3600 * 1000) {
      try {
        list = { fetched: Date.now(), sites: await saSites(headers) };
        await env.FUEL.put("sa-sites", JSON.stringify(list));
      } catch (e) {
        if (!list) throw e;
        console.log(`South Australia's stations: ${e.message}; using the last good list`);
      }
    }
    const d = await get(`${SA_API}/Price/GetSitesPrices?${SA_AREA}`, headers);
    const prices = {}, updated = {};
    for (const p of d.SitePrices || []) {
      const code = SA_CODES[p.FuelId];
      // Tenths of a cent. 9999 means none to sell; petrol or diesel at 99.9 cents or less, or
      // LPG under 50, is a placeholder or a slip, and would show as the cheapest around.
      if (!code || !(p.Price >= (code === "LPG" ? 500 : 1000) && p.Price < 9000)) continue;
      (prices[p.SiteId] ||= {})[code] = p.Price / 10;
      if (p.TransactionDateUtc) (updated[p.SiteId] ||= {})[code] = melbourneStamp(p.TransactionDateUtc + "Z");
    }
    const stations = [];
    for (const [id, s] of Object.entries(list.sites)) {
      // The app keeps "Members only" stations out of the cheapest, as FuelCheck and Victoria name them.
      const name = s.brand === "Costco" && !/members only/i.test(s.name) ? `${s.name} (Members only)` : s.name;
      if (prices[id]) stations.push({ ...s, name, state: "SA", prices: prices[id], updated: updated[id] || {} });
    }
    if (stations.length < 300) throw new Error(`only ${stations.length} stations`);
    await env.FUEL.put("sa", JSON.stringify({ fetched: Date.now(), stations }));
    return { stations, fetched: Date.now() };
  } catch (e) {
    console.log(`South Australia: ${e.message}; using the last good copy`);
    return { stations: saved?.stations || [], fetched: saved?.fetched || 0 };
  }
}

async function saSites(headers) {
  const [b, r, d] = await Promise.all([
    get(`${SA_API}/Subscriber/GetCountryBrands?countryId=21`, headers),
    get(`${SA_API}/Subscriber/GetCountryGeographicRegions?countryId=21`, headers),
    get(`${SA_API}/Subscriber/GetFullSiteDetails?${SA_AREA}`, headers),
  ]);
  const brands = {}, suburbs = {}, sites = {};
  for (const x of b.Brands || []) brands[x.BrandId] = SA_BRANDS[x.Name] || x.Name;
  for (const x of r.GeographicRegions || []) if (x.GeoRegionLevel === 1) suburbs[x.GeoRegionId] = x.Name;
  for (const s of d.S || []) {
    if (!s.Lat || !s.Lng) continue;
    const suburb = suburbs[s.G1];
    sites[s.S] = {
      name: (s.N || "Service station").trim(), brand: brands[s.B] || "",
      address: suburb ? `${(s.A || "").trim()}, ${suburb.toUpperCase()} SA ${s.P || ""}`.trim() : (s.A || "").trim(),
      latitude: round6(s.Lat), longitude: round6(s.Lng),
    };
  }
  if (Object.keys(sites).length < 300) throw new Error(`only ${Object.keys(sites).length} stations listed`);
  return sites;
}

// "102 Sydney Street, Kilmore, 3764" → "102 Sydney Street, KILMORE VIC 3764" (FuelCheck's style).
function vicAddress(a) {
  const m = a.match(/^(.*?),\s*([^,]*[A-Za-z][^,]*?),?\s*(\d{4})$/);
  return m ? `${m[1]}, ${m[2].trim().toUpperCase()} VIC ${m[3]}` : a;
}

// ISO time → "dd/MM/yyyy HH:mm:ss" in Melbourne (and Sydney) time, like FuelCheck's.
function melbourneStamp(iso) {
  const f = new Intl.DateTimeFormat("en-GB", { timeZone: "Australia/Melbourne", year: "numeric", month: "2-digit",
    day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  const p = Object.fromEntries(f.formatToParts(new Date(iso)).map(x => [x.type, x.value]));
  return `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}:${p.second}`;
}

// FuelCheck tokens last about 12 hours; keep one in KV so each run makes 2 calls, not 3
// (the API allows 2,500 a month).
async function accessToken(env) {
  const saved = await env.FUEL.get("token", { type: "json" });
  if (saved && saved.expires > Date.now() + 10 * 60 * 1000) return saved.value;
  const basic = btoa(`${env.FUELCHECK_KEY}:${env.FUELCHECK_SECRET}`);
  const d = await get(`${API}/oauth/client_credential/accesstoken?grant_type=client_credentials`,
                      { Authorization: "Basic " + basic });
  const life = Number(d.expires_in) || 3600;
  await env.FUEL.put("token", JSON.stringify({ value: d.access_token, expires: Date.now() + life * 1000 }));
  return d.access_token;
}

async function get(url, headers) {
  const r = await fetch(url, { headers: { "User-Agent": "TrackMap-fuel-relay/2.0", ...headers } });
  if (!r.ok) throw new Error(`${url.split("?")[0]} said ${r.status}`);
  return r.json();
}

function fuelCheckStamp() {
  const d = new Date(), p = n => String(n).padStart(2, "0");
  const h = d.getUTCHours() % 12 || 12;
  return `${p(d.getUTCDate())}/${p(d.getUTCMonth() + 1)}/${d.getUTCFullYear()} ` +
         `${p(h)}:${p(d.getUTCMinutes())}:${p(d.getUTCSeconds())} ${d.getUTCHours() < 12 ? "AM" : "PM"}`;
}

const round6 = x => Math.round(x * 1e6) / 1e6;
const json = (o, status = 200) =>
  new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json" } });
