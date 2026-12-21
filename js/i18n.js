/* Decoupled Bilingual Dictionary (ZH / EN) for 2048 Platform.
 * Shared between browser UI (index.html) and Node.js automated tests.
 */
(function (root) {
  "use strict";

  const I18N_MAP = {
    en: {
      langBtn: "中文",
      switchAccount: "Sign In / Switch",
      sub: "Merge matching tiles with unlimited ceiling",
      statBestScore: "Best Score",
      statBestTile: "Max Tile",
      statGames: "Games",
      backHome: "← Home",
      newGame: "New Game",
      hint: "Hint",
      undo: "Undo",
      save: "Save",
      share: "Share",
      lb: "Rank",
      m_classic: "Classic 2048",
      m_classic_desc: "Standard 4×4 · Choose Ranked or Assist at start",
      m_daily: "Daily Challenge",
      m_daily_desc: "Global same-seed daily run · Pure manual daily leaderboard",
      m_master: "Master Sizes",
      m_master_desc: "3×3 tight grid · 5×5 / 6×6 mega boards",
      m_obstacle: "Obstacle Mode",
      m_obstacle_desc: "Fixed stone blocks on board · Strategic routing",
      m_endgame: "Endgame Puzzles",
      m_endgame_desc: "6 curated puzzles + Community Workshop levels",
      m_speed: "Speed-Death",
      m_speed_desc: "Fill the board & lose in the fewest possible moves",
      m_arcade: "Arcade Hub · 12 Modes",
      m_arcade_desc: "Roguelike · Items · Fog · Fever · Mirror · Ice Melt · Dual · Gravity · Goal · 1v1 PvP · Fib · 3D",
      m_custom: "Custom Sandbox",
      m_custom_desc: "Tune 3×3–6×6 size, spawn-4 rate, obstacles & custom board",
      skinBarTitle: "Themes (12 Presets + Custom Upload)",
      dockRank: "Rank",
      dockSpectate: "Spectate",
      dockFriends: "Friends",
      dockStats: "Stats",
      dockSave: "Saves",
      footerAch: "Badges",
      footerReplay: "Replays",
      footerSupport: "Support",
      scoreLabel: "SCORE",
      bestLabel: "BEST",
      lbTabNormal: "Classic Rank",
      lbTabDaily: "Daily Rank",
      lbTabSpeed: "Speed-Death",
      lbSubmitBtn: "Submit Score",
      statsBtn: "Stats",
      skinBtn: "Skins",
      achBtn: "Badges",
      replayBtn: "Replay",
      friendsBtn: "Friends",
      liveBtn: "Spectate",
      supportBtn: "Support",
      syncBtn: "Sync",
      gameOverTitle: "Game Over",
      tryAgainBtn: "Play Again",
      dailyCalTitle: "Daily Calendar"
    },
    zh: {
      langBtn: "EN",
      switchAccount: "登录 / 切换",
      sub: "合并相同数字，合成不设上限",
      statBestScore: "历史最高分",
      statBestTile: "历史最高块",
      statGames: "常规对局",
      backHome: "← 主页",
      newGame: "新游戏",
      hint: "提示",
      undo: "撤销",
      save: "存档",
      share: "分享",
      lb: "排行",
      m_classic: "经典模式",
      m_classic_desc: "标准 4×4 玩法 · 开局可选纯手打冲榜或开启辅助功能",
      m_daily: "每日挑战",
      m_daily_desc: "全球同随机种子 · 纯手打冲击今日专属榜单",
      m_master: "大师模式",
      m_master_desc: "3×3 极限微盘 · 5×5 / 6×6 巨盘",
      m_obstacle: "障碍模式",
      m_obstacle_desc: "棋盘内置固定障碍块，策略突围",
      m_endgame: "残局模式",
      m_endgame_desc: "6 大精选残局关卡与社区工坊，达成目标通关",
      m_speed: "极速死局",
      m_speed_desc: "用最少步数把棋盘填满死掉",
      m_arcade: "创意工坊 · 12 大扩展玩法",
      m_arcade_desc: "肉鸽15遗物 · 8大道具 · 迷雾盲棋 · 狂热连击 · 镜像反转 · 冰霜裂变 · 双棋盘 · 1v1对战 · 3D立体等",
      m_custom: "自定义模式",
      m_custom_desc: "自由调整 3×3~6×6 尺寸、出 4 概率、障碍块与任意盘面",
      skinBarTitle: "界面皮肤（12 套主题 + 自定义上传）",
      dockRank: "排行",
      dockSpectate: "观战",
      dockFriends: "好友",
      dockStats: "统计",
      dockSave: "存档",
      footerAch: "成就",
      footerReplay: "回放库",
      footerSupport: "客服 / 反馈",
      scoreLabel: "分数",
      bestLabel: "最高分",
      lbTabNormal: "常规高分榜",
      lbTabDaily: "今日挑战榜",
      lbTabSpeed: "极速死局榜",
      lbSubmitBtn: "提交当前成绩",
      statsBtn: "统计",
      skinBtn: "皮肤",
      achBtn: "成就",
      replayBtn: "回放",
      friendsBtn: "好友",
      liveBtn: "观战",
      supportBtn: "客服",
      syncBtn: "同步",
      gameOverTitle: "游戏结束",
      tryAgainBtn: "再来一局",
      dailyCalTitle: "每日挑战日历"
    }
  };

  const ID_BINDINGS = [
    ["langToggleBtn", "langBtn"],
    ["homeSwitchAccountBtn", "switchAccount"],
    ["backHomeBtn", "backHome"],
    ["restartBtn", "newGame"],
    ["hintBtn", "hint"],
    ["undoBtn", "undo"],
    ["saveBtn", "save"],
    ["shareBtn", "share"],
    ["lbBtn", "lb"],
    ["lbTabNormal", "lbTabNormal"],
    ["lbTabDaily", "lbTabDaily"],
    ["lbTabSpeed", "lbTabSpeed"],
    ["lbSubmitBtn", "lbSubmitBtn"],
    ["statsBtn", "statsBtn"],
    ["skinBtn", "skinBtn"],
    ["achBtn", "achBtn"],
    ["replayBtn", "replayBtn"],
    ["friendsBtn", "friendsBtn"],
    ["liveBtn", "liveBtn"],
    ["supportBtn", "supportBtn"],
    ["syncBtn", "syncBtn"],
    ["gameSpectateBtn", "dockSpectate"],
    ["gameReplayBtn", "replayBtn"],
    ["homeAchBtn", "footerAch"],
    ["homeReplayBtn", "footerReplay"],
    ["homeChatBtn", "footerSupport"],
    ["tryAgainBtn", "tryAgainBtn"]
  ];

  function applyLangToDOM(lang) {
    const code = lang === "en" ? "en" : "zh";
    const dict = I18N_MAP[code];
    if (typeof document === "undefined") return code;
    document.documentElement.lang = code === "en" ? "en" : "zh-CN";
    const sub = document.querySelector(".home-sub");
    if (sub && dict.sub) sub.textContent = dict.sub;
    for (const [id, key] of ID_BINDINGS) {
      const el = document.getElementById(id);
      if (el && dict[key]) el.textContent = dict[key];
    }
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.textContent = dict[k];
    });
    return code;
  }

  const api = { I18N_MAP, ID_BINDINGS, applyLangToDOM };
  root.Game2048I18n = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
