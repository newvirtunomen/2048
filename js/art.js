/**
 * 2048 Arena — v15.0 Original Procedural Art & Geometric Vector Asset Engine
 * Zero external dependencies. UMD (browser global window.Game2048Art + Node CommonJS).
 * Provides:
 *   1. Progressive 5-Tier & Infinite Procedural Tile Art (16384+ with WCAG AAA auto-contrast)
 *   2. Original Geometric SVG Tile Overlays (Black Hole, Wildcard, Basalt Obstacle, Frost, Gold, Fog)
 *   3. 24 Roguelike Relic Original SVG Icons + 4-Tier Rarity System (Common / Rare / Epic / Mythic)
 *   4. 12 Tactical Item Original Geometric SVG Icons
 *   5. 18+ Game Mode Signature Emblems & Accent Colors
 *   6. 6 Player Tier Rank Crests & Top-3 Podium Vector Medals
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.Game2048Art = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const FIB_SEQ = [
    1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987, 1597,
    2584, 4181, 6765, 10946, 17711, 28657, 46368, 75025, 121393, 196418, 317811, 514229
  ];

  // ---------- 1. COLOR & WCAG CONTRAST MATH ----------
  function hslToRgb(h, s, l) {
    const H = (((h % 360) + 360) % 360) / 360;
    const S = Math.max(0, Math.min(1, s / 100));
    const L = Math.max(0, Math.min(1, l / 100));
    if (S === 0) {
      const v = Math.round(L * 255);
      return [v, v, v];
    }
    const q = L < 0.5 ? L * (1 + S) : L + S - L * S;
    const p = 2 * L - q;
    const hue2rgb = (t) => {
      let tt = t;
      if (tt < 0) tt += 1;
      if (tt > 1) tt -= 1;
      if (tt < 1 / 6) return p + (q - p) * 6 * tt;
      if (tt < 1 / 2) return q;
      if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
      return p;
    };
    return [
      Math.round(hue2rgb(H + 1 / 3) * 255),
      Math.round(hue2rgb(H) * 255),
      Math.round(hue2rgb(H - 1 / 3) * 255)
    ];
  }

  function relativeLuminance(r, g, b) {
    const lin = [r, g, b].map((c) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  }

  function contrastRatio(lumA, lumB) {
    const hi = Math.max(lumA, lumB);
    const lo = Math.min(lumA, lumB);
    return (hi + 0.05) / (lo + 0.05);
  }

  function rgbToHex(r, g, b) {
    return "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("");
  }

  // ---------- 2. INFINITE PROCEDURAL TILE GENERATOR (16384+ & HIGH FIB) ----------
  const _procPatternCache = new Map();

  function buildProceduralPatternDataUri(rank, hue, accentHex) {
    const key = `${rank}_${hue}`;
    if (_procPatternCache.has(key)) return _procPatternCache.get(key);
    const motif = rank % 5;
    const sides = 5 + (rank % 5);
    const cx = 50, cy = 50;
    let shapes = "";

    if (motif === 0) {
      // Sacred Star-Polygon Reticle
      const pts = [];
      for (let i = 0; i < sides * 2; i++) {
        const rad = i % 2 === 0 ? 40 : 22;
        const a = (i * Math.PI) / sides - Math.PI / 2;
        pts.push(`${(cx + Math.cos(a) * rad).toFixed(1)},${(cy + Math.sin(a) * rad).toFixed(1)}`);
      }
      shapes = `<polygon points="${pts.join(" ")}" fill="none" stroke="${accentHex}" stroke-width="1.6" stroke-opacity="0.34"/>`
        + `<circle cx="50" cy="50" r="32" fill="none" stroke="#ffffff" stroke-width="0.9" stroke-opacity="0.18" stroke-dasharray="4 4"/>`;
    } else if (motif === 1) {
      // Concentric Orbital Lattice
      shapes = `<circle cx="50" cy="50" r="39" fill="none" stroke="${accentHex}" stroke-width="1.5" stroke-opacity="0.34"/>`
        + `<ellipse cx="50" cy="50" rx="40" ry="18" transform="rotate(35 50 50)" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-opacity="0.22"/>`
        + `<ellipse cx="50" cy="50" rx="40" ry="18" transform="rotate(-35 50 50)" fill="none" stroke="${accentHex}" stroke-width="1.1" stroke-opacity="0.28"/>`;
    } else if (motif === 2) {
      // Nested Geometric Octagon & Corner Ticks
      shapes = `<polygon points="32,12 68,12 88,32 88,68 68,88 32,88 12,68 12,32" fill="none" stroke="${accentHex}" stroke-width="1.6" stroke-opacity="0.36"/>`
        + `<polygon points="50,18 82,50 50,82 18,50" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-opacity="0.2"/>`;
    } else if (motif === 3) {
      // Hexagonal Prism Grid
      shapes = `<polygon points="50,11 84,30 84,70 50,89 16,70 16,30" fill="none" stroke="${accentHex}" stroke-width="1.6" stroke-opacity="0.38"/>`
        + `<polygon points="50,22 74,36 74,64 50,78 26,64 26,36" fill="none" stroke="#ffffff" stroke-width="1" stroke-opacity="0.2"/>`
        + `<path d="M50 11 L50 22 M84 30 L74 36 M84 70 L74 64 M50 89 L50 78 M16 70 L26 64 M16 30 L26 36" stroke="${accentHex}" stroke-width="1.1" stroke-opacity="0.3"/>`;
    } else {
      // Astrolabe Cross-Diamond Filigree
      shapes = `<rect x="18" y="18" width="64" height="64" rx="4" transform="rotate(45 50 50)" fill="none" stroke="${accentHex}" stroke-width="1.5" stroke-opacity="0.35"/>`
        + `<rect x="24" y="24" width="52" height="52" rx="4" fill="none" stroke="#ffffff" stroke-width="1" stroke-opacity="0.2"/>`
        + `<path d="M10 50 L22 50 M78 50 L90 50 M50 10 L50 22 M50 78 L50 90" stroke="${accentHex}" stroke-width="1.6" stroke-opacity="0.4"/>`;
    }

    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">${shapes}</svg>`;
    const uri = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
    _procPatternCache.set(key, uri);
    return uri;
  }

  function getTileRank(val, isFibonacci) {
    if (!Number.isFinite(val) || val <= 0) return 0;
    if (isFibonacci) {
      const idx = FIB_SEQ.indexOf(val);
      if (idx >= 0) return idx + 1;
      // Beyond table: approximate Fibonacci index via log_phi(val * sqrt(5))
      return Math.max(14, Math.round(Math.log(val * Math.sqrt(5)) / Math.log((1 + Math.sqrt(5)) / 2)));
    }
    return Math.max(1, Math.round(Math.log2(val)));
  }

  function computeProceduralTileStyle(val, isFibonacci = false) {
    if (!Number.isFinite(val) || val <= 0) {
      return { tier: 0, isProcedural: false, rank: 0 };
    }
    const rank = getTileRank(val, isFibonacci);
    const tier = rank <= 3 ? 1 : rank <= 7 ? 2 : rank <= 10 ? 3 : rank <= 13 ? 4 : 5;
    if (tier < 5) {
      return { tier, isProcedural: false, rank };
    }

    // Infinite deterministic golden-angle jewel/alloy spectrum for 16384+ (rank >= 14)
    const step = rank - 14;
    const hue = Math.round((214 + step * 137.508) % 360);
    const hue2 = Math.round((hue + 34) % 360);
    const sat = 60 + (step % 3) * 7;       // 60%..74% rich mineral saturation
    const light1 = 22 + (step % 2) * 4;    // 22%..26% deep jewel base (guarantees crisp white text contrast!)
    const light2 = 13 + (step % 3) * 2;    // 13%..17% shadowed depth corner
    const accentLight = 70;

    const rgb1 = hslToRgb(hue, sat, light1);
    const rgb2 = hslToRgb(hue2, Math.min(82, sat + 10), light2);
    const rgbAccent = hslToRgb(hue2, Math.min(92, sat + 22), accentLight);

    const lumBg = relativeLuminance(rgb1[0], rgb1[1], rgb1[2]);
    const crWhite = contrastRatio(1.0, lumBg);
    const crDark = contrastRatio(lumBg, relativeLuminance(20, 18, 16));
    const fg = crWhite >= crDark ? "#ffffff" : "#141210";
    const contrast = Math.max(crWhite, crDark);

    const bg1 = rgbToHex(rgb1[0], rgb1[1], rgb1[2]);
    const bg2 = rgbToHex(rgb2[0], rgb2[1], rgb2[2]);
    const border = rgbToHex(rgbAccent[0], rgbAccent[1], rgbAccent[2]);
    const glow = `rgba(${rgbAccent[0]}, ${rgbAccent[1]}, ${rgbAccent[2]}, 0.44)`;
    const pattern = buildProceduralPatternDataUri(rank, hue, border);

    return {
      tier: 5,
      isProcedural: true,
      rank,
      hue,
      bg1,
      bg2,
      fg,
      border,
      glow,
      pattern,
      contrast: Number(contrast.toFixed(2))
    };
  }

  // ---------- 3. SPECIAL TILE ORIGINAL INLINE SVG ARTWORK ----------
  const SPECIAL_TILE_SVGS = {
    blackhole: `<svg class="tile-special-svg tile-svg-blackhole" viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <radialGradient id="bhCore" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#02030a"/>
          <stop offset="56%" stop-color="#09071d"/>
          <stop offset="78%" stop-color="#6d28d9"/>
          <stop offset="100%" stop-color="#c084fc" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <circle cx="32" cy="32" r="28" fill="url(#bhCore)"/>
      <ellipse cx="32" cy="32" rx="25" ry="9" transform="rotate(-24 32 32)" fill="none" stroke="#e9d5ff" stroke-width="2" stroke-opacity="0.88"/>
      <ellipse cx="32" cy="32" rx="21" ry="6.5" transform="rotate(-24 32 32)" fill="none" stroke="#818cf8" stroke-width="1.3" stroke-opacity="0.72" stroke-dasharray="5 3"/>
      <circle cx="32" cy="32" r="11" fill="#03020a" stroke="#c084fc" stroke-width="1.8"/>
      <circle cx="32" cy="32" r="16" fill="none" stroke="#a855f7" stroke-width="1" stroke-opacity="0.45" stroke-dasharray="3 4"/>
      <path d="M32 6 L34 15 L32 13 L30 15 Z M32 58 L30 49 L32 51 L34 49 Z" fill="#f5d0fe" fill-opacity="0.8"/>
    </svg>`,
    wildcard: `<svg class="tile-special-svg tile-svg-wildcard" viewBox="0 0 64 64" aria-hidden="true">
      <polygon points="32,6 56,32 32,58 8,32" fill="none" stroke="#ffffff" stroke-width="2" stroke-opacity="0.65"/>
      <polygon points="32,12 48,32 32,52 16,32" fill="#ffffff" fill-opacity="0.18" stroke="#fef08a" stroke-width="1.6"/>
      <polygon points="32,16 36.5,27.5 48,32 36.5,36.5 32,48 27.5,36.5 16,32 27.5,27.5" fill="#ffffff"/>
      <circle cx="32" cy="32" r="3.5" fill="#ec4899"/>
    </svg>`,
    obstacle: `<svg class="tile-special-svg tile-svg-obstacle" viewBox="0 0 64 64" aria-hidden="true">
      <polygon points="14,10 50,10 56,18 56,48 48,54 16,54 8,46 8,18" fill="none" stroke="#cbd5e1" stroke-width="2" stroke-opacity="0.34"/>
      <polygon points="20,18 44,18 48,24 48,40 42,46 22,46 16,40 16,24" fill="#0f172a" fill-opacity="0.36" stroke="#94a3b8" stroke-width="1.4" stroke-opacity="0.48"/>
      <path d="M23 23 L41 41 M41 23 L23 41" stroke="#e2e8f0" stroke-width="2.4" stroke-linecap="round" stroke-opacity="0.62"/>
    </svg>`,
    frostOverlay: `<svg class="tile-fx-svg tile-fx-ice" viewBox="0 0 64 64" aria-hidden="true">
      <path d="M4 18 L14 8 L22 10 M60 18 L50 8 L42 10 M4 46 L14 56 L22 54 M60 46 L50 56 L42 54" fill="none" stroke="#e0f2fe" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.9"/>
      <path d="M8 8 L18 18 M56 8 L46 18 M8 56 L18 46 M56 56 L46 46" stroke="#7dd3fc" stroke-width="1.4" stroke-opacity="0.8"/>
      <polygon points="32,3 35,8 32,12 29,8" fill="#bae6fd" fill-opacity="0.85"/>
    </svg>`,
    goldOverlay: `<svg class="tile-fx-svg tile-fx-gold" viewBox="0 0 64 64" aria-hidden="true">
      <path d="M8 16 L8 8 L16 8 M48 8 L56 8 L56 16 M8 48 L8 56 L16 56 M48 56 L56 56 L56 48" fill="none" stroke="#fef9c3" stroke-width="2.4" stroke-linecap="round"/>
      <polygon points="53,11 55,14 58,16 55,18 53,21 51,18 48,16 51,14" fill="#fffbeb"/>
    </svg>`,
    fogOverlay: `<svg class="tile-fx-svg tile-fx-fog" viewBox="0 0 64 64" aria-hidden="true">
      <polygon points="32,8 56,32 32,56 8,32" fill="none" stroke="#cbd5e1" stroke-width="1.5" stroke-opacity="0.28" stroke-dasharray="4 3"/>
      <circle cx="32" cy="32" r="18" fill="none" stroke="#94a3b8" stroke-width="1" stroke-opacity="0.22"/>
    </svg>`
  };

  function applyTileArt(tileEl, innerEl, tile, opts = {}) {
    if (!tileEl || !innerEl || !tile) return;
    const val = Number(tile.value || 0);
    const fogHidden = Boolean(opts.fogHidden);
    const isFib = opts.gameMode === "fibonacci";
    const cbMode = Boolean(opts.cbMode);
    const frozen = (tile.frozenTurns || 0) > 0;
    const golden = (tile.goldenTurns || 0) > 0;

    // 1. Compute tier & procedural signature
    const info = val > 0 ? computeProceduralTileStyle(val, isFib) : { tier: 0, isProcedural: false };
    tileEl.dataset.artTier = String(info.tier || 0);

    // 2. Procedural infinite styling for 16384+ (disabled cleanly under Okabe-Ito cb-mode!)
    if (info.isProcedural && !fogHidden && !cbMode && !golden) {
      innerEl.classList.add("tile-procedural");
      innerEl.style.setProperty("--proc-bg", info.bg1);
      innerEl.style.setProperty("--proc-bg2", info.bg2);
      innerEl.style.setProperty("--proc-fg", info.fg);
      innerEl.style.setProperty("--proc-border", info.border);
      innerEl.style.setProperty("--proc-glow", info.glow);
      innerEl.style.setProperty("--proc-svg", info.pattern);
    } else if (innerEl.classList.contains("tile-procedural")) {
      innerEl.classList.remove("tile-procedural");
      innerEl.style.removeProperty("--proc-bg");
      innerEl.style.removeProperty("--proc-bg2");
      innerEl.style.removeProperty("--proc-fg");
      innerEl.style.removeProperty("--proc-border");
      innerEl.style.removeProperty("--proc-glow");
      innerEl.style.removeProperty("--proc-svg");
    }

    // 3. Special tile SVG rendering & status overlays (memoized via dataset.artSig to stay 60fps)
    const specialKind = val === -2 ? "blackhole" : val === -3 ? "wildcard" : val === -1 ? "obstacle" : "";
    const fxKind = fogHidden ? "fog" : (frozen ? "frost" : (golden ? "gold" : ""));
    const displayTxt = specialKind
      ? ""
      : (fogHidden ? "?" : (frozen ? `${val}*` : String(val)));
    const sig = `${specialKind}|${fxKind}|${displayTxt}`;
    if (innerEl.dataset.artSig !== sig) {
      innerEl.dataset.artSig = sig;
      if (specialKind) {
        innerEl.innerHTML = SPECIAL_TILE_SVGS[specialKind];
      } else if (fxKind) {
        const ovSvg = fxKind === "frost" ? SPECIAL_TILE_SVGS.frostOverlay
          : fxKind === "gold" ? SPECIAL_TILE_SVGS.goldOverlay
          : SPECIAL_TILE_SVGS.fogOverlay;
        innerEl.innerHTML = `${ovSvg}<span class="tile-val-text">${displayTxt}</span>`;
      } else {
        innerEl.textContent = displayTxt;
      }
    }
  }

  // ---------- 4. 24 ROGUELIKE RELICS — RARITIES & ORIGINAL GEOMETRIC SVGs ----------
  const RARITY_META = {
    common: { zh: "普通", en: "COMMON", color: "#64748b", bg: "rgba(100,116,139,0.13)", border: "#94a3b8" },
    rare:   { zh: "稀有", en: "RARE",   color: "#2563eb", bg: "rgba(37,99,235,0.13)",   border: "#60a5fa" },
    epic:   { zh: "史诗", en: "EPIC",   color: "#7c3aed", bg: "rgba(124,58,237,0.14)",  border: "#a78bfa" },
    mythic: { zh: "神话", en: "MYTHIC", color: "#d97706", bg: "rgba(217,119,6,0.16)",   border: "#f59e0b" }
  };

  function wrapIcon(paths, size = 22, cls = "art-ico") {
    return `<svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
  }

  const ROGUELIKE_RELIC_ART = {
    gold_mult:      { rarity: "rare",   p: '<polygon points="12 2 20 7 20 17 12 22 4 17 4 7"/><path d="M9 15L15 9"/><circle cx="9.5" cy="9.5" r="1.2" fill="currentColor"/><circle cx="14.5" cy="14.5" r="1.2" fill="currentColor"/>' },
    high_spawn:     { rarity: "common", p: '<path d="M12 19V5"/><path d="M6 11l6-6 6 6"/><path d="M5 19h14"/>' },
    purge_small:    { rarity: "common", p: '<circle cx="12" cy="12" r="8" stroke-dasharray="3 2"/><path d="M8 12h8"/><path d="M12 8v8"/>' },
    king_double:    { rarity: "mythic", p: '<path d="M3 17l2-9 5 4 2-6 2 6 5-4 2 9H3z"/><path d="M5 20h14"/>' },
    lucky_boost:    { rarity: "common", p: '<path d="M7 17l5-5 5 5"/><path d="M7 11l5-5 5 5"/>' },
    clear_three:    { rarity: "common", p: '<path d="M4 7h16"/><path d="M7 12h10"/><path d="M10 17h4"/>' },
    burst_15:       { rarity: "rare",   p: '<polygon points="13 2 4 14 11 14 10 22 20 10 13 10 13 2"/>' },
    snake_sort:     { rarity: "epic",   p: '<path d="M4 6h12a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6h12"/><path d="M17 15l3 3-3 3"/>' },
    super_spawn:    { rarity: "epic",   p: '<polygon points="12 3 21 9 12 15 3 9"/><path d="M3 14l9 6 9-6"/>' },
    mirror_twin:    { rarity: "epic",   p: '<rect x="3" y="5" width="7" height="14" rx="1.5"/><rect x="14" y="5" width="7" height="14" rx="1.5"/><path d="M12 3v18" stroke-dasharray="2 2"/>' },
    corner_anchor:  { rarity: "rare",   p: '<path d="M4 11V4h7"/><path d="M15 15L4 4"/><rect x="14" y="14" width="6" height="6" rx="1"/>' },
    midas_touch:    { rarity: "rare",   p: '<polygon points="12 2 15 9 22 12 15 15 12 22 9 15 2 12 9 9"/><circle cx="12" cy="12" r="2.2" fill="currentColor"/>' },
    score_jackpot:  { rarity: "common", p: '<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="3"/><path d="M7 9v6M17 9v6"/>' },
    phoenix_shield: { rarity: "mythic", p: '<path d="M12 2l8 4v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-4z"/><path d="M12 7c2 2.2 2.8 4 2.8 5.5a2.8 2.8 0 0 1-5.6 0C9.2 11 10 9.2 12 7z"/>' },
    combo_frenzy:   { rarity: "epic",   p: '<circle cx="8" cy="12" r="4.5"/><circle cx="16" cy="12" r="4.5"/><path d="M12 4v3M12 17v3"/>' },
    wild_blessing:  { rarity: "mythic", p: '<polygon points="12 2 22 12 12 22 2 12"/><polygon points="12 6.5 14 10 17.5 12 14 14 12 17.5 10 14 6.5 12 10 10" fill="currentColor" stroke="none"/>' },
    quantum_fuse:   { rarity: "epic",   p: '<circle cx="12" cy="12" r="2.5" fill="currentColor"/><ellipse cx="12" cy="12" rx="9" ry="4" transform="rotate(35 12 12)"/><ellipse cx="12" cy="12" rx="9" ry="4" transform="rotate(-35 12 12)"/>' },
    magnet_rally:   { rarity: "rare",   p: '<path d="M6 4v8a6 6 0 0 0 12 0V4"/><path d="M4 4h4v3H4zM16 4h4v3h-4z"/>' },
    gold_blessing:  { rarity: "epic",   p: '<polygon points="12 3 19 8 16 19 8 19 5 8"/><path d="M12 7v8M8 11h8"/>' },
    titan_spawn:    { rarity: "mythic", p: '<polygon points="12 2 21 7 21 17 12 22 3 17 3 7"/><path d="M12 16V8M8.5 11.5L12 8l3.5 3.5"/>' },
    chain_nova:     { rarity: "epic",   p: '<circle cx="12" cy="12" r="3.5"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M19.1 4.9l-2.8 2.8M7.7 16.3l-2.8 2.8"/>' },
    double_shield:  { rarity: "mythic", p: '<path d="M12 2l8 3.5v5.5c0 4.8-3.4 8.2-8 10-4.6-1.8-8-5.2-8-10V5.5L12 2z"/><path d="M12 6.5l4.5 2v3c0 2.7-1.9 4.6-4.5 5.8-2.6-1.2-4.5-3.1-4.5-5.8v-3L12 6.5z"/>' },
    fate_dice:      { rarity: "rare",   p: '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="9" cy="9" r="1.2" fill="currentColor"/><circle cx="15" cy="9" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/><circle cx="9" cy="15" r="1.2" fill="currentColor"/><circle cx="15" cy="15" r="1.2" fill="currentColor"/>' },
    phoenix_ember:  { rarity: "mythic", p: '<path d="M12 2c3.5 4 6 6.8 6 10.5A6 6 0 1 1 6 12.5C6 8.8 8.5 6 12 2z"/><polygon points="12,10 15,14 12,18 9,14" fill="currentColor" stroke="none"/>' }
  };

  function getRelicArt(id) {
    const entry = ROGUELIKE_RELIC_ART[id] || ROGUELIKE_RELIC_ART.gold_mult;
    const meta = RARITY_META[entry.rarity] || RARITY_META.common;
    return {
      id,
      rarity: entry.rarity,
      rarityMeta: meta,
      svg: wrapIcon(entry.p, 22, "relic-art-svg")
    };
  }

  // ---------- 5. 12 TACTICAL ITEMS — ORIGINAL GEOMETRIC SVGs ----------
  const ITEM_ART = {
    clear:       { color: "#dc2626", p: '<path d="M6 6l12 12M18 6L6 18"/>' },
    swap:        { color: "#d97706", p: '<path d="M7 7h11l-3-3M17 17H6l3 3"/>' },
    freeze:      { color: "#0284c7", p: '<path d="M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9"/><circle cx="12" cy="12" r="2.5"/>' },
    double:      { color: "#ca8a04", p: '<path d="M6 15l6-6 6 6"/><path d="M6 19h12"/>' },
    bomb:        { color: "#ea580c", p: '<circle cx="12" cy="12" r="4"/><path d="M12 3v4M12 17v4M3 12h4M17 12h4"/>' },
    clone:       { color: "#9333ea", p: '<rect x="4" y="8" width="10" height="10" rx="2"/><path d="M10 8V6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-2"/>' },
    halve:       { color: "#059669", p: '<circle cx="7" cy="7" r="2.5"/><circle cx="7" cy="17" r="2.5"/><path d="M19 5L9 15M19 19l-6-6"/>' },
    shuffle:     { color: "#2563eb", p: '<path d="M4 7h11a3 3 0 0 1 0 6H9a3 3 0 0 0 0 6h11"/><path d="M17 16l3 3-3 3"/>' },
    purge:       { color: "#475569", p: '<polygon points="4 5 20 5 14 12 14 19 10 17 10 12 4 5"/>' },
    upgrade_all: { color: "#0d9488", p: '<path d="M5 17l7-7 7 7"/><path d="M5 11l7-7 7 7"/>' },
    wild_drop:   { color: "#db2777", p: '<polygon points="12 3 21 12 12 21 3 12"/><circle cx="12" cy="12" r="2.5" fill="currentColor"/>' },
    warp_merge:  { color: "#0891b2", p: '<circle cx="6" cy="12" r="3"/><circle cx="18" cy="12" r="3"/><path d="M9 12h6" stroke-dasharray="2 2"/><path d="M12 6v12"/>' }
  };

  function getItemSvg(kind, size = 15) {
    const entry = ITEM_ART[kind];
    if (!entry) return "";
    return `<span class="item-ico" style="color:${entry.color};">${wrapIcon(entry.p, size, "item-art-svg")}</span>`;
  }

  // ---------- 6. 18 CREATIVE MODES + CORE MODES — SIGNATURE EMBLEMS & ACCENT SYSTEM ----------
  const MODE_ART = {
    normal:     { color: "#8f7a66", p: '<rect x="3" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5"/>' },
    roguelike:  { color: "#d97706", p: '<path d="M12 2l8 4v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-4z"/><polygon points="12,7 15,12 12,17 9,12" fill="currentColor" stroke="none"/>' },
    items:      { color: "#059669", p: '<rect x="3" y="8" width="18" height="12" rx="2"/><path d="M8 8V6a4 4 0 0 1 8 0v2"/><path d="M12 12v4M10 14h4"/>' },
    dual:       { color: "#2563eb", p: '<rect x="2.5" y="5" width="8.5" height="14" rx="1.8"/><rect x="13" y="5" width="8.5" height="14" rx="1.8"/><path d="M6.8 9v6M17.2 9v6"/>' },
    gravity:    { color: "#b45309", p: '<circle cx="12" cy="12" r="9"/><path d="M12 7v10M8 13l4 4 4-4"/>' },
    goal:       { color: "#0f766e", p: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/>' },
    battle:     { color: "#dc2626", p: '<path d="M5 19L19 5M14 5h5v5M5 5l6 6M13 13l6 6"/>' },
    pvp:        { color: "#dc2626", p: '<path d="M5 19L19 5M14 5h5v5M5 5l6 6M13 13l6 6"/>' },
    fibonacci:  { color: "#4f46e5", p: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M14 3v18M14 14h7M14 10h3.5M14 10v4"/>' },
    cube3d:     { color: "#7c3aed", p: '<polygon points="12 2 21 7 21 17 12 22 3 17 3 7"/><path d="M3 7l9 5 9-5M12 12v10"/>' },
    fog:        { color: "#475569", p: '<circle cx="12" cy="12" r="9" stroke-dasharray="3 2"/><path d="M9.5 9.5a2.6 2.6 0 1 1 3.7 2.4c-.8.4-1.2.9-1.2 1.8"/><circle cx="12" cy="17.2" r="0.9" fill="currentColor"/>' },
    fever:      { color: "#ea580c", p: '<path d="M12 2c3.5 4 6 7 6 10.8A6 6 0 1 1 6 12.8C6 9 8.5 6 12 2z"/><path d="M12 10.5c1.5 1.8 2 3 2 4a2 2 0 1 1-4 0c0-1 .5-2.2 2-4z"/>' },
    mirror:     { color: "#9333ea", p: '<path d="M12 3v18" stroke-dasharray="2.5 2"/><polygon points="3 7 9 12 3 17"/><polygon points="21 7 15 12 21 17"/>' },
    icemelt:    { color: "#0284c7", p: '<path d="M12 2v20M3.3 7l17.4 10M20.7 7L3.3 17"/><polygon points="12 8 15.5 10 15.5 14 12 16 8.5 14 8.5 10"/>' },
    blackhole:  { color: "#6d28d9", p: '<circle cx="12" cy="12" r="4" fill="currentColor"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(-25 12 12)"/><circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/>' },
    chainsurge: { color: "#0284c7", p: '<polygon points="13 2 4 14 11 14 10 22 20 10 13 10 13 2"/>' },
    goldenrush: { color: "#ca8a04", p: '<polygon points="12 2 20 8 16 20 8 20 4 8"/><path d="M4 8h16M12 2l-2 6 2 12 2-12-2-6"/>' },
    quantum:    { color: "#0891b2", p: '<circle cx="12" cy="12" r="2.2" fill="currentColor"/><ellipse cx="12" cy="12" rx="9.5" ry="4" transform="rotate(35 12 12)"/><ellipse cx="12" cy="12" rx="9.5" ry="4" transform="rotate(-35 12 12)"/>' },
    magnet:     { color: "#4f46e5", p: '<path d="M6 4v8a6 6 0 0 0 12 0V4"/><path d="M4 4h4v3.5H4zM16 4h4v3.5h-4z"/>' },
    wildcard:   { color: "#db2777", p: '<polygon points="12 2 22 12 12 22 2 12"/><polygon points="12 6.5 14 10 17.5 12 14 14 12 17.5 10 14 6.5 12 10 10" fill="currentColor" stroke="none"/>' },
    daily:      { color: "#c2410c", p: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>' },
    blitz:      { color: "#dc2626", p: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>' },
    speeddeath: { color: "#be123c", p: '<path d="M13 2L4 14h7l-1 8 10-12h-7l0-8z"/>' },
    master:     { color: "#334155", p: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>' },
    obstacle:   { color: "#475569", p: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 8l8 8M16 8l-8 8"/>' },
    endgame:    { color: "#0f766e", p: '<circle cx="12" cy="12" r="9"/><path d="M9 12l2 2 4-4"/>' }
  };

  function getModeArt(mode) {
    return MODE_ART[mode] || MODE_ART.normal;
  }

  function getModeIconHtml(mode, size = 18) {
    const m = getModeArt(mode);
    return `<span class="mode-art-badge" style="--mode-accent:${m.color};">${wrapIcon(m.p, size, "mode-art-svg")}</span>`;
  }

  // ---------- 7. 6 PLAYER TIER RANK CRESTS & PODIUM MEDALS ----------
  const RANK_CRESTS = [
    { key: "rookie",   color: "#78716c", bg: "#f5f5f4", inner: '<circle cx="12" cy="12" r="3.5"/>' },
    { key: "bronze",   color: "#b45309", bg: "#fef3c7", inner: '<polygon points="12,7 16,12 12,17 8,12"/>' },
    { key: "silver",   color: "#475569", bg: "#f1f5f9", inner: '<polygon points="12,6 17,11 15,17 9,17 7,11"/>' },
    { key: "gold",     color: "#ca8a04", bg: "#fef9c3", inner: '<polygon points="12,5.5 14,10 18.5,10.5 15,13.5 16,18 12,15.5 8,18 9,13.5 5.5,10.5 10,10" fill="currentColor" stroke="none"/>' },
    { key: "diamond",  color: "#0284c7", bg: "#e0f2fe", inner: '<polygon points="12,5 18,12 12,19 6,12"/><polygon points="12,8.5 15,12 12,15.5 9,12" fill="currentColor" stroke="none"/>' },
    { key: "master",   color: "#7c3aed", bg: "#ede9fe", inner: '<path d="M6.5 16L8 9l4 3 4-3 1.5 7H6.5z" fill="currentColor" stroke="none"/><circle cx="12" cy="7" r="1.4" fill="currentColor"/>' }
  ];

  function getRankCrestSvg(tierIndex, size = 24) {
    const idx = Math.max(0, Math.min(RANK_CRESTS.length - 1, Number(tierIndex || 0)));
    const c = RANK_CRESTS[idx];
    return `<svg class="rank-crest-svg" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">`
      + `<path d="M12 2l8.5 3.6v6.2c0 5.1-3.6 8.8-8.5 10.4-4.9-1.6-8.5-5.3-8.5-10.4V5.6L12 2z" fill="${c.bg}" stroke="${c.color}" stroke-width="1.8"/>`
      + `<g fill="none" stroke="${c.color}" stroke-width="1.6" stroke-linejoin="round" style="color:${c.color}">${c.inner}</g>`
      + `</svg>`;
  }

  function getPodiumMedalSvg(rank, size = 18) {
    const pal = rank === 1
      ? { fill: "#facc15", stroke: "#a16207", text: "#713f12" }
      : rank === 2
        ? { fill: "#e2e8f0", stroke: "#475569", text: "#1e293b" }
        : { fill: "#fdba74", stroke: "#9a3412", text: "#7c2d12" };
    return `<svg class="podium-medal-svg" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true">`
      + `<polygon points="12,2 21,7 21,17 12,22 3,17 3,7" fill="${pal.fill}" stroke="${pal.stroke}" stroke-width="1.8"/>`
      + `<text x="12" y="16" text-anchor="middle" font-family="'Segoe UI',system-ui,sans-serif" font-size="11.5" font-weight="900" fill="${pal.text}">${rank}</text>`
      + `</svg>`;
  }

  return {
    computeProceduralTileStyle,
    applyTileArt,
    SPECIAL_TILE_SVGS,
    RARITY_META,
    ROGUELIKE_RELIC_ART,
    getRelicArt,
    ITEM_ART,
    getItemSvg,
    MODE_ART,
    getModeArt,
    getModeIconHtml,
    RANK_CRESTS,
    getRankCrestSvg,
    getPodiumMedalSvg
  };
});
