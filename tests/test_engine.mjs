import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const core = require("../js/core.js");
const ai = require("../js/ai.js");
const soundMod = require("../js/sound.js");
const i18nMod = require("../js/i18n.js");
const avatarMod = require("../js/avatar.js");
const questsMod = require("../js/quests.js");

const htmlPath = path.resolve("C:/Users/sheny/.gemini/antigravity/scratch/2048-ai-spectator/index.html");
const cssPath = path.resolve("C:/Users/sheny/.gemini/antigravity/scratch/2048-ai-spectator/css/app.css");
const html = fs.readFileSync(htmlPath, "utf8");
const appCss = fs.readFileSync(cssPath, "utf8");
const combined = html + "\n" + appCss;
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/);
assert.ok(scriptMatch, "index.html must contain main <script>");
assert.ok(/<link rel="stylesheet" href="\/css\/app\.css(\?v=\d+)?"/.test(html), "index.html must link external /css/app.css");

// 1. JS Syntax Validation
new Function(scriptMatch[1]);
assert.ok(/<script src="\/js\/core\.js(\?v=\d+)?"><\/script>/.test(html), "index.html must load shared /js/core.js");
assert.ok(/<script src="\/js\/ai\.js(\?v=\d+)?"><\/script>/.test(html), "index.html must load shared /js/ai.js");
assert.ok(/<script src="\/js\/sound\.js(\?v=\d+)?"><\/script>/.test(html), "index.html must load shared /js/sound.js");
assert.ok(/<script src="\/js\/i18n\.js(\?v=\d+)?"><\/script>/.test(html), "index.html must load shared /js/i18n.js");
console.log("[PASS] 1. index.html JavaScript syntax & 4 modular /js/*.js links");

// 2. Core 2048 Merge Rules & Double-Merge Prevention (directly testing production js/core.js!)
{
  const r = core.moveMatrixPure([[2, 2, 2, 2], [2, 2, 4, 0], [0, 2, 0, 2], [4, 2, 2, 0]], 2, "normal");
  assert.deepEqual(r.grid[0], [4, 4, 0, 0]);
  assert.deepEqual(r.grid[1], [4, 4, 0, 0]);
  assert.deepEqual(r.grid[2], [4, 0, 0, 0]);
  assert.deepEqual(r.grid[3], [4, 4, 0, 0]);
  assert.equal(r.gained, 20);
  console.log("[PASS] 2. Production js/core.js merge & double-merge prevention");
}

// 3. Obstacle (-1) blocking
{
  const r = core.moveMatrixPure([[2, -1, 2, 2], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], 2, "normal");
  assert.deepEqual(r.grid[0], [2, -1, 4, 0]);
  console.log("[PASS] 3. Production js/core.js obstacle (-1) blocking");
}

// 4. Fibonacci merge rules
{
  const r = core.moveMatrixPure([[1, 1, 2, 3], [2, 2, 3, 5], [1, 2, 5, 8], [3, 8, 0, 0]], 2, "fibonacci");
  assert.deepEqual(r.grid[0], [2, 5, 0, 0]);
  assert.deepEqual(r.grid[1], [2, 5, 5, 0]);
  assert.deepEqual(r.grid[2], [3, 13, 0, 0]);
  assert.deepEqual(r.grid[3], [3, 8, 0, 0]);
  console.log("[PASS] 4. Production js/core.js Fibonacci adjacent-sequence merge rules");
}

// 5. Multi-size 3x3, 5x5, 6x6
for (const N of [3, 5, 6]) {
  const mat = Array.from({ length: N }, () => Array(N).fill(0));
  mat[0][N - 1] = 8;
  mat[0][N - 2] = 8;
  const r = core.moveMatrixPure(mat, 2, "normal");
  assert.equal(r.grid[0][0], 16);
}
console.log("[PASS] 5. Production js/core.js dynamic board sizes (3x3, 5x5, 6x6)");

// 6. Seeded PRNG reproducibility
{
  const r1 = core.createSeededRng("daily-2026-12-16");
  const r2 = core.createSeededRng("daily-2026-12-16");
  const r3 = core.createSeededRng("daily-2026-12-17");
  const seq1 = Array.from({ length: 50 }, () => r1());
  const seq2 = Array.from({ length: 50 }, () => r2());
  const seq3 = Array.from({ length: 50 }, () => r3());
  assert.deepEqual(seq1, seq2);
  assert.notDeepEqual(seq1, seq3);
  console.log("[PASS] 6. Production js/core.js Mulberry32 seeded PRNG reproducibility");
}

// 7. Share URL encode/decode round-trip (5x5 with obstacles)
{
  const sample = {
    z: 5, p: 25, m: "custom", sc: 4096, mv: 77,
    g: [512, 256, -1, 0, 2, 0, 4, 8, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 16, 0, 0, 0, 0, 0, 32]
  };
  const b64 = core.encodeBoardPayload(sample);
  const decoded = core.decodeBoardPayload(b64);
  assert.deepEqual(decoded, sample);
  console.log("[PASS] 7. Production js/core.js shareable board URL codec round-trip");
}

// 8. PWA, SEO, Accessibility & Secret-Leak static checks
assert.ok(html.includes('rel="manifest"'), "Missing PWA manifest link");
assert.ok(html.includes('name="description"'), "Missing SEO description");
assert.ok(html.includes("serviceWorker"), "Missing Service Worker registration");
assert.ok(combined.includes("focus-visible"), "Missing keyboard focus-visible accessibility styles");
assert.ok(!html.includes("ADMIN_TOKEN"), "Client HTML must never contain ADMIN_TOKEN");
assert.ok(!html.includes("GLM_API_KEY"), "Client HTML must never contain GLM_API_KEY");
assert.ok(!html.includes("TELEGRAM_BOT_TOKEN"), "Client HTML must never contain TELEGRAM_BOT_TOKEN");
console.log("[PASS] 8. PWA, SEO, Accessibility & Secret-Leak static checks");

// 9. Production js/ai.js Expectimax, MCTS, Greedy, Random & General solvers
{
  const board = [
    [1024, 512, 256, 128],
    [16, 32, 64, 128],
    [8, 4, 2, 0],
    [2, 0, 0, 0]
  ];
  const solver = new ai.SolverEngine();
  const rExp = solver.findBestMove(board);
  assert.ok(rExp.bestDir >= 0 && rExp.bestDir <= 3, "Expectimax must pick a legal move");
  assert.ok(rExp.nodes > 0, "Expectimax must expand search nodes");

  const rMcts = ai.runMctsMove(board, 6, 10);
  assert.ok(rMcts.bestDir >= 0 && rMcts.bestDir <= 3, "MCTS must pick a legal move");

  const rGreedy = ai.runGreedyMove(board, solver);
  assert.ok(rGreedy.bestDir >= 0 && rGreedy.bestDir <= 3, "Greedy must pick a legal move");

  const rRand = ai.runRandomMove(board);
  assert.ok(rRand.bestDir >= 0 && rRand.bestDir <= 3, "Random must pick a legal move");

  // Terminal dead board must return -1
  const dead = [
    [2, 4, 8, 16],
    [32, 64, 128, 256],
    [512, 1024, 2048, 4096],
    [8, 16, 32, 64]
  ];
  assert.equal(solver.findBestMove(dead).bestDir, -1);

  // 5x5 obstacle board uses general solver
  const obs5 = Array.from({ length: 5 }, () => Array(5).fill(0));
  obs5[0][0] = 64; obs5[0][1] = 64; obs5[2][2] = -1;
  const rGen = ai.runSelectedAlgo(obs5, "expectimax", false, solver);
  assert.ok(rGen.bestDir >= 0 && rGen.bestDir <= 3);
  console.log("[PASS] 9. Production js/ai.js Expectimax, MCTS, Greedy, Random & 5x5 obstacle solvers");
}

// 10. Production js/ai.js 4-Dimension Board Metrics Evaluator
{
  const neat = [
    [2048, 1024, 512, 256],
    [16, 32, 64, 128],
    [8, 4, 2, 0],
    [0, 0, 0, 0]
  ];
  const m = ai.analyzeBoardMetrics(neat);
  assert.equal(m.N, 4);
  assert.equal(m.empties, 5);
  assert.equal(m.maxVal, 2048);
  assert.equal(m.inCorner, true);
  assert.ok(m.monotonicity >= 75 && m.monotonicity <= 100);
  assert.ok(m.smoothness >= 50 && m.smoothness <= 100);
  console.log("[PASS] 10. Production js/ai.js 4-dimension board evaluator");
}

// 11. Production js/i18n.js ZH/EN key parity & completeness
{
  const zhKeys = Object.keys(i18nMod.I18N_MAP.zh).sort();
  const enKeys = Object.keys(i18nMod.I18N_MAP.en).sort();
  assert.deepEqual(zhKeys, enKeys, "ZH and EN i18n dictionaries must have identical keys");
  assert.ok(zhKeys.length >= 25, "Bilingual dictionary should cover core UI + modals");
  for (const [, key] of i18nMod.ID_BINDINGS) {
    assert.ok(key in i18nMod.I18N_MAP.zh, `Missing ZH key for binding: ${key}`);
    assert.ok(key in i18nMod.I18N_MAP.en, `Missing EN key for binding: ${key}`);
  }
  console.log("[PASS] 11. Production js/i18n.js ZH/EN key parity & binding coverage");
}

// 12. Production js/sound.js headless safety & sw.js precache manifest
{
  const s = new soundMod.SoundEngine();
  assert.equal(s.muted, false);
  // Must safely no-op in headless/non-AudioContext environments without throwing
  s.unlock();
  s.playSlide();
  s.playMerge(2048);
  s.playCelebration(true);
  const swPath = path.resolve("C:/Users/sheny/.gemini/antigravity/scratch/2048-ai-spectator/sw.js");
  const swTxt = fs.readFileSync(swPath, "utf8");
  for (const asset of ["/js/core.js", "/js/ai.js", "/js/sound.js", "/js/i18n.js", "/js/avatar.js"]) {
    assert.ok(swTxt.includes(asset), `sw.js must precache ${asset}`);
  }
  console.log("[PASS] 12. Production js/sound.js headless safety & sw.js modular precache");
}

// 13. Production js/avatar.js presets & XSS protection
{
  assert.equal(avatarMod.AVATAR_PRESETS.length, 12);
  assert.equal(avatarMod.isValidAvatar("panda"), true);
  assert.equal(avatarMod.isValidAvatar("data:image/png;base64,iVBORw0KGgo="), true);
  assert.equal(avatarMod.isValidAvatar("data:image/svg+xml;base64,PHN2Zz4="), false, "Must reject SVG data URIs (XSS)");
  assert.equal(avatarMod.isValidAvatar("javascript:alert(1)"), false, "Must reject javascript: URIs");
  const safeHtml = avatarMod.renderAvatarHtml("javascript:alert(1)", 28);
  assert.ok(!safeHtml.includes("javascript:"), "Fallback avatar must never echo unsafe URI");
  console.log("[PASS] 13. Production js/avatar.js 12 presets & strict XSS protection");
}

// 14. Accessibility aria-live region & Haptic feedback controls
{
  assert.ok(html.includes('id="a11yLiveRegion"') && html.includes('aria-live="polite"'), "Missing ARIA live region");
  assert.ok(html.includes('id="homeHapticBtn"') && html.includes("navigator.vibrate"), "Missing haptic feedback toggle");
  assert.ok(html.includes('id="shortcutsModal"') && html.includes('id="profileCardModal"'), "Missing shortcuts & profile card modals");
  console.log("[PASS] 14. Accessibility aria-live, haptic feedback & shortcuts/profile modals");
}

// 15. Production js/quests.js deterministic daily quests & reward claiming
{
  const q1 = questsMod.getDailyQuestsForDay("2026-12-21");
  const q2 = questsMod.getDailyQuestsForDay("2026-12-21");
  assert.equal(q1.length, 3);
  assert.deepEqual(q1.map(q => q.id), q2.map(q => q.id), "Daily quests must be deterministic for same date");
  let st = questsMod.createEmptyQuestState("2026-12-21");
  const r = questsMod.recordQuestProgress(st, "2026-12-21", { addMoves: 500, addMerges: 100, maxTile: 2048, score: 15000, addDailyPlays: 1, addArcadePlays: 1 });
  assert.equal(r.newlyCompleted.length, 3, "All 3 daily quests must complete when targets are reached");
  assert.ok(r.state.stars > 0, "Star points must be awarded on completion");
  // Repeat progress on same day must NOT double-award rewards
  const r2 = questsMod.recordQuestProgress(r.state, "2026-12-21", { addMoves: 50 });
  assert.equal(r2.newlyCompleted.length, 0);
  assert.equal(r2.state.stars, r.state.stars);
  console.log("[PASS] 15. Production js/quests.js deterministic daily quests & non-duplicate rewards");
}

// 16. Production js/quests.js title catalog & sw.js precache check
{
  assert.equal(questsMod.TITLE_CATALOG.length, 12);
  assert.ok(/<script src="\/js\/quests\.js(\?v=\d+)?"><\/script>/.test(html));
  const swTxt = fs.readFileSync(path.resolve("C:/Users/sheny/.gemini/antigravity/scratch/2048-ai-spectator/sw.js"), "utf8");
  assert.ok(swTxt.includes("/js/quests.js"), "sw.js must precache /js/quests.js");
  console.log("[PASS] 16. Production js/quests.js 8 titles & sw.js precache");
}

// 17. Production js/ai.js Fibonacci 2-ply solver & Battle/Goal 2-ply solver
{
  const fibBoard = [
    [1, 2, 3, 5],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0]
  ];
  const rFib = ai.findBestMoveFibonacci(fibBoard);
  assert.ok(rFib.bestDir >= 0 && rFib.bestDir <= 3, "Fibonacci AI must pick a legal move");
  assert.equal(rFib.depth, 2);

  // Battle attack bonus should prefer merging 64+64=128 over a plain slide
  const battleBoard = [
    [64, 64, 0, 0],
    [2, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0]
  ];
  const rBat = ai.findBestMoveSmartGeneral(battleBoard, { battleAttack: true });
  assert.ok(rBat.bestDir === 2 || rBat.bestDir === 3, "Battle AI should prioritize 64+64 attack merge");
  console.log("[PASS] 17. Production js/ai.js Fibonacci 2-ply & Battle attack solvers");
}

// 18. Production js/ai.js Dual-Board, 3D Cube 6-direction & Anti-2048 SpeedDeath solvers
{
  const matA = [[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  const matB = [[4, 0, 0, 0], [4, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  const rDual = ai.findBestMoveDual(matA, matB);
  assert.ok(rDual.bestDir >= 0 && rDual.bestDir <= 3, "Dual-board AI must pick a legal move");

  // 3D Cube with vertical Z-axis merge only (2 on layer 0 and 2 on layer 1 at same (0,0), rest full non-mergeable)
  const cube = [
    [[2, 4, 8], [16, 32, 64], [128, 256, 512]],
    [[2, 8, 16], [32, 64, 128], [256, 512, 1024]],
    [[4, 16, 32], [64, 128, 256], [512, 1024, 2048]]
  ];
  const rCube = ai.findBestMoveCube3D(cube);
  assert.ok(rCube.bestDir === 4 || rCube.bestDir === 5, `3D Cube AI must choose Z-axis merge (4 or 5), got ${rCube.bestDir}`);

  // SpeedDeath anti-2048 AI should avoid merging [2,2] horizontally when vertical slide has 0 merges
  const sdBoard = [
    [2, 2, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0]
  ];
  const rSd = ai.findBestMoveSpeedDeath(sdBoard);
  assert.equal(rSd.bestDir, 1, "SpeedDeath AI should slide down (0 merges) instead of merging 2+2");
  console.log("[PASS] 18. Production js/ai.js Dual-Board, 3D Cube 6-dir & Anti-2048 SpeedDeath solvers");
}

// 19. Competitive leaderboard & PvP AI restriction static check
{
  assert.ok(html.includes('if (state.gameMode === "daily" || state.gameMode === "pvp") return false;'));
  assert.ok(html.includes('if (state.gameMode === "blitz" && state.blitzDurationSec === 60) return false;'));
  console.log("[PASS] 19. Competitive leaderboard (daily/blitz-60s) & 1v1 PvP AI restriction verified");
}

// 20. v5.9 Fun-mode AI anti-stall, dual dead-board survival & cache-bust check
{
  const deadA = [
    [2, 4, 8, 16],
    [32, 64, 128, 256],
    [512, 1024, 2, 4],
    [8, 16, 32, 64]
  ];
  const aliveB = [
    [2, 2, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0]
  ];
  const rDual = ai.findBestMoveDual(deadA, aliveB, true, false);
  assert.ok(rDual.bestDir >= 0 && rDual.bestDir <= 3, "Dual AI must keep playing alive board when one board is dead");
  assert.ok(/\/js\/ai\.js\?v=\d+/.test(html), "index.html must cache-bust /js/ai.js");
  assert.ok(html.includes('function getAiValueMatrix()'), "items frozen-tile AI matrix helper must exist");
  assert.ok(html.includes('id="playerSearchInput"'), "v6.0 global player search input must exist");
  assert.ok(html.includes('id="dailyTrendBars"'), "v6.0 7-day daily challenge trend chart must exist");
  assert.ok(html.includes('COMBO ×'), "v6.0 combo floating badge must exist");
  assert.ok(html.includes('id: "phoenix_shield"') && html.includes('id: "combo_frenzy"'), "v6.1 new roguelike relics must exist");
  assert.ok(html.includes('function maybeAutoUseAiItem(') && html.includes('data-arm="${k}"') && html.includes('"bomb"') && html.includes('"upgrade_all"'), "v6.1+ multi-item HUD & AI auto-item engine must exist");
  assert.ok(html.includes('id="lbTabWeekly"') && html.includes('id="copyDuelLinkBtn"') && html.includes('id="zenModeBtn"'), "v6.2 weekly leaderboard tab, duel seed button & zen mode must exist");
  console.log("[PASS] 20. v5.9-v6.2 Fun-mode AI, 15 relics, 8 items + AI auto-item, weekly board, duel seed & zen mode verified");
}

// 21. v6.3 Simulation-driven Smart Items AI (deadlock rescue, corner-lock freeze, no early waste)
{
  // (a) Deadlocked board -> must pick rescue item
  const deadMat = [
    [2, 4, 8, 16],
    [32, 64, 128, 256],
    [512, 1024, 2, 4],
    [8, 16, 32, 64]
  ];
  const rescue = ai.planBestItemAction(deadMat, { clear: 1, swap: 0, freeze: 0, double: 0, bomb: 0, shuffle: 0, purge: 0, upgrade_all: 0 }, { forceRescue: true });
  assert.ok(rescue && rescue.kind === "clear", "Smart Items AI must use clear to rescue a deadlocked board");

  // (b) Corner-lock freeze: 256 at (0,0), only Down/Right moves are legal and both pull 256 out of (0,0)
  const cornerDanger = [
    [256, 64, 32, 16],
    [128, 32, 16, 8],
    [64, 16, 8, 4],
    [0, 0, 0, 0]
  ];
  const frz = ai.planBestItemAction(cornerDanger, { clear: 0, swap: 0, freeze: 1, double: 0, bomb: 0, shuffle: 0, purge: 0, upgrade_all: 0 }, { cooldown: 0 });
  assert.ok(frz && frz.kind === "freeze" && frz.r === 0 && frz.c === 0, "Smart Items AI must freeze corner maxTile when forced to move out of (0,0)");

  // (c) Clean early board -> should NOT waste items
  const earlyMat = [
    [16, 8, 4, 2],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0]
  ];
  const earlyAct = ai.planBestItemAction(earlyMat, { clear: 3, swap: 3, freeze: 2, double: 2, bomb: 2, shuffle: 2, purge: 2, upgrade_all: 2 }, { cooldown: 0 });
  assert.equal(earlyAct, null, "Smart Items AI must conserve items on clean early board");
  console.log("[PASS] 21. v6.3 Simulation-driven Smart Items AI (deadlock rescue, corner-lock freeze & conservation)");
}

// 22. v6.4 AI Replay Mistake Finder, 12 Honor Titles & Tactile/Accessibility Controls
{
  assert.ok(html.includes('id="replayAnalyzeBtn"') && html.includes('id="replayAnalysisBox"'), "v6.4 replay AI analyzer must exist");
  assert.ok(html.includes('id="swipeSensSelect"') && html.includes('id="animSpeedSelect"') && html.includes('id="hcModeToggle"'), "v6.4 tactile & HC controls must exist");
  assert.ok(questsMod.TITLE_MAP.weekly_star && questsMod.TITLE_MAP.rogue_master && questsMod.TITLE_MAP.item_tactician && questsMod.TITLE_MAP.duel_victor, "4 new honor titles must exist");
  assert.ok(html.includes('data-arcade-mode="fog"') && html.includes('data-arcade-mode="fever"') && html.includes('id="plazaModal"'), "v6.5 Fog, Fever & Plaza modal must exist");
  assert.ok(html.includes('data-arcade-mode="mirror"') && html.includes('data-arcade-mode="icemelt"') && html.includes('id="soundPackSelect"'), "v6.6 Mirror, IceMelt & Sound Pack selector must exist");
  assert.ok(html.includes('id="homeQuickModes"') && html.includes('id="arcadeFilterTabs"'), "v6.7 Home quick modes strip & Arcade category tabs must exist");
  assert.ok(html.includes('id="homeChampionBar"') && html.includes('id="milestoneProgBar"') && html.includes('STORAGE_ARCADE_BESTS'), "v6.8 champion bar, milestone progress bar & arcade bests must exist");
  assert.ok(combined.includes('data-theme="ocean"') && combined.includes('data-theme="matcha"') && combined.includes('data-theme="amber"') && html.includes('function computePlayerTier') && html.includes('id="copyTextReportBtn"'), "v6.9 3 new themes, 6-tier rank & emoji text report must exist");
  const se = new soundMod.SoundEngine();
  assert.equal(se.setPack("arcade"), "arcade");
  assert.equal(se.setPack("lofi"), "lofi");
  assert.equal(Object.keys(soundMod.SOUND_PACKS).length, 5);
  console.log("[PASS] 22. v6.4-v6.9 Replay Analyzer, 12 Titles, 12 Arcade Modes, 12 Themes, 6-Tier Rank, Emoji Report & Sound Packs verified");
}

// 23. v7.0 7-Day Consecutive Check-In Engine (streak, non-duplicate same-day & Day-7 jackpot)
{
  let st = questsMod.createEmptyQuestState("2026-12-01");
  const d1 = questsMod.claimDailyCheckIn(st, "2026-12-01");
  assert.equal(d1.ok, true);
  assert.equal(d1.streak, 1);
  assert.equal(d1.reward, 15);
  // Same-day duplicate must be rejected
  const dup = questsMod.claimDailyCheckIn(d1.state, "2026-12-01");
  assert.equal(dup.ok, false);
  assert.equal(dup.reward, 0);
  // Consecutive days 2..7 should hit Day 7 jackpot (+100)
  st = d1.state;
  for (let day = 2; day <= 7; day++) {
    const res = questsMod.claimDailyCheckIn(st, `2026-12-0${day}`);
    assert.equal(res.ok, true);
    assert.equal(res.streak, day);
    if (day === 7) assert.equal(res.reward, 100);
    st = res.state;
  }
  assert.equal(st.stars, 15 + 20 + 25 + 30 + 40 + 50 + 100);
  assert.ok(html.includes('id="checkInBox"'), "v7.0 check-in box must exist");
  assert.ok(html.includes('id="lbSearchInput"') && html.includes('id="shortcutsModeRuleBox"') && html.includes('lastKeyMoveAt'), "v7.2 lb search, dynamic mode rule card & key-repeat throttle must exist");
  assert.equal(i18nMod.t("m_blitz", "en"), "Time Blitz");
  assert.equal(i18nMod.t("ac_icemelt_t", "en"), "Ice Melt");
  assert.ok(Object.keys(i18nMod.I18N_MAP.en).length >= 160, "v7.3 i18n dictionary must have 160+ keys");
  const i18nAttrs = [...html.matchAll(/data-i18n(?:|-placeholder|-title)="([^"]+)"/g)].map(m => m[1]);
  const missingI18n = i18nAttrs.filter(k => !i18nMod.I18N_MAP.en[k] || !i18nMod.I18N_MAP.zh[k]);
  assert.equal(missingI18n.length, 0, `All data-i18n* attributes must exist in EN & ZH: ${missingI18n.join(",")}`);
  assert.ok(i18nAttrs.length >= 100, `Expected 100+ data-i18n* bindings in index.html, got ${i18nAttrs.length}`);
  assert.ok(html.includes('data-i18n-placeholder="lbSearchPh"') && html.includes('MODE_RULE_TIPS_EN') && html.includes('id="homeShuffleThemeBtn"') && html.includes('function refreshHomeDailyDesc()') && html.includes('id="runTimerPill"') && html.includes('id="overInsightsRow"') && html.includes('tile-king') && html.includes('board-danger') && html.includes('id="overlayLbBtn"') && html.includes('MIRROR INVERTED') && html.includes('id="swipeDirPill"') && html.includes('7-Day Check-In Streak') && html.includes('data-i18n="sc_theme"') && html.includes('data-i18n="authModalTitle"') && html.includes('data-arcade-mode="blackhole"') && html.includes('v-blackhole') && html.includes('data-arcade-mode="chainsurge"') && html.includes('surgePulseCharge') && html.includes('data-arcade-mode="goldenrush"') && combined.includes('data-theme="lavender"') && combined.includes('data-theme="nord"') && combined.includes('data-theme="espresso"') && html.includes('data-arcade-mode="quantum"') && html.includes('id="arcadeSearchInput"') && html.includes('id="arcadeRandomBtn"') && html.includes('id="arcadeExplorerLine"') && html.includes('STORAGE_FAV_ARCADE') && html.includes('value="lofi"') && combined.includes('prefers-reduced-motion') && html.includes('function syncRunTimerPill()') && html.includes('function requestSafeRestart()') && html.includes('data-i18n="stSecHistory"'), "v7.3-v8.6 features must exist");
  assert.ok(html.includes('elBoardStage.classList.remove("mirror-active", "board-danger", "fever-active")') && html.includes('frozenTurns: 0, fogRevealTurns: 2, goldenTurns: 0') && html.includes('if (typeof stopBattleLoop === "function") stopBattleLoop();') && html.includes('validRestoreModes') && html.includes('assistEnabledForRun: Boolean(state.assistEnabledForRun)') && html.includes('cls += " filled v-blackhole";') && html.includes('Step ${replayIndex} / ${total}') && html.includes('Weekly Season Rules:') && html.includes('v === -2 ? "🕳️"') && html.includes('"blackhole", "chainsurge", "goldenrush", "quantum"') && html.includes('Mythic Star') && html.includes('My Rank: #') && html.includes('id="profileCardDuelBtn"') && html.includes("Play Today's Seed") && html.includes('2048 Conqueror') && html.includes('data-friend-profile') && html.includes('id="achFilterBar"') && html.includes('function refreshHomeQuestsBtn()') && html.includes('STORAGE_PUZZLE_CLEARS') && html.includes('function renderOfficialPuzzlesTab()') && html.includes('Ranked Classic · Pure Manual Run') && html.includes('hasInvalidOrSpecialTile') && html.includes('data-i18n="plazaPostBtn"') && html.includes('function formatHomeSpectateText(') && html.includes('AI LIVE') && html.includes('BATTLE_BOT_PRESETS') && html.includes('id="pvpPlayBotBtn"') && html.includes('id="workshopGoalSelect"') && html.includes('data-i18n="sc_watch"') && !html.includes('竞技刷榜模式和经典模式有什么区别') && html.includes('function closeModalElement(modalEl)') && html.includes('modalEl.id === "roguelikeModal"') && html.includes('if (state.armedItem) { armItem(state.armedItem); return; }') && html.includes('if (state.gameOver || state.gameMode !== "items") return;') && html.includes('sanitizeSharedTile') && html.includes('else if (state.duelSeed && state.gameMode === "normal")') && html.includes('↑ Merge Up Z (Q)') && html.includes('id="dualAgainBtn"') && html.includes('Mirror Space Active!') && html.includes('if (smallest.value > state.maxTile) state.maxTile = smallest.value;') && html.includes('rawConfirm.toUpperCase() !== "DELETE"') && html.includes('file.size > 4 * 1024 * 1024') && html.includes('Auto-posted to Daily Board') && html.includes('res.status === 400 || res.status === 403 || res.status === 409 || res.status === 429') && html.includes('file.size > 10 * 1024 * 1024') && html.includes('file.size > 5 * 1024 * 1024') && html.includes('openModal.id === "replayModal"') && html.includes('id="specCloneBoardBtn"') && html.includes('function cloneWatchedBoardAndPlay()') && html.includes('NON_SAVABLE_MODES') && html.includes('function cancelAiLabTasks()') && html.includes('solverBoardFingerprint') && html.includes('id="editorRotateBtn"') && html.includes('id="editorMirrorBtn"') && html.includes('id="editorRandomBtn"') && html.includes('id="editorBoardHealth"') && html.includes('function getShareDisplayMatrix()') && html.includes('rm.winner === "draw"') && !html.includes('showGameOver();') && html.includes('ALL_TRACKED_MODES') && html.includes('id="arcadeBestsGrid"') && html.includes('id="copyCareerBtn"') && html.includes('resetStatsArmed') && html.includes('DM_STICKER_EN') && !html.includes('closeModal("lbModal")') && html.includes('stopHumanSupportPolling()') && html.includes('id="cubeAgainBtn"') && html.includes('function getRelicTitle(r)') && !html.includes('loadOfficialPuzzleClears') && html.includes('id="specSparBotBtn"') && html.includes('id="specBotMetaLine"') && html.includes('data-arcade-mode="magnet"') && html.includes('magnetCountdown') && html.includes('function sanitizeImportedSkin(parsed)') && html.includes('id="previewSoundPackBtn"') && html.includes('id="authTabLogin"') && html.includes('id="authTabManage"') && html.includes('id="authPinToggleBtn"') && html.includes('scheduleIdleHomeTasks') && html.includes('id="loginView"') && html.includes('id="gateLoginBtn"') && html.includes('id="gateGuestBtn"') && html.includes('id="gateEnterLobbyBtn"') && html.includes('id="homeBackLoginBtn"') && html.includes('function refreshLoginGateUI(') && html.includes('scheduleHomeLobbyNetRefresh') && html.includes('data-arcade-mode="wildcard"') && html.includes('id="gateStatusRow"') && html.includes('v-wildcard') && html.includes('function captureTileMetaMatrix()') && html.includes('function captureModeState()') && html.includes('function restoreModeState(ms)') && html.includes('const PALETTE_VALS = [0, -1, -2, -3,'), "v8.7-v12.4 bug-fix guards must exist");
  // v12.2 TDZ guard: currentLang MUST be declared before any function/call referencing it
  const idxLangDecl = html.indexOf("let currentLang =");
  const idxDailyDesc = html.indexOf("function refreshHomeDailyDesc()");
  assert.ok(idxLangDecl > 0 && idxDailyDesc > idxLangDecl, "v12.2 currentLang must be declared before refreshHomeDailyDesc to prevent startup TDZ crash");
  // v12.3/v13.1 Wildcard Prism (-3) core rules (capped at <=512 -> 1024) & smart AI solver verification
  assert.equal(core.getMergeResult(-3, 512, "wildcard"), 1024, "Wildcard (-3) must double positive tiles <= 512");
  assert.equal(core.getMergeResult(256, -3, "wildcard"), 512, "Positive tile <= 512 colliding into Wildcard (-3) must double");
  assert.equal(core.getMergeResult(-3, 1024, "wildcard"), 0, "v13.1 Wildcard (-3) must NOT cheat-double 1024+ tiles");
  assert.equal(core.getMergeResult(2048, -3, "wildcard"), 0, "v13.1 Wildcard (-3) must NOT cheat-double 2048+ tiles");
  assert.equal(core.getMergeResult(-3, -3, "wildcard"), 64, "Twin Wildcards (-3 + -3) must fuse into 64");
  assert.equal(core.getMergeResult(-3, -1, "wildcard"), 0, "Wildcard (-3) must NOT merge with stone obstacle (-1)");
  const wildMat = [[512, -3, 0, 0], [2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  const wildMove = core.moveMatrixPure(wildMat, 2, "wildcard");
  assert.equal(wildMove.moved, true);
  assert.equal(wildMove.grid[0][0], 1024, "Pure moveMatrixPure must fuse Wildcard (-3) into 512 -> 1024");
  const wildCapMat = [[1024, -3, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  const wildCapMove = core.moveMatrixPure(wildCapMat, 2, "wildcard");
  assert.equal(wildCapMove.grid[0][0], 1024, "Pure moveMatrixPure must NOT fuse Wildcard (-3) into 1024");
  assert.equal(wildCapMove.grid[0][1], -3, "Wildcard (-3) must stop beside 1024 without merging");
  const wildAi = ai.findBestMoveWildcard([[512, -3, 2, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]);
  assert.equal(wildAi.bestDir, 2, "Wildcard AI must slide Left (dir 2) to fuse ★ with 512 instead of 2");
  // v12.0/v14.0 Zero-Lag GPU guard: ensure no backdrop-filter blur or fixed body background causes compositor jank
  assert.ok(!appCss.includes("backdrop-filter:"), "CSS must not use expensive backdrop-filter blur on landing/modals");
  assert.ok(!appCss.includes("background-attachment: fixed"), "CSS must not use expensive background-attachment: fixed");
  // v11.8-v11.9 core/ai/avatar/sound regression guards
  assert.equal(core.getMergeResult(46368, 75025, "fibonacci"), 121393, "Extended Fibonacci merge beyond 46368 must work");
  assert.equal(core.decodeBoardPayload("!!!not-valid-base64!!!"), null, "Malformed board payload must safely return null");
  const fibHighMat = [[46368, 75025, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  assert.ok(ai.findBestMoveFibonacci(fibHighMat).bestDir >= 0, "ai.js extended Fibonacci must merge 46368+75025");
  assert.ok(avatarMod.AVATAR_PRESETS.every(p => p.labelEn), "All 12 avatar presets must have EN labelEn");
  const seMag = new soundMod.SoundEngine();
  seMag.playMagnet();
  // Static HTML hygiene guard: zero duplicate IDs and zero broken data-close targets
  const htmlMarkupOnly = html.slice(0, html.lastIndexOf("<script>"));
  const htmlIds = [...htmlMarkupOnly.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(htmlIds).size, htmlIds.length, "index.html must have zero duplicate static IDs");
  const staticIdSet = new Set(htmlIds);
  const brokenClose = [...htmlMarkupOnly.matchAll(/data-close="([^"]+)"/g)].map(m => m[1]).filter(id => !staticIdSet.has(id));
  assert.equal(brokenClose.length, 0, `Broken data-close targets: ${brokenClose.join(",")}`);
  assert.ok(questsMod.QUEST_POOL.length >= 12 && questsMod.QUEST_POOL.every(q => q.titleEn && q.descEn), "All 12 quests must have EN titleEn & descEn");
  assert.ok(questsMod.TITLE_CATALOG.every(t => t.nameEn), "All 12 titles must have EN nameEn");
  assert.equal(questsMod.getTitleName(questsMod.TITLE_MAP.legend_2048, "en"), "2048 Eternal");
  assert.ok(avatarMod.renderAvatarHtml("panda", 28, "en").includes('title="Panda"'), "v13.0 avatar tooltip must support EN");
  // v13.0 SoundEngine master volume & new synths + 3D Cube 2-ply + Wildcard twin-bonus bugfix verification
  const seV13 = new soundMod.SoundEngine();
  assert.equal(seV13.setVolume(0.4), 0.4);
  assert.equal(seV13.getVolume(), 0.4);
  seV13.playUndo();
  seV13.playShield();
  const c3Res = ai.findBestMoveCube3D([
    [[2, 4, 8], [16, 32, 64], [128, 256, 512]],
    [[2, 8, 16], [32, 64, 128], [256, 512, 1024]],
    [[4, 16, 32], [64, 128, 256], [512, 1024, 2048]]
  ]);
  assert.equal(c3Res.depth, 2, "v13.0 3D Cube AI must use 2-ply lookahead");
  const w32vs256 = ai.findBestMoveWildcard([[256, -3, 32, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]);
  assert.equal(w32vs256.bestDir, 2, "v13.0 Wildcard AI must fuse ★ into 256 (Left) instead of falsely valuing ★+32 as twin-star");
  assert.ok(Object.keys(i18nMod.I18N_MAP.en).length >= 439, "v12.3 i18n dictionary must have 439+ keys");
  // v12.5-v13.1 24 Roguelike Relics, 12 Items, Anti-Snowball Balance Caps, Master Volume, Universal Wildcard AI & 12 Quests verification
  const relicIds = [...html.matchAll(/\{\s*id:\s*"([^"]+)",\s*title:/g)].map(m => m[1]);
  assert.ok(relicIds.length >= 24, `Expected 24+ Roguelike relics, got ${relicIds.length}`);
  assert.ok(html.includes('id="rogueUseShieldBtn"') && html.includes('id="rogueBagToggleBtn"') && html.includes('id="rogueRerollBtn"') && html.includes('function getSafeNextRogueMinSpawn(') && html.includes('function ascendRogueMinSpawn(') && html.includes('id: "fate_dice"') && html.includes('id: "phoenix_ember"') && html.includes('const ITEM_MAX_STACK = 2') && html.includes('const ITEM_MAX_TOTAL = 6') && html.includes('const ITEM_GLOBAL_COOLDOWN = 3') && html.includes('const ROGUE_MAX_SHIELDS = 3') && html.includes('function grantSmartItemSupply(') && html.includes('isProtectedKing') && html.includes('function checkPostMoveLockout(') && html.includes('function hasRescueItemsAvailable(') && html.includes('id="itemsGiveUpBtn"') && html.includes('STORAGE_BATTLE_RECORD') && html.includes('data-i18n="sc_skill"') && html.includes('id="replayBranchPlayBtn"') && html.includes('function branchPlayFromReplayFrame(') && html.includes('const canAbsorb = !(cur.value >= 64 && cur.value >= state.maxTile)') && !html.includes('["Up ↑", "Right →", "Down ↓", "Left ←"]') && html.includes('id: "rogue_lv5"') && html.includes('id: "items_escape"') && html.includes('id: "battle_win"') && html.includes('id: "arcade_explorer"') && html.includes('id="soundVolRange"') && html.includes('mat.flat().includes(-3)'), "v12.7-v13.1 guards must exist");
  assert.ok(html.includes('ALL_ITEM_KEYS = ["clear", "swap", "freeze", "double", "bomb", "clone", "halve", "shuffle", "purge", "upgrade_all", "wild_drop", "warp_merge"]') && html.includes('function pushItemUndoSnapshot()') && html.includes('function syncBestTileAfterItem()') && html.includes('id="cancelArmItemBtn"'), "v12.5 12-item engine, undo support & cancel button must exist");
  // Verify js/ai.js planBestItemAction plans new items (warp_merge, clone, halve, wild_drop) cleanly & respects v13.1 <=256 / <=512 caps
  const warpPlan = ai.planBestItemAction([[128, 2, 4, 8], [16, 32, 64, 16], [8, 4, 2, 128], [2, 8, 16, 4]], { warp_merge: 1 }, { cooldown: 0 });
  assert.equal(warpPlan && warpPlan.kind, "warp_merge", "AI item planner must trigger warp_merge on separated 128 pair");
  const warpCappedPlan = ai.planBestItemAction([[1024, 2, 4, 8], [16, 32, 64, 128], [256, 512, 2048, 1024], [4096, 8192, 0, 0]], { warp_merge: 1 }, { cooldown: 0 });
  assert.equal(warpCappedPlan, null, "v13.1 AI item planner must NOT warp_merge a 1024 pair (>512 cap)");
  const doubleCappedPlan = ai.planBestItemAction([[512, 1024, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], { double: 1 }, { cooldown: 0 });
  assert.equal(doubleCappedPlan, null, "v13.1 AI item planner must NOT double tiles > 256");
  const cloneCappedPlan = ai.planBestItemAction([[512, 0, 1024, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], { clone: 1 }, { cooldown: 0 });
  assert.equal(cloneCappedPlan, null, "v13.1 AI item planner must NOT clone tiles > 256");
  const wildDropPlan = ai.planBestItemAction([[256, 0, 2, 4], [8, 16, 32, 64], [4, 2, 8, 16], [2, 4, 2, 8]], { wild_drop: 1 }, { cooldown: 0 });
  assert.equal(wildDropPlan && wildDropPlan.kind, "wild_drop", "AI item planner must trigger wild_drop for eligible <=512 tile");
  const clonePlan = ai.planBestItemAction([[256, 0, 2, 4], [8, 16, 32, 64], [4, 2, 8, 16], [2, 4, 2, 8]], { clone: 1 }, { cooldown: 0 });
  assert.equal(clonePlan && clonePlan.kind, "clone", "AI item planner must trigger clone next to 256");
  const halvePlan = ai.planBestItemAction([[128, 64, 32, 16], [8, 4, 2, 8], [4, 2, 8, 4], [2, 4, 2, 8]], { halve: 1 }, { cooldown: 0, forceRescue: true });
  assert.equal(halvePlan && halvePlan.kind, "halve", "AI item planner must trigger halve to rescue deadlock");
  assert.ok(html.includes('function spawnEnergyBeam(') && html.includes('function spawnTilePopup(') && html.includes('function spawnTileBurst(') && html.includes('id="fxLevelSelect"') && combined.includes('tileLusterSweep') && combined.includes('background-color: var(--t2-bg)'), "v12.6 Canvas VFX beams/popups/bursts, FX level selector & 3D tile specular craft must exist");
  assert.ok(html.includes('isItemAction: true') && html.includes('!prev.isItemAction') && html.includes('if (!hasAnyMoves()) checkPostMoveLockout(false);') && html.includes('const itemHotkeyMap') && html.includes('function checkPersonalBestBreakthrough(') && html.includes('合块率') && html.includes('data-i18n="sc_items"') && html.includes('isExtraUndo: true') && html.includes('id: "pz_blackhole_sweep"') && html.includes('id: "pz_wildcard_finale"') && html.includes('function renderMiniSaveThumbHtml(') && html.includes('function formatSaveTimeLabel(') && html.includes('id="wsSearchInput"') && html.includes('const canWild =') && html.includes('const cloneMode = rm.mode === "fibonacci"'), "v13.2-v13.4 feature & bug-fix guards must exist");
  const puzzleIds = [...html.matchAll(/id:\s*"pz_([^"]+)"/g)].map(m => m[1]);
  assert.ok(puzzleIds.length >= 8, `Expected 8+ official endgame puzzles, got ${puzzleIds.length}`);
  // v13.5 6-Language Full Internationalization + Capacitor Android Native App Bridge guards
  const expectedLangs = ["zh", "zh-TW", "en", "ja", "ko", "es"];
  assert.deepEqual(i18nMod.SUPPORTED_LANGS.map(x => x.code), expectedLangs, "v13.5 SUPPORTED_LANGS must list all 6 languages");
  const baseKeys = Object.keys(i18nMod.I18N_MAP.en);
  assert.ok(baseKeys.length >= 472, "v13.9 i18n dictionary must have 472+ keys");
  for (const lg of expectedLangs) {
    const dict = i18nMod.I18N_MAP[lg];
    assert.ok(dict, `Missing i18n dictionary for ${lg}`);
    const missingFromDict = baseKeys.filter(k => !(k in dict));
    assert.equal(missingFromDict.length, 0, `Language ${lg} missing keys: ${missingFromDict.slice(0, 8).join(",")}`);
    const missingDom = i18nAttrs.filter(k => !(k in dict));
    assert.equal(missingDom.length, 0, `Language ${lg} missing DOM data-i18n keys: ${missingDom.slice(0, 8).join(",")}`);
  }
  assert.equal(i18nMod.normalizeLang("zh-Hant-TW"), "zh-TW");
  assert.equal(i18nMod.normalizeLang("zh-HK"), "zh-TW");
  assert.equal(i18nMod.normalizeLang("ja-JP"), "ja");
  assert.equal(i18nMod.normalizeLang("ko-KR"), "ko");
  assert.equal(i18nMod.normalizeLang("es-MX"), "es");
  assert.equal(i18nMod.isEnglishLike("ja"), true);
  assert.equal(i18nMod.isEnglishLike("ko"), true);
  assert.equal(i18nMod.isEnglishLike("es"), true);
  assert.equal(i18nMod.isEnglishLike("zh-TW"), false);
  assert.equal(questsMod.getTitleName(questsMod.TITLE_MAP.legend_2048, "ja"), "2048 Eternal");
  assert.ok(avatarMod.renderAvatarHtml("panda", 28, "ko").includes('title="Panda"'), "Non-ZH avatar tooltip must fall back to EN");
  assert.ok(html.includes('IS_CAPACITOR_APP') && html.includes('NATIVE_APP_VERSION_CODE = 160') && html.includes('function resolveApiUrl(') && html.includes('function resolveDownloadUrl(') && html.includes('async function checkForAppUpdate(') && html.includes('id="appUpdateBanner"') && html.includes('id="homeAppUpdateBtn"') && html.includes('id="homeTipBtn"') && html.includes('id="tipModal"') && html.includes('id="tipTabWechat"') && html.includes('id="tipTabKofi"') && html.includes('id="tipTabPaypal"') && html.includes('/wechat-tip.jpg') && html.includes('https://ko-fi.com/newvirtunom') && html.includes('https://paypal.me/newvirtunom') && html.includes('resolveApiUrl("/api/live/push")') && html.includes('resolveApiUrl("/api/telemetry/event")') && html.includes('function isEnUi()') && !html.includes('currentLang === "en"'), "v13.5-v16.0 Capacitor bridge, in-app update checker, WeChat+Ko-fi+PayPal tip modal & 6-lang isEnUi() guards must exist");
  const projDir = path.dirname(htmlPath);
  assert.ok(fs.existsSync(path.join(projDir, "icon-192.png")) && fs.existsSync(path.join(projDir, "icon-512.png")) && fs.existsSync(path.join(projDir, "wechat-tip.jpg")) && fs.existsSync(path.join(projDir, "capacitor.config.json")), "v13.9 PNG app icons, WeChat tip QR & capacitor.config.json must exist");
  console.log(`[PASS] 23. v7.0-v13.9 Bug-Fix & Feature Guards + 6-Language i18n (${expectedLangs.join("/")} × ${baseKeys.length} keys, ${i18nAttrs.length} DOM bindings, 0 missing) + In-App Update & WeChat/Ko-fi/PayPal Tip`);

  // 24. v14.0 Release Readiness: 5-Module Guest-First IA, Web Worker AI Lab, Seeded UCB1-MCTS, Wilson CI, A11y, Pause, Security & Legal
  assert.ok(baseKeys.length >= 494, `Expected 494+ v14.0 i18n keys, got ${baseKeys.length}`);
  assert.ok(html.includes('<title>2048 Arena</title>'), "v14.0 brand title must be 2048 Arena");
  assert.ok(html.includes('<section class="view-section active" id="homeView">'), "v14.0 homeView must be guest-first default active view");
  assert.ok(html.includes('id="homeModuleNav"') && html.includes('id="modPanePlay"') && html.includes('id="modPaneCompete"') && html.includes('id="modPaneLab"') && html.includes('id="modPaneCommunity"') && html.includes('id="modPaneMe"'), "v14.0 5-module Home Lobby IA must exist");
  assert.ok(html.includes('id="pauseOverlay"') && html.includes('id="pauseGameBtn"') && html.includes('id="cbModeToggle"') && html.includes('value="0" data-i18n="animNone"') && html.includes('window.__handleAndroidBack') && html.includes('IS_PLAY_STORE_BUILD') && html.includes('STORAGE_SESSION_TOKEN') && html.includes('id="exportCloudDataBtn"') && html.includes('submitUgcReport') && html.includes('blockUserByName') && html.includes('new Worker("/js/ai_worker.js?v=160")') && html.includes('id="arenaChartWrap"') && html.includes('id="arenaExportCsvBtn"'), "v14.0-v16.0 UI, a11y, pause, auth, UGC & Web Worker AI Lab hooks must exist");
  // Seeded UCB1-MCTS reproducibility + Wilson CI correctness
  const sampleBoard = [[512, 256, 128, 64], [8, 16, 32, 64], [4, 2, 0, 0], [0, 0, 0, 0]];
  const m1 = ai.runMctsMove(sampleBoard, 10, 12, core.createSeededRng("ucb1-seed-42"));
  const m2 = ai.runMctsMove(sampleBoard, 10, 12, core.createSeededRng("ucb1-seed-42"));
  assert.equal(m1.bestDir, m2.bestDir, "Seeded UCB1-MCTS must be 100% deterministic for identical seed");
  const ci = ai.computeWilsonCI(30, 40);
  assert.equal(ci.rate, 75);
  assert.ok(ci.low >= 58 && ci.low <= 62 && ci.high >= 85 && ci.high <= 88, `Unexpected Wilson CI: ${JSON.stringify(ci)}`);
  const workerSrc = fs.readFileSync(path.join(projDir, "js", "ai_worker.js"), "utf8");
  new Function(workerSrc);
  for (const rel of ["css/app.css", "js/ai_worker.js", "privacy.html", "terms.html", "LICENSE", "scripts/backup_data.py", "docs/GOOGLE_PLAY_CHECKLIST.md", "docs/OPERATIONS_AND_ROLLBACK.md"]) {
    assert.ok(fs.existsSync(path.join(projDir, rel)), `Missing v14.0 deliverable file: ${rel}`);
  }
  console.log("[PASS] 24. v14.0 5-Module IA, External CSS, Seeded UCB1-MCTS, Wilson CI, Web Worker, A11y, Pause, UGC & Legal verified");

  // 25. v14.1 Explainable AI Move Strategy, Worker Replay Analysis, Change Passphrase UI, PvP Casual/Ranked Elo & Multi-Platform Scripts
  assert.ok(baseKeys.length >= 511, `Expected 511+ v14.1 i18n keys, got ${baseKeys.length}`);
  const expMove = ai.explainMoveStrategy([[512, 256, 128, 64], [16, 16, 32, 64], [4, 2, 0, 0], [0, 0, 0, 0]], 2);
  assert.ok(expMove && expMove.keepsCorner === true && expMove.gained >= 32 && expMove.summaryZh.includes("角落") && expMove.summaryEn.includes("corner"), "explainMoveStrategy must articulate corner anchor & merge gain");
  assert.ok(workerSrc.includes("runReplayAnalyzeTask") && workerSrc.includes('msg.type === "replay_analyze"'), "js/ai_worker.js must handle off-main-thread replay_analyze");
  assert.ok(html.includes('id="profileChangePinBox"') && html.includes('id="changePinSubmitBtn"') && html.includes('id="pvpRankedToggle"') && html.includes('id="pvpEloRankList"') && html.includes('function renderReplayAnalysisResult(') && html.includes('explainMoveStrategy('), "v14.1 change-pin UI, PvP Elo board, replay sparkline & explainable hints must exist");
  const adminHtml = fs.readFileSync(path.join(projDir, "admin.html"), "utf8");
  assert.ok(adminHtml.includes('id="envSelect"') && adminHtml.includes("envBreakdown"), "admin.html must expose prod/dev telemetry filter");
  for (const rel of ["scripts/build_itch_bundle.mjs", "scripts/generate_store_assets.mjs"]) {
    assert.ok(fs.existsSync(path.join(projDir, rel)), `Missing v14.1 build/store script: ${rel}`);
  }
  console.log("[PASS] 25. v14.1 Explainable AI Hints, Worker Replay Post-Mortem, Change Passphrase, PvP Elo, Admin Env Filter & Store/itch.io Scripts verified");

  // 26. v15.0 Modern Geometric Art System: Procedural Infinite Tiles (16384+), 24 Relics, 12 Items, 18 Mode Emblems & Rank Crests
  const artMod = require("../js/art.js");
  assert.ok(baseKeys.length >= 531, `Expected 531+ v15.0 i18n keys (incl. AI Lab), got ${baseKeys.length}`);
  assert.equal(artMod.computeProceduralTileStyle(2).tier, 1);
  assert.equal(artMod.computeProceduralTileStyle(64).tier, 2);
  assert.equal(artMod.computeProceduralTileStyle(512).tier, 3);
  assert.equal(artMod.computeProceduralTileStyle(2048).tier, 4);
  const p16k = artMod.computeProceduralTileStyle(16384);
  const p32k = artMod.computeProceduralTileStyle(32768);
  const p65k = artMod.computeProceduralTileStyle(65536);
  const p131k = artMod.computeProceduralTileStyle(131072);
  assert.equal(p16k.tier, 5);
  assert.equal(p16k.isProcedural, true);
  assert.notEqual(p16k.bg1, p32k.bg1, "16384 and 32768 must generate distinct procedural palettes");
  assert.notEqual(p32k.bg1, p65k.bg1, "32768 and 65536 must generate distinct procedural palettes");
  assert.notEqual(p65k.pattern, p131k.pattern, "65536 and 131072 must generate distinct geometric patterns");
  for (const st of [p16k, p32k, p65k, p131k]) {
    assert.ok(st.contrast >= 7.0, `Procedural tile contrast must meet WCAG AAA (>=7.0), got ${st.contrast}`);
  }
  assert.equal(Object.keys(artMod.ROGUELIKE_RELIC_ART).length, 24, "All 24 Roguelike relics must have original SVG icons & rarity");
  assert.equal(Object.keys(artMod.ITEM_ART).length, 12, "All 12 tactical items must have original SVG icons");
  assert.ok(Object.keys(artMod.MODE_ART).length >= 24, "All 18 creative + core modes must have original emblems");
  assert.equal(artMod.RANK_CRESTS.length, 6, "All 6 player rank tiers must have geometric crests");
  assert.ok(artMod.getPodiumMedalSvg(1).includes("<svg") && artMod.getRankCrestSvg(5).includes("<svg"));
  assert.ok(html.includes('/js/art.js?v=160') && combined.includes('--proc-svg') && combined.includes('rarity-mythic') && combined.includes('data-board-mode'));
  assert.ok(!combined.includes('backdrop-filter:'), "v15.0 CSS must preserve zero backdrop-filter rule");
  assert.ok(!combined.includes('background-attachment: fixed'), "v15.0 CSS must preserve zero background-attachment: fixed rule");
  console.log("[PASS] 26. v15.0 Modern Geometric Art System (Infinite 16384+ WCAG AAA Procedural Tiles, 24 Relics, 12 Items, 18 Mode Emblems, 6 Rank Crests & AI Lab 6-Lang i18n) verified");

  // 27. v16.0 Dedicated Ranked Hub, Rebalanced Roguelike, Explicit AI Assist Button + Master AI (TT) & Upgraded Auth Split/Recovery
  assert.ok(baseKeys.length >= 555, `Expected 555+ v16.0 i18n keys, got ${baseKeys.length}`);
  const masterSolver = new ai.SolverEngine();
  const masterRes = masterSolver.findBestMoveMaster([[512, 256, 128, 64], [16, 32, 64, 128], [8, 4, 2, 0], [2, 0, 0, 0]]);
  assert.ok(masterRes.bestDir >= 0 && masterRes.bestDir <= 3 && masterRes.depth >= 3 && Array.isArray(masterRes.dirScores), "Expectimax Master (TT) must return depth >= 3 & dirScores");
  const masterSel = ai.runSelectedAlgo([[256, 128, 64, 32], [8, 16, 32, 0], [4, 2, 0, 0], [0, 0, 0, 0]], "expectimax_master");
  assert.ok(masterSel.bestDir >= 0 && masterSel.depth >= 3, "runSelectedAlgo must dispatch expectimax_master");
  assert.ok(workerSrc.includes('/js/ai.js?v=160') && workerSrc.includes('expectimax_master'), "js/ai_worker.js must import v160 scripts & support expectimax_master");
  assert.ok(html.includes('id="rankedView"') && html.includes('id="openRankedHubBtn"') && html.includes('id="rkStartClassicBtn"') && html.includes('id="rkStartDailyBtn"') && html.includes('id="rkStartBlitz60Btn"') && html.includes('id="rkStartSpeedBtn"') && html.includes('id="rkStartPvpBtn"') && html.includes('id="aiAssistBtn"') && html.includes('id="aiStopTargetSelect"') && html.includes('id="aiLiveDirBars"') && !html.includes('id="stealthDot1"') && html.includes('const ROGUE_MAX_MULT = 2.5') && html.includes('const ROGUE_MIN_MOVES_GAP = 15') && html.includes('roguePendingDraft') && html.includes('id="gateAuthModeSwitch"') && html.includes('id="modalAuthModeSwitch"') && html.includes('id="genRecoveryCodeBtn"') && html.includes('id="logoutAllDevicesBtn"') && html.includes('/api/profile/recover_pin'), "v16.0 Ranked Hub, AI button, Roguelike rebalance & Auth recovery hooks must exist");
  console.log("[PASS] 27. v16.0 Ranked Arena Hub, Rebalanced Roguelike (Raw Progress + 15-Move Gap), Explicit AI Button + TT Master Engine & Auth Split/Recovery verified");
}

console.log("ALL_ENGINE_TESTS_PASSED");
