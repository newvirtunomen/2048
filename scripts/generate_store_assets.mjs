#!/usr/bin/env node
/**
 * 2048 Arena — Automated Google Play Store Graphic & Screenshot Generator
 * Renders:
 *   1. store_assets/feature-graphic-1024x500.png (exact Google Play Feature Graphic)
 *   2. store_assets/phone-1-home-1080x1920.png (live 5-module Home Lobby)
 *   3. store_assets/phone-2-gameplay-1080x1920.png (live Classic gameplay + strategy hint)
 *   4. store_assets/phone-3-ailab-1080x1920.png (live Web Worker AI Lab SVG comparison chart)
 *   5. store_assets/phone-4-colorblind-1080x1920.png (live Okabe-Ito Colorblind mode)
 *   6. store_assets/phone-5-creative18-1080x1920.png (live Creative 18 Modes hub)
 */
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(__dirname, "..");
const OUT_DIR = path.join(APP_DIR, "store_assets");
const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const PORT = 18261;
const CDP_PORT = 19251;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const FEATURE_HTML = `<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1024px; height: 500px; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
    background:
      radial-gradient(circle at 82% 20%, rgba(226, 171, 39, 0.22), transparent 46%),
      radial-gradient(circle at 14% 88%, rgba(223, 89, 51, 0.16), transparent 44%),
      linear-gradient(135deg, #161412 0%, #221e1a 52%, #181614 100%);
    color: #f6f2ea;
    display: flex; align-items: center; justify-content: space-between;
    padding: 44px 58px;
    position: relative;
  }
  body::before {
    content: "";
    position: absolute; inset: 0;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'%3E%3Cpath d='M48 0H0v48' fill='none' stroke='%23e2ab27' stroke-opacity='0.07' stroke-width='1'/%3E%3C/svg%3E");
    pointer-events: none;
  }
  .left { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 18px; max-width: 540px; }
  .brand-row { display: flex; align-items: center; gap: 18px; }
  .logo {
    position: relative;
    width: 82px; height: 82px; border-radius: 20px;
    background: linear-gradient(145deg, #25211d, #12100e);
    border: 2px solid rgba(226, 171, 39, 0.65);
    padding: 7px;
    display: grid; grid-template-columns: 1fr 1fr; gap: 5px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.48);
  }
  .logo::after {
    content: ""; position: absolute; left: 50%; top: 50%;
    width: 11px; height: 11px; transform: translate(-50%,-50%) rotate(45deg);
    background: #f3c95b; border: 2px solid #161412; border-radius: 2px;
  }
  .logo span {
    border-radius: 7px; display: flex; align-items: center; justify-content: center;
    font-weight: 900; font-size: 21px; box-shadow: inset 0 -2px 0 rgba(0,0,0,0.22);
  }
  .logo span:nth-child(1) { background: #f3ede2; color: #2b2520; }
  .logo span:nth-child(2) { background: #47413a; color: #f5efe4; }
  .logo span:nth-child(3) { background: #df5933; color: #ffffff; }
  .logo span:nth-child(4) { background: #e5b32e; color: #181512; }
  h1 { font-size: 56px; font-weight: 900; letter-spacing: -0.025em; line-height: 1.05; }
  .ver { display: inline-block; margin-left: 8px; padding: 3px 10px; border-radius: 999px; font-size: 14px; font-weight: 800; background: rgba(226,171,39,0.2); border: 1px solid rgba(226,171,39,0.55); color: #f7d364; vertical-align: middle; }
  .sub { font-size: 20px; color: #dfd7cb; line-height: 1.42; font-weight: 500; }
  .pills { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 4px; }
  .pill {
    padding: 7px 14px; border-radius: 999px; font-size: 13.5px; font-weight: 700;
    background: rgba(246, 242, 234, 0.08); border: 1px solid rgba(226, 171, 39, 0.34); color: #f8e5b0;
  }
  .board {
    position: relative; z-index: 1;
    width: 348px; height: 348px; border-radius: 22px;
    background: #28231e; border: 2px solid rgba(226, 171, 39, 0.36);
    padding: 14px;
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 11px;
    box-shadow: 0 24px 56px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.08);
    transform: rotate(-2deg);
  }
  .cell {
    border-radius: 10px; display: flex; align-items: center; justify-content: center;
    font-weight: 900; font-size: 25px;
    box-shadow: inset 0 -4px 0 rgba(0,0,0,0.26), inset 0 0 0 1px rgba(255,255,255,0.16);
  }
  .c16384 { background: linear-gradient(140deg, #1b435c, #0f2538); color: #ffffff; font-size: 18px; box-shadow: inset 0 0 0 1.8px #7dd3fc, 0 0 18px rgba(56,189,248,0.45); }
  .c4096 { background: linear-gradient(145deg, #342d26, #1d1916); color: #f8d36a; font-size: 21px; box-shadow: inset 0 0 0 1.6px rgba(248,211,106,0.5); }
  .c2048 { background: linear-gradient(135deg, #f7d364, #c9860d); color: #181512; font-size: 21px; box-shadow: 0 0 20px rgba(226,171,39,0.55); }
  .c1024 { background: #d49617; color: #fff; font-size: 21px; }
  .c512 { background: #dfa829; color: #fff; }
  .c256 { background: #e4b83f; color: #fff; }
  .c128 { background: #e7c258; color: #fff; }
  .c64 { background: #df4d2e; color: #fff; }
  .c32 { background: #ee6c4d; color: #fff; }
  .c16 { background: #f28c55; color: #fff; }
  .c8 { background: #f0ab6e; color: #fff; }
  .c4 { background: #eadcc4; color: #463d34; }
  .c2 { background: #f1e9dd; color: #4a423a; }
  .c0 { background: rgba(246,242,234,0.06); box-shadow: none; }
</style></head><body>
  <div class="left">
    <div class="brand-row">
      <div class="logo"><span>2</span><span>0</span><span>4</span><span>8</span></div>
      <div>
        <h1>2048 Arena</h1>
      </div>
    </div>
    <p class="sub">Modern Geometric 2048 · 18 Creative Modes · 24 Roguelike Relics · 1v1 Elo &amp; AI Lab</p>
    <div class="pills">
      <span class="pill">100% Free · Zero Ads</span>
      <span class="pill">Procedural 16384+ Art</span>
      <span class="pill">Offline Ready</span>
      <span class="pill">6 Languages</span>
    </div>
  </div>
  <div class="board">
    <div class="cell c16384">16384</div><div class="cell c4096">4096</div><div class="cell c2048">2048</div><div class="cell c1024">1024</div>
    <div class="cell c64">64</div><div class="cell c128">128</div><div class="cell c256">256</div><div class="cell c512">512</div>
    <div class="cell c32">32</div><div class="cell c16">16</div><div class="cell c8">8</div><div class="cell c4">4</div>
    <div class="cell c2">2</div><div class="cell c2">2</div><div class="cell c0"></div><div class="cell c0"></div>
  </div>
</body></html>`;

async function waitUrl(url, tries = 45) {
  for (let i = 0; i < tries; i++) {
    try { const r = await fetch(url); if (r.ok) return await r.text(); } catch {}
    await sleep(150);
  }
  throw new Error("Timed out waiting for " + url);
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "store2048-"));
  const profDir = path.join(tmpDir, "prof");
  fs.mkdirSync(profDir, { recursive: true });

  const srv = spawn("python", ["server.py", String(PORT), "127.0.0.1"], {
    cwd: APP_DIR,
    env: { ...process.env, GAME2048_DB_PATH: path.join(tmpDir, "store.db"), APP_ENV: "dev" },
    stdio: ["ignore", "pipe", "pipe"]
  });
  let chrome = null;
  try {
    await waitUrl(`http://127.0.0.1:${PORT}/api/health`);
    chrome = spawn(CHROME, [
      "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
      `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${profDir}`,
      "--no-first-run", "--no-default-browser-check", "about:blank"
    ], { stdio: ["ignore", "pipe", "pipe"] });

    const targets = JSON.parse(await waitUrl(`http://127.0.0.1:${CDP_PORT}/json/list`));
    const page = targets.find((t) => t.type === "page") || targets[0];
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
    const evalJs = async (expression) => {
      const res = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
      if (res.exceptionDetails) throw new Error(res.exceptionDetails.text);
      return res.result?.value;
    };
    const snap = async (filename) => {
      const { data } = await cdp("Page.captureScreenshot", { format: "png" });
      const outPath = path.join(OUT_DIR, filename);
      fs.writeFileSync(outPath, Buffer.from(data, "base64"));
      console.log(`[store] Saved ${filename} (${fs.statSync(outPath).size} bytes)`);
    };

    await cdp("Page.enable");
    await cdp("Runtime.enable");

    // 1. Render 1024x500 Feature Graphic
    await cdp("Emulation.setDeviceMetricsOverride", { width: 1024, height: 500, deviceScaleFactor: 1, mobile: false });
    await cdp("Page.setDocumentContent", { frameId: page.id, html: FEATURE_HTML });
    await sleep(200);
    await snap("feature-graphic-1024x500.png");

    // 2. Render 5 real 1080x1920 Phone Store Screenshots (405x720 @ 2.667x DPR -> exact 1080x1920 modern smartphone layout!)
    await cdp("Emulation.setDeviceMetricsOverride", { width: 405, height: 720, deviceScaleFactor: 2.6666667, mobile: true });
    await cdp("Page.navigate", { url: `http://127.0.0.1:${PORT}/` });
    await sleep(900);
    // Switch to EN for international Play Store screenshots
    await evalJs(`(() => {
      const sel = document.getElementById('langToggleBtn');
      if (sel) { sel.value = 'en'; sel.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`);
    await sleep(180);
    await snap("phone-1-home-1080x1920.png");

    // 3. Creative 18 Modes Hub
    await evalJs(`document.getElementById('startArcadeBtn').click()`);
    await sleep(200);
    await snap("phone-5-creative18-1080x1920.png");
    await evalJs(`document.querySelector('#arcadeHubModal .modal-close')?.click()`);
    await sleep(100);

    // 4. Classic Gameplay with realistic mid-game tiles & Strategy Hint Bar
    await evalJs(`(async () => {
      const snapObj = {
        version: 1, savedAt: Date.now(), boardSize: 4, spawn4Prob: 0.1, gameMode: 'normal',
        score: 18420, maxTile: 1024, moves: 284, mergeMoves: 162, dirCounts: [40, 80, 120, 44],
        obstacleCount: 0, puzzleGoal: 0, assistEnabledForRun: true,
        matrix: [[1024, 512, 256, 64], [16, 32, 64, 128], [8, 4, 2, 0], [2, 0, 0, 0]]
      };
      localStorage.setItem('game2048_save_slots_v1', JSON.stringify([snapObj, null, null]));
      window.__switchHomeModule('me');
      document.getElementById('homeSaveBtn').click();
      await new Promise(r => setTimeout(r, 80));
      document.querySelector('#saveModal [data-slot-load="0"]')?.click();
      await new Promise(r => setTimeout(r, 120));
      document.getElementById('hintBtn')?.click();
      const mb = document.getElementById('milestoneBanner');
      if (mb) mb.classList.remove('show');
    })()`);
    await sleep(250);
    await snap("phone-2-gameplay-1080x1920.png");

    // 5. Okabe-Ito Colorblind Accessibility Mode
    await evalJs(`(() => {
      const cb = document.getElementById('cbModeToggle');
      if (cb) { cb.checked = true; cb.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`);
    await sleep(180);
    await snap("phone-4-colorblind-1080x1920.png");
    await evalJs(`(() => {
      const cb = document.getElementById('cbModeToggle');
      if (cb) { cb.checked = false; cb.dispatchEvent(new Event('change', { bubbles: true })); }
      document.getElementById('backHomeBtn').click();
    })()`);
    await sleep(150);

    // 6. Web Worker AI Lab with live SVG Benchmark Chart
    await evalJs(`(async () => {
      window.__switchHomeModule('lab');
      document.getElementById('modOpenLabArenaBtn').click();
      await new Promise(r => setTimeout(r, 60));
      document.getElementById('arenaChkExpectimax').checked = true;
      document.getElementById('arenaChkMcts').checked = false;
      document.getElementById('arenaChkGreedy').checked = true;
      document.getElementById('arenaChkRandom').checked = true;
      document.getElementById('arenaRunsSelect').value = '2';
      document.getElementById('arenaStartBtn').click();
      for (let i = 0; i < 120; i++) {
        if (!document.getElementById('arenaStartBtn').disabled) break;
        await new Promise(r => setTimeout(r, 100));
      }
    })()`);
    await sleep(250);
    await snap("phone-3-ailab-1080x1920.png");

    ws.close();
    console.log("[store] ALL 6 Google Play graphics generated cleanly in", OUT_DIR);
  } finally {
    try { if (chrome) chrome.kill(); } catch {}
    try { srv.kill(); } catch {}
    await sleep(250);
    try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
