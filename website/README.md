# BushPilot website (bushpilot.app)

`python3 build.py ~/Developer/TrackMap/TrackMap` writes the pages into `public/`. Terms and privacy come from the app's own text files, so rebuild after changing those. Needs `rsvg-convert`.

Put online with `npx wrangler deploy --config ../website/wrangler.toml` from `worker/`, once bushpilot.app is active in Cloudflare.
