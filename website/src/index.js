// Serves the pages in public/. www goes to the plain address.
const HEADERS = {
  "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  "Strict-Transport-Security": "max-age=31536000",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
};
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.bushpilot.app") {
      url.hostname = "bushpilot.app";
      return Response.redirect(url.toString(), 301);
    }
    const r = await env.ASSETS.fetch(request);
    const out = new Response(r.body, r);
    for (const [k, v] of Object.entries(HEADERS)) out.headers.set(k, v);
    return out;
  },
};
