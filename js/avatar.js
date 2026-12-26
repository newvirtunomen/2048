/**
 * 2048 Arena — v15.0 Geometric Medallion Avatar System
 * Unified Modern Geometric medallions across all 12 preset IDs.
 * 100% API-compatible: { AVATAR_PRESETS, PRESET_MAP, isValidAvatar, renderAvatarHtml, compressImageFileToAvatar }
 */
(function (root) {
  "use strict";

  const AVATAR_PRESETS = [
    {
      id: "tile2048", label: "经典 2048", labelEn: "Arena Emblem",
      bg: "linear-gradient(145deg,#24201c,#141210)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#f3d078" stroke-opacity="0.45" stroke-width="1.6"/>'
        + '<rect x="11" y="11" width="19" height="19" rx="4.5" fill="#f3ede2"/>'
        + '<rect x="34" y="11" width="19" height="19" rx="4.5" fill="#47413a"/>'
        + '<rect x="11" y="34" width="19" height="19" rx="4.5" fill="#df5933"/>'
        + '<rect x="34" y="34" width="19" height="19" rx="4.5" fill="#e5b32e"/>'
        + '<text x="20.5" y="24.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="11" font-weight="900" fill="#2b2520">2</text>'
        + '<text x="43.5" y="24.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="11" font-weight="900" fill="#f3ede2">0</text>'
        + '<text x="20.5" y="47.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="11" font-weight="900" fill="#fff">4</text>'
        + '<text x="43.5" y="47.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="11" font-weight="900" fill="#181512">8</text>'
        + '<polygon points="32,27 37,32 32,37 27,32" fill="#f8d36a" stroke="#181512" stroke-width="1.5"/>'
    },
    {
      id: "cat", label: "橘猫", labelEn: "Geometric Cat",
      bg: "linear-gradient(135deg,#fef3c7,#f59e0b)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#78350f" stroke-opacity="0.3" stroke-width="1.6"/>'
        + '<polygon points="15,17 26,25 18,34" fill="#b45309"/>'
        + '<polygon points="49,17 38,25 46,34" fill="#b45309"/>'
        + '<polygon points="32,20 48,30 44,48 20,48 16,30" fill="#fffbeb"/>'
        + '<polygon points="32,20 48,30 32,34" fill="#fde68a" fill-opacity="0.55"/>'
        + '<polygon points="24,33 27,36 24,39 21,36" fill="#292524"/>'
        + '<polygon points="40,33 43,36 40,39 37,36" fill="#292524"/>'
        + '<polygon points="32,39 35,43 29,43" fill="#ea580c"/>'
    },
    {
      id: "fox", label: "赤狐", labelEn: "Faceted Fox",
      bg: "linear-gradient(135deg,#ffedd5,#ea580c)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#7c2d12" stroke-opacity="0.3" stroke-width="1.6"/>'
        + '<polygon points="14,14 27,26 16,36" fill="#9a3412"/>'
        + '<polygon points="50,14 37,26 48,36" fill="#9a3412"/>'
        + '<polygon points="16,28 32,20 48,28 32,52" fill="#f97316"/>'
        + '<polygon points="16,28 32,38 32,52" fill="#fff7ed"/>'
        + '<polygon points="48,28 32,38 32,52" fill="#ffedd5"/>'
        + '<circle cx="25" cy="33" r="2.3" fill="#1c1917"/>'
        + '<circle cx="39" cy="33" r="2.3" fill="#1c1917"/>'
        + '<polygon points="32,45 35.5,48.5 32,52 28.5,48.5" fill="#1c1917"/>'
    },
    {
      id: "panda", label: "熊猫", labelEn: "Panda",
      bg: "linear-gradient(135deg,#f1f5f9,#cbd5e1)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#334155" stroke-opacity="0.32" stroke-width="1.6"/>'
        + '<circle cx="19" cy="21" r="7.5" fill="#1e293b"/>'
        + '<circle cx="45" cy="21" r="7.5" fill="#1e293b"/>'
        + '<polygon points="32,16 48,26 46,45 32,52 18,45 16,26" fill="#ffffff"/>'
        + '<polygon points="21,29 29,31 27,39 20,37" fill="#1e293b"/>'
        + '<polygon points="43,29 35,31 37,39 44,37" fill="#1e293b"/>'
        + '<circle cx="25" cy="34" r="1.8" fill="#ffffff"/>'
        + '<circle cx="39" cy="34" r="1.8" fill="#ffffff"/>'
        + '<polygon points="32,39 36,42 32,45 28,42" fill="#0f172a"/>'
    },
    {
      id: "shiba", label: "柴犬", labelEn: "Shiba Inu",
      bg: "linear-gradient(135deg,#fef9c3,#eab308)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#713f12" stroke-opacity="0.3" stroke-width="1.6"/>'
        + '<polygon points="16,16 26,26 16,32" fill="#b45309"/>'
        + '<polygon points="48,16 38,26 48,32" fill="#b45309"/>'
        + '<polygon points="32,19 48,29 45,48 19,48 16,29" fill="#d97706"/>'
        + '<polygon points="32,31 46,38 43,48 21,48 18,38" fill="#fefce8"/>'
        + '<rect x="22" y="29" width="4" height="2" rx="1" fill="#fef08a"/>'
        + '<rect x="38" y="29" width="4" height="2" rx="1" fill="#fef08a"/>'
        + '<circle cx="24.5" cy="35" r="2.2" fill="#1c1917"/>'
        + '<circle cx="39.5" cy="35" r="2.2" fill="#1c1917"/>'
        + '<polygon points="32,38 35.5,41.5 28.5,41.5" fill="#1c1917"/>'
    },
    {
      id: "rabbit", label: "玉兔", labelEn: "Lunar Rabbit",
      bg: "linear-gradient(135deg,#fce7f3,#ec4899)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#831843" stroke-opacity="0.28" stroke-width="1.6"/>'
        + '<polygon points="22,10 28,12 27,31 20,29" fill="#ffffff"/>'
        + '<polygon points="42,10 36,12 37,31 44,29" fill="#ffffff"/>'
        + '<polygon points="23.5,14 26.5,15 26,27 22.5,26" fill="#f9a8d4"/>'
        + '<polygon points="40.5,14 37.5,15 38,27 41.5,26" fill="#f9a8d4"/>'
        + '<polygon points="32,26 47,34 44,50 20,50 17,34" fill="#ffffff"/>'
        + '<circle cx="25" cy="38" r="2.2" fill="#831843"/>'
        + '<circle cx="39" cy="38" r="2.2" fill="#831843"/>'
        + '<polygon points="32,41 34.5,44 29.5,44" fill="#ec4899"/>'
    },
    {
      id: "owl", label: "猫头鹰", labelEn: "Athena Owl",
      bg: "linear-gradient(135deg,#e0e7ff,#4f46e5)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#1e1b4b" stroke-opacity="0.3" stroke-width="1.6"/>'
        + '<polygon points="16,18 27,24 20,34" fill="#312e81"/>'
        + '<polygon points="48,18 37,24 44,34" fill="#312e81"/>'
        + '<polygon points="32,18 47,28 43,50 21,50 17,28" fill="#eef2ff"/>'
        + '<circle cx="25" cy="33" r="6" fill="#312e81"/>'
        + '<circle cx="39" cy="33" r="6" fill="#312e81"/>'
        + '<circle cx="25" cy="33" r="3" fill="#facc15"/>'
        + '<circle cx="39" cy="33" r="3" fill="#facc15"/>'
        + '<polygon points="32,37 36,43 32,47 28,43" fill="#f59e0b"/>'
    },
    {
      id: "astronaut", label: "宇航员", labelEn: "Orbital Pilot",
      bg: "linear-gradient(135deg,#0f172a,#1e3a8a)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#38bdf8" stroke-opacity="0.4" stroke-width="1.6"/>'
        + '<circle cx="14" cy="14" r="1.5" fill="#bae6fd"/><circle cx="51" cy="17" r="1.2" fill="#fde047"/>'
        + '<polygon points="32,13 48,22 48,42 32,51 16,42 16,22" fill="#f8fafc"/>'
        + '<polygon points="21,24 43,24 45,35 39,41 25,41 19,35" fill="#0284c7"/>'
        + '<polygon points="21,24 35,24 27,36 19,35" fill="#38bdf8" fill-opacity="0.55"/>'
        + '<path d="M25 46h14" stroke="#f59e0b" stroke-width="2.5" stroke-linecap="round"/>'
    },
    {
      id: "crown", label: "王冠", labelEn: "Apex Crown",
      bg: "linear-gradient(135deg,#451a03,#1c1917)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#facc15" stroke-opacity="0.45" stroke-width="1.6"/>'
        + '<polygon points="12,44 16,21 26,31 32,15 38,31 48,21 52,44" fill="#facc15"/>'
        + '<polygon points="32,15 38,31 48,21 52,44 32,44" fill="#d97706" fill-opacity="0.45"/>'
        + '<rect x="13" y="45" width="38" height="6" rx="2.5" fill="#fde047"/>'
        + '<polygon points="32,27 35,32 32,37 29,32" fill="#7c2d12"/>'
    },
    {
      id: "gem", label: "棱镜宝石", labelEn: "Prism Gem",
      bg: "linear-gradient(135deg,#083344,#0c4a6e)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#22d3ee" stroke-opacity="0.45" stroke-width="1.6"/>'
        + '<polygon points="20,16 44,16 53,29 32,52 11,29" fill="#38bdf8"/>'
        + '<polygon points="20,16 44,16 39,29 25,29" fill="#bae6fd"/>'
        + '<polygon points="25,29 39,29 32,52" fill="#0284c7"/>'
        + '<polygon points="11,29 25,29 32,52" fill="#0ea5e9"/>'
        + '<polygon points="44,16 53,29 39,29" fill="#7dd3fc"/>'
    },
    {
      id: "flame", label: "炽焰", labelEn: "Solar Flare",
      bg: "linear-gradient(135deg,#450a0a,#7c2d12)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#fb923c" stroke-opacity="0.45" stroke-width="1.6"/>'
        + '<polygon points="32,10 47,28 43,48 32,54 21,48 17,28" fill="#f97316"/>'
        + '<polygon points="32,19 41,33 38,47 32,51 26,47 23,33" fill="#facc15"/>'
        + '<polygon points="32,30 36,39 32,47 28,39" fill="#fffbeb"/>'
    },
    {
      id: "sakura", label: "几何樱", labelEn: "Origami Sakura",
      bg: "linear-gradient(135deg,#fff1f2,#fda4af)",
      svg: '<rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="#be123c" stroke-opacity="0.28" stroke-width="1.6"/>'
        + '<g transform="translate(32 32)">'
        + '<polygon points="0,-21 7,-8 0,-2 -7,-8" fill="#f43f5e"/>'
        + '<polygon points="0,-21 7,-8 0,-2 -7,-8" transform="rotate(72)" fill="#fb7185"/>'
        + '<polygon points="0,-21 7,-8 0,-2 -7,-8" transform="rotate(144)" fill="#f43f5e"/>'
        + '<polygon points="0,-21 7,-8 0,-2 -7,-8" transform="rotate(216)" fill="#fb7185"/>'
        + '<polygon points="0,-21 7,-8 0,-2 -7,-8" transform="rotate(288)" fill="#f43f5e"/>'
        + '<polygon points="0,-6 6,0 0,6 -6,0" fill="#fef08a"/>'
        + '</g>'
    }
  ];

  const PRESET_MAP = Object.create(null);
  for (const p of AVATAR_PRESETS) PRESET_MAP[p.id] = p;

  const SAFE_IMG_RE = /^data:image\/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=]+$/;

  function isValidAvatar(val) {
    if (!val || typeof val !== "string") return false;
    const s = val.trim();
    if (PRESET_MAP[s]) return true;
    return s.length <= 65536 && SAFE_IMG_RE.test(s);
  }

  function renderAvatarHtml(val, size = 28, lang = "zh") {
    const px = Math.max(18, Math.min(96, Number(size) || 28));
    const s = (typeof val === "string" ? val.trim() : "") || "tile2048";
    if (s.length <= 65536 && SAFE_IMG_RE.test(s)) {
      return `<span class="user-avatar-badge" style="width:${px}px;height:${px}px;"><img src="${s}" alt="avatar" loading="lazy" /></span>`;
    }
    const preset = PRESET_MAP[s] || PRESET_MAP.tile2048;
    const isEnLike = lang && lang !== "zh" && lang !== "zh-TW";
    const ttl = isEnLike ? (preset.labelEn || preset.label) : preset.label;
    return `<span class="user-avatar-badge" style="width:${px}px;height:${px}px;background:${preset.bg};" title="${ttl}"><svg viewBox="0 0 64 64" width="${px}" height="${px}" aria-hidden="true">${preset.svg}</svg></span>`;
  }

  function compressImageFileToAvatar(file, maxSize = 128) {
    return new Promise((resolve, reject) => {
      if (!file || !/^image\/(png|jpeg|jpg|webp|gif)$/i.test(file.type || "")) {
        reject(new Error("仅支持 PNG / JPG / WebP 图片"));
        return;
      }
      if (Number(file.size || 0) > 10 * 1024 * 1024) {
        reject(new Error("图片体积超过 10 MB，请选择更小的图片"));
        return;
      }
      const reader = new FileReader();
      reader.onerror = () => reject(new Error("读取图片失败"));
      reader.onload = () => {
        const img = new Image();
        img.onerror = () => reject(new Error("图片格式损坏"));
        img.onload = () => {
          const canvas = document.createElement("canvas");
          canvas.width = maxSize;
          canvas.height = maxSize;
          const ctx = canvas.getContext("2d");
          const side = Math.min(img.width, img.height);
          const sx = (img.width - side) / 2;
          const sy = (img.height - side) / 2;
          ctx.drawImage(img, sx, sy, side, side, 0, 0, maxSize, maxSize);
          let out = canvas.toDataURL("image/webp", 0.82);
          if (!out.startsWith("data:image/webp")) {
            out = canvas.toDataURL("image/jpeg", 0.82);
          }
          if (out.length > 62000) {
            out = canvas.toDataURL("image/jpeg", 0.65);
          }
          if (out.length > 65000) {
            reject(new Error("图片压缩后仍过大，请换一张小图"));
            return;
          }
          resolve(out);
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  }

  const api = { AVATAR_PRESETS, PRESET_MAP, isValidAvatar, renderAvatarHtml, compressImageFileToAvatar };
  root.Game2048Avatar = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
