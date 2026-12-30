// Serves the pages in public/. www and http go to https://bushpilot.app.
const HEADERS = {
  "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  "Strict-Transport-Security": "max-age=31536000",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
};
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // Only Cloudflare sends cf-visitor, so the local preview is left alone.
    const insecure = (request.headers.get("cf-visitor") || "").includes('"http"');
    if (url.hostname === "www.bushpilot.app" || insecure) {
      url.protocol = "https:";
      url.hostname = "bushpilot.app";
      return Response.redirect(url.toString(), 301);
    }
    const r = await env.ASSETS.fetch(request);
    const out = new Response(r.body, r);
    for (const [k, v] of Object.entries(HEADERS)) out.headers.set(k, v);
    return out;
  },
};
