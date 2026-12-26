/* Decoupled Web Audio Synthesizer for 2048 (zero external audio files).
 * Shared between browser UI (index.html) and Node.js automated tests.
 */
(function (root) {
  "use strict";

  const SOUND_PACKS = {
    classic: { name: "经典木琴", slideWave: "triangle", mergeWave: "sine", baseFreq: 260, pitchMult: 1.26, dur: 0.1 },
    piano:   { name: "水晶钢琴", slideWave: "sine",     mergeWave: "triangle", baseFreq: 310, pitchMult: 1.18, dur: 0.16 },
    arcade:  { name: "8-bit 复古街机", slideWave: "square", mergeWave: "square", baseFreq: 220, pitchMult: 1.38, dur: 0.085 },
    cyber:   { name: "赛博合成器", slideWave: "sawtooth", mergeWave: "sawtooth", baseFreq: 240, pitchMult: 1.32, dur: 0.11 },
    lofi:    { name: "柔和 Lo-Fi", slideWave: "sine",     mergeWave: "sine",     baseFreq: 196, pitchMult: 1.12, dur: 0.19 }
  };

  class SoundEngine {
    constructor() {
      this.ctx = null;
      this.muted = false;
      this.lastAt = 0;
      this.pack = "classic";
    }

    setPack(packName) {
      if (packName && SOUND_PACKS[packName]) this.pack = packName;
      return this.pack;
    }

    getPack() {
      return this.pack;
    }

    ensure() {
      if (this.muted) return null;
      if (!this.ctx) {
        const Ctx = (typeof window !== "undefined") && (window.AudioContext || window.webkitAudioContext);
        if (!Ctx) return null;
        try {
          this.ctx = new Ctx();
        } catch {
          return null;
        }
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
      const pk = SOUND_PACKS[this.pack] || SOUND_PACKS.classic;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = pk.slideWave;
      osc.frequency.setValueAtTime(this.pack === "arcade" ? 210 : 185, now);
      osc.frequency.exponentialRampToValueAtTime(125, now + 0.04);
      gain.gain.setValueAtTime(this.pack === "arcade" || this.pack === "cyber" ? 0.022 : 0.035, now);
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
      const pk = SOUND_PACKS[this.pack] || SOUND_PACKS.classic;
      const exp = Math.min(16, Math.max(2, Math.round(Math.log2(Math.max(2, maxVal || 2)))));
      const freq = pk.baseFreq * Math.pow(1.095, exp - 2);
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = pk.mergeWave;
      osc.frequency.setValueAtTime(freq, now);
      osc.frequency.exponentialRampToValueAtTime(freq * pk.pitchMult, now + pk.dur * 0.85);
      gain.gain.setValueAtTime(this.pack === "arcade" || this.pack === "cyber" ? 0.035 : 0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + pk.dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + pk.dur + 0.01);
    }

    playCelebration(grand = false) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      const pk = SOUND_PACKS[this.pack] || SOUND_PACKS.classic;
      const notes = grand
        ? [523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98]
        : [440, 554.37, 659.25, 880];
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = i % 2 === 0 ? pk.mergeWave : pk.slideWave;
        const t = now + i * (grand ? 0.055 : 0.065);
        osc.frequency.setValueAtTime(freq, t);
        const vol = (this.pack === "arcade" || this.pack === "cyber") ? (grand ? 0.045 : 0.032) : (grand ? 0.08 : 0.055);
        gain.gain.setValueAtTime(vol, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + (grand ? 0.38 : 0.26));
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + (grand ? 0.39 : 0.27));
      });
    }

    playMagnet() {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      const pk = SOUND_PACKS[this.pack] || SOUND_PACKS.classic;
      [330, 495, 660].forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = pk.mergeWave;
        const t = now + i * 0.045;
        osc.frequency.setValueAtTime(freq, t);
        osc.frequency.exponentialRampToValueAtTime(freq * 1.15, t + 0.14);
        gain.gain.setValueAtTime(0.042, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + 0.16);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t);
        osc.stop(t + 0.17);
      });
    }
  }

  const api = { SoundEngine, SOUND_PACKS };
  root.Game2048Sound = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
