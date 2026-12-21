/* Decoupled Daily Quest Engine & Equipable Honor Title Catalog for 2048 Platform.
 * Deterministic daily quest selection by YYYY-MM-DD; shared between browser UI & Node.js tests.
 */
(function (root) {
  "use strict";

  const QUEST_POOL = [
    { id: "q_moves80", title: "热身走棋", desc: "今日累计有效走棋 80 步", metric: "moves", target: 80, reward: 30 },
    { id: "q_moves200", title: "耐力棋手", desc: "今日累计有效走棋 200 步", metric: "moves", target: 200, reward: 50 },
    { id: "q_tile256", title: "合成 256", desc: "今日任意对局合成 256 方块", metric: "maxTile", target: 256, reward: 35 },
    { id: "q_tile512", title: "合成 512", desc: "今日任意对局合成 512 方块", metric: "maxTile", target: 512, reward: 55 },
    { id: "q_tile1024", title: "千阶挑战", desc: "今日任意对局合成 1024 方块", metric: "maxTile", target: 1024, reward: 80 },
    { id: "q_score3k", title: "三千分达成", desc: "今日单局得分达到 3,000 分", metric: "bestScore", target: 3000, reward: 40 },
    { id: "q_score8k", title: "八千分冲刺", desc: "今日单局得分达到 8,000 分", metric: "bestScore", target: 8000, reward: 70 },
    { id: "q_daily_play", title: "每日同种子打卡", desc: "今日体验 1 局「每日挑战」模式", metric: "dailyPlays", target: 1, reward: 45 },
    { id: "q_arcade_play", title: "创意工坊探索", desc: "今日体验 1 局创意工坊扩展玩法", metric: "arcadePlays", target: 1, reward: 40 },
    { id: "q_merges40", title: "连环合成手", desc: "今日累计完成 40 次合并操作", metric: "merges", target: 40, reward: 35 }
  ];

  const TITLE_CATALOG = [
    { id: "star_player", name: "星海棋手", cost: 40, tier: "tier-silver" },
    { id: "tile_alchemist", name: "方块炼金师", cost: 60, tier: "tier-silver" },
    { id: "weekly_star", name: "赛季周榜先锋", cost: 75, tier: "tier-silver" },
    { id: "aurora_collector", name: "极光收藏家", cost: 90, tier: "tier-gold" },
    { id: "speed_demon", name: "极速破局者", cost: 110, tier: "tier-gold" },
    { id: "rogue_master", name: "肉鸽构筑宗师", cost: 125, tier: "tier-gold" },
    { id: "comeback_king", name: "逆风翻盘王", cost: 140, tier: "tier-gold" },
    { id: "item_tactician", name: "道具战术大师", cost: 160, tier: "tier-gold" },
    { id: "algo_master", name: "算法宗师", cost: 180, tier: "tier-legend" },
    { id: "duel_victor", name: "同种子破关者", cost: 200, tier: "tier-legend" },
    { id: "night_owl", name: "不眠夜行者", cost: 220, tier: "tier-legend" },
    { id: "legend_2048", name: "2048 永恒传说", cost: 300, tier: "tier-legend" }
  ];

  const TITLE_MAP = Object.create(null);
  for (const t of TITLE_CATALOG) TITLE_MAP[t.id] = t;

  function hashDayKey(dayKey) {
    let h = 2166136261 >>> 0;
    const s = "quests-" + String(dayKey || "2026-01-01");
    for (let i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function getDailyQuestsForDay(dayKey) {
    const pool = QUEST_POOL.slice();
    let seed = hashDayKey(dayKey);
    const picked = [];
    for (let i = 0; i < 3 && pool.length > 0; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      const idx = seed % pool.length;
      picked.push(pool.splice(idx, 1)[0]);
    }
    return picked;
  }

  function createEmptyQuestState(dayKey) {
    return {
      dayKey: String(dayKey || ""),
      stars: 0,
      progress: { moves: 0, merges: 0, maxTile: 0, bestScore: 0, dailyPlays: 0, arcadePlays: 0 },
      claimed: {},
      unlockedTitles: [],
      equippedTitle: "",
      lastCheckInDay: "",
      checkInStreak: 0
    };
  }

  function ensureDayReset(qState, dayKey) {
    const base = createEmptyQuestState(dayKey);
    if (!qState || typeof qState !== "object") return base;
    const out = {
      dayKey: String(dayKey || ""),
      stars: Math.max(0, Number(qState.stars || 0)),
      progress: base.progress,
      claimed: {},
      unlockedTitles: Array.isArray(qState.unlockedTitles) ? qState.unlockedTitles.filter(id => Boolean(TITLE_MAP[id])) : [],
      equippedTitle: (qState.equippedTitle && TITLE_MAP[qState.equippedTitle]) ? qState.equippedTitle : "",
      lastCheckInDay: String(qState.lastCheckInDay || ""),
      checkInStreak: Math.max(0, Number(qState.checkInStreak || 0))
    };
    if (qState.dayKey === out.dayKey && qState.progress && typeof qState.progress === "object") {
      for (const k of Object.keys(base.progress)) {
        out.progress[k] = Math.max(0, Number(qState.progress[k] || 0));
      }
      if (qState.claimed && typeof qState.claimed === "object") {
        out.claimed = Object.assign({}, qState.claimed);
      }
    }
    return out;
  }

  function recordQuestProgress(qState, dayKey, patch) {
    const st = ensureDayReset(qState, dayKey);
    const p = patch || {};
    if (p.addMoves) st.progress.moves += Number(p.addMoves) || 0;
    if (p.addMerges) st.progress.merges += Number(p.addMerges) || 0;
    if (p.addDailyPlays) st.progress.dailyPlays += Number(p.addDailyPlays) || 0;
    if (p.addArcadePlays) st.progress.arcadePlays += Number(p.addArcadePlays) || 0;
    if (p.maxTile && p.maxTile > st.progress.maxTile) st.progress.maxTile = Number(p.maxTile);
    if (p.score && p.score > st.progress.bestScore) st.progress.bestScore = Number(p.score);

    const newlyCompleted = [];
    for (const q of getDailyQuestsForDay(dayKey)) {
      if (st.claimed[q.id]) continue;
      if ((st.progress[q.metric] || 0) >= q.target) {
        st.claimed[q.id] = true;
        st.stars += q.reward;
        newlyCompleted.push(q);
      }
    }
    return { state: st, newlyCompleted };
  }

  const CHECKIN_REWARDS = [15, 20, 25, 30, 40, 50, 100];

  function prevDayKey(dayKey) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(dayKey || ""));
    if (!m) return "";
    const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) - 1));
    return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-${String(d.getUTCDate()).padStart(2, "0")}`;
  }

  function claimDailyCheckIn(qState, dayKey) {
    const st = ensureDayReset(qState, dayKey);
    if (st.lastCheckInDay === st.dayKey) {
      return { state: st, ok: false, reward: 0, streak: st.checkInStreak };
    }
    const isConsecutive = st.lastCheckInDay && st.lastCheckInDay === prevDayKey(st.dayKey);
    st.checkInStreak = isConsecutive ? (st.checkInStreak + 1) : 1;
    st.lastCheckInDay = st.dayKey;
    const reward = CHECKIN_REWARDS[(st.checkInStreak - 1) % CHECKIN_REWARDS.length];
    st.stars += reward;
    return { state: st, ok: true, reward, streak: st.checkInStreak };
  }

  const api = {
    QUEST_POOL,
    TITLE_CATALOG,
    TITLE_MAP,
    CHECKIN_REWARDS,
    getDailyQuestsForDay,
    createEmptyQuestState,
    ensureDayReset,
    recordQuestProgress,
    claimDailyCheckIn
  };

  root.Game2048Quests = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
