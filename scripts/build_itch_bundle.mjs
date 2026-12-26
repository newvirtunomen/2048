#!/usr/bin/env node
/**
 * 2048 Arena — itch.io / Static Web Game Portal Exporter
 * Produces a self-contained relative-path ZIP (2048-Arena-v14.1-itch-web.zip)
 * ready for drag-and-drop upload on itch.io (runs 100% client-side offline including Web Worker AI Lab!).
 */
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(__dirname, "..");
const STAGE_DIR = path.join(APP_DIR, "dist", "itch_stage");

function main() {
  const pkgVer = fs.readFileSync(path.join(APP_DIR, "server.py"), "utf8").match(/APP_VERSION\s*=\s*"([^"]+)"/)?.[1] || "v14.1";
  const outZip = path.join(APP_DIR, `2048-Arena-${pkgVer}-itch-web.zip`);

  fs.rmSync(STAGE_DIR, { recursive: true, force: true });
  fs.mkdirSync(path.join(STAGE_DIR, "css"), { recursive: true });
  fs.mkdirSync(path.join(STAGE_DIR, "js"), { recursive: true });

  for (const f of ["privacy.html", "terms.html", "LICENSE", "manifest.json", "icon.svg", "icon-192.png", "icon-512.png"]) {
    const src = path.join(APP_DIR, f);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(STAGE_DIR, f));
  }
  for (const f of fs.readdirSync(path.join(APP_DIR, "css"))) {
    if (f.endsWith(".css")) fs.copyFileSync(path.join(APP_DIR, "css", f), path.join(STAGE_DIR, "css", f));
  }
  for (const f of fs.readdirSync(path.join(APP_DIR, "js"))) {
    if (f.endsWith(".js")) {
      let jsTxt = fs.readFileSync(path.join(APP_DIR, "js", f), "utf8");
      if (f === "ai_worker.js") {
        jsTxt = jsTxt.replace(/importScripts\("\/js\/core\.js([^"]*)",\s*"\/js\/ai\.js([^"]*)"\)/, 'importScripts("./core.js$1", "./ai.js$2")');
      }
      fs.writeFileSync(path.join(STAGE_DIR, "js", f), jsTxt, "utf8");
    }
  }

  // Rewrite root-absolute static asset links in index.html to relative ./ paths for itch.io CDN subpaths
  let idx = fs.readFileSync(path.join(APP_DIR, "index.html"), "utf8");
  idx = idx
    .replace("<head>", "<head>\n  <script>window.__PLAY_STORE_BUILD__ = true;</script>")
    .replace(/href="\/css\//g, 'href="./css/')
    .replace(/src="\/js\//g, 'src="./js/')
    .replace(/href="\/icon/g, 'href="./icon')
    .replace(/href="\/manifest\.json"/g, 'href="./manifest.json"')
    .replace(/href="\/privacy"/g, 'href="./privacy.html"')
    .replace(/href="\/terms"/g, 'href="./terms.html"')
    .replace(/href="\/license"/g, 'href="./LICENSE"')
    .replace(/new Worker\("\/js\/ai_worker\.js/g, 'new Worker("./js/ai_worker.js');
  fs.writeFileSync(path.join(STAGE_DIR, "index.html"), idx, "utf8");

  // Zip via Python zipfile (portable, zero external zip binary needed)
  const py = `import zipfile, os, sys
stage, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    for root, _, files in os.walk(stage):
        for fn in sorted(files):
            full = os.path.join(root, fn)
            zf.write(full, os.path.relpath(full, stage).replace('\\\\', '/'))
print('Wrote', out, os.path.getsize(out), 'bytes')`;
  const r = spawnSync("python", ["-c", py, STAGE_DIR, outZip], { encoding: "utf8" });
  if (r.status !== 0) {
    console.error(r.stderr || r.stdout);
    process.exit(r.status || 1);
  }
  console.log("[itch-bundle]", r.stdout.trim());
  fs.rmSync(STAGE_DIR, { recursive: true, force: true });
}

main();
