/* Decoupled 2048 Avatar System: 12 Handcrafted Vector Presets + Safe Custom Image Cropper.
 * Zero external CDN dependencies — works 100% offline & smoothly in China.
 */
(function (root) {
  "use strict";

  const AVATAR_PRESETS = [
    { id: "tile2048", label: "2048", labelEn: "2048", bg: "linear-gradient(135deg,#f59e0b,#d97706)", svg: '<text x="16" y="20" text-anchor="middle" font-size="9.5" font-weight="900" fill="#fff">2048</text>' },
    { id: "cat", label: "橘猫", labelEn: "Cat", bg: "linear-gradient(135deg,#fb923c,#ea580c)", svg: '<path d="M7 11l3-5 3 3h6l3-3 3 5v7a8 8 0 0 1-18 0z" fill="#fff3e0"/><circle cx="12.5" cy="16" r="1.5" fill="#7c2d12"/><circle cx="19.5" cy="16" r="1.5" fill="#7c2d12"/><path d="M14.5 19.5q1.5 1.5 3 0" stroke="#7c2d12" stroke-width="1.5" fill="none" stroke-linecap="round"/>' },
    { id: "fox", label: "赤狐", labelEn: "Fox", bg: "linear-gradient(135deg,#f97316,#b91c1c)", svg: '<path d="M6 9l5 3h10l5-3-2 11-8 5-8-5z" fill="#ffedd5"/><circle cx="12.5" cy="16" r="1.4" fill="#431407"/><circle cx="19.5" cy="16" r="1.4" fill="#431407"/><polygon points="16,21 14,19 18,19" fill="#431407"/>' },
    { id: "panda", label: "熊猫", labelEn: "Panda", bg: "linear-gradient(135deg,#10b981,#047857)", svg: '<circle cx="9.5" cy="10" r="3" fill="#18181b"/><circle cx="22.5" cy="10" r="3" fill="#18181b"/><circle cx="16" cy="17" r="8.5" fill="#fff"/><ellipse cx="12.5" cy="16.5" rx="2.2" ry="2.7" fill="#18181b"/><ellipse cx="19.5" cy="16.5" rx="2.2" ry="2.7" fill="#18181b"/><circle cx="12.8" cy="16" r="0.8" fill="#fff"/><circle cx="19.2" cy="16" r="0.8" fill="#fff"/><ellipse cx="16" cy="20" rx="1.6" ry="1.1" fill="#18181b"/>' },
    { id: "shiba", label: "柴犬", labelEn: "Shiba", bg: "linear-gradient(135deg,#eab308,#ca8a04)", svg: '<path d="M8 12l2-5 4 3h4l4-3 2 5v6a8 8 0 0 1-16 0z" fill="#fef08a"/><circle cx="12.5" cy="16.5" r="1.4" fill="#422006"/><circle cx="19.5" cy="16.5" r="1.4" fill="#422006"/><ellipse cx="16" cy="19.5" rx="2" ry="1.3" fill="#422006"/>' },
    { id: "rabbit", label: "玉兔", labelEn: "Rabbit", bg: "linear-gradient(135deg,#f472b6,#db2777)", svg: '<ellipse cx="12" cy="9" rx="2.3" ry="5.5" fill="#fff"/><ellipse cx="20" cy="9" rx="2.3" ry="5.5" fill="#fff"/><circle cx="16" cy="19" r="7.5" fill="#fff"/><circle cx="13" cy="18" r="1.3" fill="#831843"/><circle cx="19" cy="18" r="1.3" fill="#831843"/><circle cx="16" cy="20.5" r="1" fill="#f43f5e"/>' },
    { id: "owl", label: "智鸮", labelEn: "Owl", bg: "linear-gradient(135deg,#6366f1,#4338ca)", svg: '<circle cx="16" cy="17" r="8.5" fill="#e0e7ff"/><circle cx="12.5" cy="15.5" r="3" fill="#fff"/><circle cx="19.5" cy="15.5" r="3" fill="#fff"/><circle cx="12.5" cy="15.5" r="1.4" fill="#1e1b4b"/><circle cx="19.5" cy="15.5" r="1.4" fill="#1e1b4b"/><polygon points="16,20.5 14.3,18 17.7,18" fill="#f59e0b"/>' },
    { id: "astronaut", label: "宇航员", labelEn: "Astronaut", bg: "linear-gradient(135deg,#0f172a,#1d4ed8)", svg: '<circle cx="16" cy="16" r="9" fill="#f8fafc"/><rect x="10" y="12" width="12" height="7.5" rx="3.5" fill="#0ea5e9"/><path d="M12 14.5h3" stroke="#bae6fd" stroke-width="1.5" stroke-linecap="round"/>' },
    { id: "crown", label: "皇冠", labelEn: "Crown", bg: "linear-gradient(135deg,#fde047,#ca8a04)", svg: '<path d="M6 22L8 11l5 5 3-7 3 7 5-5 2 11z" fill="#fff" stroke="#a16207" stroke-width="1.2" stroke-linejoin="round"/>' },
    { id: "gem", label: "晶钻", labelEn: "Gem", bg: "linear-gradient(135deg,#22d3ee,#0284c7)", svg: '<polygon points="16,6 25,13 16,26 7,13" fill="#e0f2fe" stroke="#0369a1" stroke-width="1.2"/><polyline points="7,13 25,13" stroke="#0369a1" stroke-width="1"/>' },
    { id: "flame", label: "烈焰", labelEn: "Flame", bg: "linear-gradient(135deg,#ef4444,#991b1b)", svg: '<path d="M16 6c4 5 7 8 7 13a7 7 0 0 1-14 0c0-3 2-6 4-8 0 2 1 3 2 3-1-3 0-6 1-8z" fill="#fef08a"/>' },
    { id: "sakura", label: "樱花", labelEn: "Sakura", bg: "linear-gradient(135deg,#fbcfe8,#ec4899)", svg: '<circle cx="16" cy="10" r="3.6" fill="#fff"/><circle cx="22" cy="14.5" r="3.6" fill="#fff"/><circle cx="19.5" cy="21" r="3.6" fill="#fff"/><circle cx="12.5" cy="21" r="3.6" fill="#fff"/><circle cx="10" cy="14.5" r="3.6" fill="#fff"/><circle cx="16" cy="16" r="2.4" fill="#f472b6"/>' }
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
    return `<span class="user-avatar-badge" style="width:${px}px;height:${px}px;background:${preset.bg};" title="${ttl}"><svg viewBox="0 0 32 32" width="${px}" height="${px}" aria-hidden="true">${preset.svg}</svg></span>`;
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
