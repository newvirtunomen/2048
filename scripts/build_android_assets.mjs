import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(__dirname, "..");
const DIST_DIR = path.join(APP_DIR, "dist");
const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function renderSvgToPngs(svgText, targets) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "icon2048-"));
  const profileDir = path.join(tmpDir, "prof");
  fs.mkdirSync(profileDir, { recursive: true });
  const cdpPort = 19241;
  const chrome = spawn(CHROME, [
    "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
    `--remote-debugging-port=${cdpPort}`, `--user-data-dir=${profileDir}`,
    "--no-first-run", "--no-default-browser-check", "about:blank"
  ], { stdio: ["ignore", "pipe", "pipe"] });

  try {
    let targetsJson = null;
    for (let i = 0; i < 40; i++) {
      try {
        const r = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
        if (r.ok) { targetsJson = await r.json(); break; }
      } catch {}
      await sleep(150);
    }
    if (!targetsJson || !targetsJson.length) throw new Error("Chrome CDP not ready");
    const page = targetsJson.find((t) => t.type === "page") || targetsJson[0];
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    let seq = 1;
    const pending = new Map();
    ws.onmessage = (ev) => {
      const m = JSON.parse(String(ev.data));
      if (m.id && pending.has(m.id)) {
        const { resolve, reject } = pending.get(m.id);
        pending.delete(m.id);
        if (m.error) reject(new Error(m.error.message));
        else resolve(m.result);
      }
    };
    const cdp = (method, params = {}) => new Promise((resolve, reject) => {
      const id = seq++;
      pending.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });

    await cdp("Runtime.enable");
    const dataUrl = "data:image/svg+xml;base64," + Buffer.from(svgText, "utf8").toString("base64");
    for (const { size, outPaths, square } of targets) {
      const res = await cdp("Runtime.evaluate", {
        awaitPromise: true,
        returnByValue: true,
        expression: `(async () => {
          const img = new Image();
          await new Promise((resolve, reject) => { img.onload = resolve; img.onerror = reject; img.src = ${JSON.stringify(dataUrl)}; });
          const c = document.createElement('canvas');
          c.width = ${size}; c.height = ${size};
          const ctx = c.getContext('2d');
          ${square ? `ctx.fillStyle = '#181614'; ctx.fillRect(0, 0, ${size}, ${size});` : ""}
          ctx.drawImage(img, 0, 0, ${size}, ${size});
          return c.toDataURL('image/png').split(',')[1];
        })()`
      });
      if (res.exceptionDetails) throw new Error(res.exceptionDetails.text);
      const buf = Buffer.from(res.result.value, "base64");
      for (const p of outPaths) {
        fs.mkdirSync(path.dirname(p), { recursive: true });
        fs.writeFileSync(p, buf);
      }
    }
    ws.close();
  } finally {
    try { chrome.kill(); } catch {}
    await sleep(250);
    try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {}
  }
}

async function main() {
  const svgText = fs.readFileSync(path.join(APP_DIR, "icon.svg"), "utf8");
  const androidRes = path.join(APP_DIR, "android", "app", "src", "main", "res");
  const targets = [
    { size: 192, outPaths: [path.join(APP_DIR, "icon-192.png")], square: false },
    { size: 512, outPaths: [path.join(APP_DIR, "icon-512.png")], square: false }
  ];
  if (fs.existsSync(androidRes)) {
    const densities = [
      ["mipmap-mdpi", 48, 108],
      ["mipmap-hdpi", 72, 162],
      ["mipmap-xhdpi", 96, 216],
      ["mipmap-xxhdpi", 144, 324],
      ["mipmap-xxxhdpi", 192, 432]
    ];
    for (const [dir, sz, fgSz] of densities) {
      const base = path.join(androidRes, dir);
      targets.push({ size: sz, outPaths: [path.join(base, "ic_launcher.png"), path.join(base, "ic_launcher_round.png")], square: false });
      targets.push({ size: fgSz, outPaths: [path.join(base, "ic_launcher_foreground.png")], square: true });
    }
  }
  await renderSvgToPngs(svgText, targets);
  console.log(`[OK] Rendered ${targets.length} PNG icon sets from icon.svg`);

  // Prepare clean static web bundle in dist/ for Capacitor Android (zero .py/.db/.env!)
  const flavorArg = process.argv.find((a) => a.startsWith("--flavor="));
  const flavor = flavorArg ? flavorArg.split("=")[1].trim() : "direct";
  fs.rmSync(DIST_DIR, { recursive: true, force: true });
  fs.mkdirSync(path.join(DIST_DIR, "js"), { recursive: true });
  fs.mkdirSync(path.join(DIST_DIR, "css"), { recursive: true });
  const baseFiles = ["index.html", "privacy.html", "terms.html", "LICENSE", "manifest.json", "icon.svg", "icon-192.png", "icon-512.png"];
  if (flavor !== "playStore") baseFiles.push("wechat-tip.jpg");
  for (const f of baseFiles) {
    const src = path.join(APP_DIR, f);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(DIST_DIR, f));
  }
  if (flavor === "playStore") {
    const idxDist = path.join(DIST_DIR, "index.html");
    const rawIdx = fs.readFileSync(idxDist, "utf8");
    const flagged = rawIdx.replace("<head>", "<head>\n  <script>window.__PLAY_STORE_BUILD__ = true;</script>");
    fs.writeFileSync(idxDist, flagged, "utf8");
  }
  if (fs.existsSync(path.join(APP_DIR, "css"))) {
    for (const f of fs.readdirSync(path.join(APP_DIR, "css"))) {
      if (f.endsWith(".css")) fs.copyFileSync(path.join(APP_DIR, "css", f), path.join(DIST_DIR, "css", f));
    }
  }
  for (const f of fs.readdirSync(path.join(APP_DIR, "js"))) {
    if (f.endsWith(".js")) {
      fs.copyFileSync(path.join(APP_DIR, "js", f), path.join(DIST_DIR, "js", f));
    }
  }
  console.log(`[OK] Prepared clean Capacitor webDir (${flavor}) in ${DIST_DIR}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
