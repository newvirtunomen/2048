/* Decoupled Web Audio Synthesizer for 2048 (zero external audio files).
 * Shared between browser UI (index.html) and Node.js automated tests.
 */
(function (root) {
  "use strict";

  class SoundEngine {
    constructor() {
      this.ctx = null;
      this.muted = false;
      this.lastAt = 0;
    }

    ensure() {
      if (this.muted) return null;
      if (!this.ctx) {
        const Ctx = (typeof window !== "undefined") && (window.AudioContext || window.webkitAudioContext);
        if (!Ctx) return null;
        this.ctx = new Ctx();
      }
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
      return this.ctx.state === "running" ? this.ctx : null;
    }

    unlock() {
      this.ensure();
    }

    playSlide() {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      if (now - this.lastAt < 0.035) return;
      this.lastAt = now;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(185, now);
      osc.frequency.exponentialRampToValueAtTime(125, now + 0.04);
      gain.gain.setValueAtTime(0.035, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.045);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.05);
    }

    playMerge(maxVal) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      if (now - this.lastAt < 0.03) return;
      this.lastAt = now;
      const exp = Math.min(16, Math.max(2, Math.round(Math.log2(Math.max(2, maxVal || 2)))));
      const freq = 260 * Math.pow(1.095, exp - 2);
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);
      osc.frequency.exponentialRampToValueAtTime(freq * 1.26, now + 0.085);
      gain.gain.setValueAtTime(0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.105);
    }

    playCelebration(grand = false) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      const notes = grand
        ? [523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98]
        : [440, 554.37, 659.25, 880];
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = i % 2 === 0 ? "sine" : "triangle";
        const t = now + i * (grand ? 0.055 : 0.065);
        osc.frequency.setValueAtTime(freq, t);
        gain.gain.setValueAtTime(grand ? 0.08 : 0.055, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + (grand ? 0.38 : 0.26));
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + (grand ? 0.39 : 0.27));
      });
    }
  }

  const api = { SoundEngine };
  root.Game2048Sound = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
