/* 2048 Arena v14.0 — Dedicated Web Worker for Off-Main-Thread AI Lab Execution.
 * Runs seeded Arena Benchmarks, Endgame Monte Carlo Probability Solver (with 95% Wilson CI),
 * and Replay Frame Diagnostics with zero UI jank, hard timeout guards, and instant termination.
 */
"use strict";

importScripts("/js/core.js?v=140", "/js/ai.js?v=140");

const Core = self.Game2048Core;
const AI = self.Game2048AI;

function medianOf(arr) {
  if (!arr.length) return 0;
  const s = arr.slice().sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : Math.round((s[mid - 1] + s[mid]) / 2);
}

function runArenaTask(msg) {
  const { jobId, algos = [], runsPer = 5, baseSeed = "arena-v14", depth = 2, maxMoves = 2600, timeoutMs = 45000 } = msg;
  const tStart = performance.now();
  const solverInst = new AI.SolverEngine();
  const summary = [];

  for (const algo of algos) {
    const scores = [];
    const maxTiles = [];
    const moveCounts = [];
    let totalMs = 0;
    let totalNodes = 0;
    let timedOut = false;

    for (let r = 1; r <= runsPer; r++) {
      if (performance.now() - tStart > timeoutMs) {
        timedOut = true;
        break;
      }
      self.postMessage({
        type: "progress",
        jobId,
        kind: "arena",
        algoId: algo.id,
        algoName: algo.name,
        runIndex: r,
        runsPer
      });

      const runSeed = `${baseSeed}::run-${r}`;
      const boardRng = Core.createSeededRng(runSeed);
      const algoRng = Core.createSeededRng(`${runSeed}::${algo.id}`);

      const g = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
      AI.simSpawn4(g, boardRng);
      AI.simSpawn4(g, boardRng);
      let score = 0;
      let moves = 0;
      let gameMs = 0;
      let gameNodes = 0;

      while (moves < maxMoves) {
        if ((moves & 31) === 0 && performance.now() - tStart > timeoutMs) {
          timedOut = true;
          break;
        }
        const t0 = performance.now();
        let res;
        if (algo.id === "expectimax") {
          const ev = AI.evaluateDirectionsExpectimax(g, Math.max(1, Math.min(3, depth)), solverInst);
          res = { bestDir: ev.bestDir, nodes: solverInst.nodes || 16 };
        } else {
          res = AI.runSelectedAlgo(g, algo.id, true, solverInst, algoRng);
        }
        gameMs += performance.now() - t0;
        gameNodes += Number(res.nodes || 1);
        if (res.bestDir < 0) break;
        const mv = AI.simMove4(g, res.bestDir);
        if (!mv.moved) break;
        for (let rr = 0; rr < 4; rr++) g[rr] = mv.grid[rr];
        AI.simSpawn4(g, boardRng);
        score += mv.gained;
        moves++;
      }

      const mt = Math.max(...g.flat());
      scores.push(score);
      maxTiles.push(mt);
      moveCounts.push(moves);
      totalMs += gameMs;
      totalNodes += gameNodes;
    }

    if (scores.length) {
      const n = scores.length;
      const totMoves = moveCounts.reduce((a, b) => a + b, 0);
      const pct = (thr) => Math.round((maxTiles.filter(v => v >= thr).length / n) * 100);
      summary.push({
        id: algo.id,
        name: algo.name,
        runs: n,
        avgScore: Math.round(scores.reduce((a, b) => a + b, 0) / n),
        medianScore: medianOf(scores),
        maxScore: Math.max(...scores),
        maxTile: Math.max(...maxTiles),
        avgMoves: Math.round(totMoves / n),
        rate512: pct(512),
        rate1024: pct(1024),
        rate2048: pct(2048),
        rate4096: pct(4096),
        avgMoveMs: Number((totalMs / Math.max(1, totMoves)).toFixed(2)),
        totalMs: Math.round(totalMs),
        nodesPerSec: totalMs > 0 ? Math.round((totalNodes / totalMs) * 1000) : 0,
        timedOut
      });
    }
    self.postMessage({ type: "partial", jobId, kind: "arena", summary });
    if (timedOut) break;
  }

  self.postMessage({
    type: "done",
    jobId,
    kind: "arena",
    seed: baseSeed,
    elapsedMs: Math.round(performance.now() - tStart),
    summary
  });
}

function runSolverTask(msg) {
  const { jobId, matrix, targetTile = 2048, totalTrials = 40, seed = "solver-v14", depth = 2, maxSteps = 600, timeoutMs = 25000 } = msg;
  const tStart = performance.now();
  const solverInst = new AI.SolverEngine();
  const maxCur = Math.max(...matrix.flat());
  if (maxCur >= targetTile) {
    self.postMessage({
      type: "done",
      jobId,
      kind: "solver",
      epistemic: "deterministic",
      bestDir: -1,
      rate: 100,
      ci: { rate: 100, low: 100, high: 100 },
      totalDone: 0,
      dirResults: [],
      elapsedMs: Math.round(performance.now() - tStart)
    });
    return;
  }

  const legalDirs = [0, 1, 2, 3].filter(d => AI.simMove4(matrix, d).moved);
  if (!legalDirs.length) {
    self.postMessage({
      type: "done",
      jobId,
      kind: "solver",
      epistemic: "deterministic",
      bestDir: -1,
      rate: 0,
      ci: { rate: 0, low: 0, high: 0 },
      totalDone: 0,
      dirResults: [],
      elapsedMs: Math.round(performance.now() - tStart)
    });
    return;
  }

  const perDir = Math.max(4, Math.round(totalTrials / legalDirs.length));
  const dirResults = [];
  let bestDir = legalDirs[0];
  let bestRate = -1;
  let timedOut = false;

  for (const d of legalDirs) {
    let wins = 0, winSteps = 0, totScore = 0, done = 0;
    for (let t = 1; t <= perDir; t++) {
      if (performance.now() - tStart > timeoutMs) {
        timedOut = true;
        break;
      }
      if (t === 1 || t % 2 === 0 || t === perDir) {
        self.postMessage({ type: "progress", jobId, kind: "solver", dir: d, trial: t, perDir });
      }
      const rng = Core.createSeededRng(`${seed}::d${d}::t${t}`);
      const mv0 = AI.simMove4(matrix, d);
      if (!mv0.moved) continue;
      const g = mv0.grid.map(r => r.slice());
      AI.simSpawn4(g, rng);
      let steps = 1, sc = mv0.gained, reached = Math.max(...g.flat()) >= targetTile;

      while (!reached && steps < maxSteps) {
        const ev = AI.evaluateDirectionsExpectimax(g, Math.max(1, Math.min(2, depth)), solverInst);
        if (ev.bestDir < 0) break;
        const mv = AI.simMove4(g, ev.bestDir);
        if (!mv.moved) break;
        for (let rr = 0; rr < 4; rr++) g[rr] = mv.grid[rr];
        AI.simSpawn4(g, rng);
        steps++;
        sc += mv.gained;
        if (Math.max(...g.flat()) >= targetTile) { reached = true; break; }
      }
      done++;
      totScore += sc;
      if (reached) { wins++; winSteps += steps; }
    }
    if (done > 0) {
      const ci = AI.computeWilsonCI(wins, done);
      dirResults.push({
        dir: d,
        rate: ci.rate,
        ciLow: ci.low,
        ciHigh: ci.high,
        wins,
        done,
        avgWinSteps: wins > 0 ? Math.round(winSteps / wins) : 0,
        avgScore: Math.round(totScore / done)
      });
      if (ci.rate > bestRate || (ci.rate === bestRate && totScore > 0)) {
        bestRate = ci.rate;
        bestDir = d;
      }
    }
    if (timedOut) break;
  }

  const bestObj = dirResults.find(x => x.dir === bestDir) || dirResults[0] || { rate: 0, ciLow: 0, ciHigh: 0, wins: 0, done: 0 };
  self.postMessage({
    type: "done",
    jobId,
    kind: "solver",
    epistemic: "probabilistic",
    seed,
    targetTile,
    maxSteps,
    timedOut,
    bestDir,
    rate: bestObj.rate,
    ci: { rate: bestObj.rate, low: bestObj.ciLow, high: bestObj.ciHigh },
    totalDone: dirResults.reduce((a, b) => a + b.done, 0),
    dirResults,
    elapsedMs: Math.round(performance.now() - tStart)
  });
}

self.onmessage = (ev) => {
  const msg = ev.data || {};
  try {
    if (msg.type === "arena") runArenaTask(msg);
    else if (msg.type === "solver") runSolverTask(msg);
  } catch (err) {
    self.postMessage({ type: "error", jobId: msg.jobId, error: String(err && err.message || err) });
  }
};
