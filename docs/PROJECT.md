# Meridian • playable workshop

Open gate.blend in Blender for the editable scene. The GLB uses metres and Y up. The timeline and browser interaction live in web/app.ts. The scene is a small architectural test specimen. Its artistic review is pending.

With Node 22.18 or newer and npm available, use these commands at the extracted root. The first downloads locked dependencies unless already cached.

```powershell
npm.cmd ci --ignore-scripts --no-audit --no-fund
npm.cmd run build
node web/viewer.cjs
```

Open the printed loopback address. Walk with WASD, trigger the beacon near the arch with E, pause and resume with P, reset with R. Use Ctrl+C to stop the server. For a prefetched npm cache add --offline to ci. Review metrics.json, browser.json, validation.json and the PNG passes. Rebuild via Studio3D 1.0.0 with init --config pointing to input.json. Never enable script execution for an unfamiliar blend file.
