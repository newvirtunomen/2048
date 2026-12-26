"""Autonomous AI Exhibition Bot Arena for 2048 Live Spectate Lobby.

Design principles:
- Transparent & honest: every bot room carries explicit `isBot: True` and a clear
  `AI BOT` badge. Bots NEVER submit to human leaderboards, NEVER fake user counts,
  NEVER post fake community messages, and NEVER inflate human analytics.
- Genuine 2048 play: each bot runs a real 4x4 board with authentic slide/merge/spawn
  rules and a distinct heuristic strategy so spectators can watch, learn, and cheer 24/7.
"""

import datetime
import math
import random
import threading
import time
import uuid

LIVE_VIEWER_TTL = 25.0
DIR_ARROWS = ("↑", "→", "↓", "←")

SNAKE_WEIGHTS = (
    (65536, 32768, 16384, 8192),
    (512, 1024, 2048, 4096),
    (256, 128, 64, 32),
    (2, 4, 8, 16),
)

BOT_PROFILES = [
    {
        "roomId": "bot_alpha",
        "name": "Alpha-2048",
        "mode": "normal",
        "botStyle": "Snake-Corner AI",
        "botStyleZh": "蛇形冲榜 AI",
        "strategy": "snake",
        "interval": 1.10,
        "replies": [
            "收到加油！正在保持蛇形单调链 🐍",
            "谢谢围观！目标稳步冲击 2048 🚀",
            "角落锚定中，尽量不破坏大数结构！",
        ],
    },
    {
        "roomId": "bot_corner",
        "name": "Corner-Sage",
        "mode": "normal",
        "botStyle": "Monotonic AI",
        "botStyleZh": "稳健单调 AI",
        "strategy": "monotonic",
        "interval": 1.45,
        "replies": [
            "稳字当头，每步优先保空格 ✨",
            "感谢喝彩！正在评估平滑度与合并机会。",
            "慢工出细活，继续稳扎稳打！",
        ],
    },
    {
        "roomId": "bot_blitz",
        "name": "Blitz-Bot",
        "mode": "blitz",
        "botStyle": "Fast Merge AI",
        "botStyleZh": "极速连合 AI",
        "strategy": "greedy",
        "interval": 0.85,
        "replies": [
            "⚡ 全速推进中！能合就合绝不犹豫！",
            "谢谢打气！连击提速冲高分 🔥",
            "⚡ 闪电节奏拉满，看我速刷连合！",
        ],
    },
    {
        "roomId": "bot_reaper",
        "name": "Speed-Reaper",
        "mode": "speeddeath",
        "botStyle": "Anti-2048 AI",
        "botStyleZh": "反2048速死 AI",
        "strategy": "anti",
        "interval": 1.30,
        "replies": [
            "💀 反向思维：尽量避开合并，挑战最少步数死局！",
            "谢谢围观！正在制造完美棋盘锁死格局 🧩",
            "💀 每一个空格都是我的对手，极限封盘中！",
        ],
    },
]


def _slide_row_left(row):
    nums = [v for v in row if v > 0]
    out = []
    gained = 0
    merges = 0
    i = 0
    n = len(nums)
    while i < n:
        if i + 1 < n and nums[i] == nums[i + 1]:
            merged = nums[i] * 2
            out.append(merged)
            gained += merged
            merges += 1
            i += 2
        else:
            out.append(nums[i])
            i += 1
    while len(out) < 4:
        out.append(0)
    return out, gained, merges


def _transpose(grid):
    return [[grid[r][c] for r in range(4)] for c in range(4)]


def _reverse_rows(grid):
    return [list(reversed(row)) for row in grid]


def apply_move(grid, direction):
    """Direction: 0=Up, 1=Right, 2=Down, 3=Left. Returns (new_grid, moved, gained, merges)."""
    if direction == 0:
        work = _transpose(grid)
    elif direction == 1:
        work = _reverse_rows(grid)
    elif direction == 2:
        work = _reverse_rows(_transpose(grid))
    else:
        work = [row[:] for row in grid]

    total_gained = 0
    total_merges = 0
    slid = []
    for row in work:
        nr, g, m = _slide_row_left(row)
        slid.append(nr)
        total_gained += g
        total_merges += m

    if direction == 0:
        res = _transpose(slid)
    elif direction == 1:
        res = _reverse_rows(slid)
    elif direction == 2:
        res = _transpose(_reverse_rows(slid))
    else:
        res = slid

    moved = any(res[r][c] != grid[r][c] for r in range(4) for c in range(4))
    return res, moved, total_gained, total_merges


def has_any_moves(grid):
    for r in range(4):
        for c in range(4):
            v = grid[r][c]
            if v == 0:
                return True
            if c + 1 < 4 and grid[r][c + 1] == v:
                return True
            if r + 1 < 4 and grid[r + 1][c] == v:
                return True
    return False


def _eval_snake(grid):
    score = 0.0
    empty = 0
    smooth = 0.0
    for r in range(4):
        for c in range(4):
            v = grid[r][c]
            if v == 0:
                empty += 1
            else:
                score += v * SNAKE_WEIGHTS[r][c]
                lv = math.log2(v)
                if c + 1 < 4 and grid[r][c + 1] > 0:
                    smooth -= abs(lv - math.log2(grid[r][c + 1]))
                if r + 1 < 4 and grid[r + 1][c] > 0:
                    smooth -= abs(lv - math.log2(grid[r + 1][c]))
    return score + empty * 22000.0 + smooth * 4500.0


def _eval_monotonic(grid):
    empty = sum(1 for r in range(4) for c in range(4) if grid[r][c] == 0)
    max_v = max(grid[r][c] for r in range(4) for c in range(4))
    corner_bonus = 18000.0 if grid[0][0] == max_v else 0.0
    mono = 0.0
    for r in range(4):
        for c in range(3):
            if grid[r][c] >= grid[r][c + 1]:
                mono += 400.0
    for c in range(4):
        for r in range(3):
            if grid[r][c] >= grid[r + 1][c]:
                mono += 400.0
    return empty * 6500.0 + corner_bonus + mono


def choose_bot_move(grid, strategy, rng):
    candidates = []
    for d in range(4):
        ng, moved, gained, merges = apply_move(grid, d)
        if not moved:
            continue
        if strategy == "snake":
            val = _eval_snake(ng) + gained * 6.0
            # Light 2-ply lookahead on the best empty cells
            empties = [(r, c) for r in range(4) for c in range(4) if ng[r][c] == 0]
            if empties:
                sample = empties[:4]
                sub_total = 0.0
                for er, ec in sample:
                    ng[er][ec] = 2
                    best_sub = -1e18
                    for d2 in range(4):
                        ng2, m2, g2, _ = apply_move(ng, d2)
                        if m2:
                            s2 = _eval_snake(ng2) + g2 * 4.0
                            if s2 > best_sub:
                                best_sub = s2
                    ng[er][ec] = 0
                    sub_total += (best_sub if best_sub > -1e17 else -1e9)
                val = val * 0.35 + (sub_total / len(sample)) * 0.65
        elif strategy == "monotonic":
            val = _eval_monotonic(ng) + gained * 8.0 + merges * 1200.0
        elif strategy == "greedy":
            empty = sum(1 for r in range(4) for c in range(4) if ng[r][c] == 0)
            val = gained * 25.0 + merges * 1800.0 + empty * 320.0 + rng.random() * 50.0
        elif strategy == "anti":
            # Anti-2048: minimize merges & empty cells, maximize checkerboard friction
            empty = sum(1 for r in range(4) for c in range(4) if ng[r][c] == 0)
            adj_same = 0
            for r in range(4):
                for c in range(4):
                    v = ng[r][c]
                    if v == 0:
                        continue
                    if c + 1 < 4 and ng[r][c + 1] == v:
                        adj_same += 1
                    if r + 1 < 4 and ng[r + 1][c] == v:
                        adj_same += 1
            val = -merges * 5000.0 - adj_same * 1200.0 - empty * 400.0 + rng.random() * 20.0
        else:
            val = rng.random()
        candidates.append((val, d, ng, gained))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0]


class ExhibitionBot:
    def __init__(self, profile, seed_offset=0):
        self.room_id = profile["roomId"]
        self.name = profile["name"]
        self.mode = profile["mode"]
        self.bot_style = profile["botStyle"]
        self.bot_style_zh = profile["botStyleZh"]
        self.strategy = profile["strategy"]
        self.interval = float(profile["interval"])
        self.replies = list(profile.get("replies") or [])
        self.rng = random.Random(int(time.time() * 1000) ^ (seed_offset * 2654435761))
        self.viewers = {}
        self.cheers = []
        self.last_reply_at = 0.0
        self.game_over_at = 0.0
        self.next_move_at = 0.0
        self.announced_milestones = set()
        self.runs_completed = 0
        self.best_score = 0
        self.best_tile = 2
        self.best_lockout_moves = 0
        self.last_dir = ""
        self.reset_board()
        # Warm-up a few authentic opening moves quietly so the board isn't blank on cold start
        for _ in range(self.rng.randint(8, 22)):
            if not self.step_once(time.time(), emit_events=False):
                break

    def _spawn_tile(self):
        empties = [(r, c) for r in range(4) for c in range(4) if self.grid[r][c] == 0]
        if not empties:
            return
        r, c = self.rng.choice(empties)
        self.grid[r][c] = 4 if self.rng.random() < 0.1 else 2

    def reset_board(self):
        self.grid = [[0] * 4 for _ in range(4)]
        self._spawn_tile()
        self._spawn_tile()
        self.score = 0
        self.moves = 0
        self.max_tile = max(self.grid[r][c] for r in range(4) for c in range(4))
        self.best_tile = max(self.best_tile, self.max_tile)
        self.last_dir = ""
        self.game_over = False
        self.game_over_at = 0.0
        self.announced_milestones = set()
        self.updated_at = time.time()

    def _emit_bot_event(self, text):
        self.cheers.append({
            "id": uuid.uuid4().hex[:8],
            "from": f"🤖 {self.name}",
            "text": text,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
        })
        self.cheers = self.cheers[-12:]

    def step_once(self, now, emit_events=True):
        if self.game_over:
            if now - self.game_over_at >= 8.0:
                self.reset_board()
            return False
        pick = choose_bot_move(self.grid, self.strategy, self.rng)
        if not pick:
            self.game_over = True
            self.game_over_at = now
            self.runs_completed += 1
            if self.strategy == "anti" and self.moves > 0:
                if self.best_lockout_moves == 0 or self.moves < self.best_lockout_moves:
                    self.best_lockout_moves = self.moves
            self.updated_at = now
            return False
        _, direction, new_grid, gained = pick
        self.grid = new_grid
        self.score += gained
        self.moves += 1
        self.last_dir = DIR_ARROWS[direction] if 0 <= direction < 4 else ""
        self._spawn_tile()
        self.max_tile = max(self.grid[r][c] for r in range(4) for c in range(4))
        if self.score > self.best_score:
            self.best_score = self.score
        if self.max_tile > self.best_tile:
            self.best_tile = self.max_tile
        for m in (128, 256, 512, 1024, 2048):
            if self.max_tile >= m and m not in self.announced_milestones:
                self.announced_milestones.add(m)
                if emit_events:
                    self._emit_bot_event(f"🎉 刚刚合成 {m} 方块！（当前得分 {self.score:,}）")
        self.game_over = not has_any_moves(self.grid)
        if self.game_over:
            self.game_over_at = now
            self.runs_completed += 1
            if self.strategy == "anti" and self.moves > 0:
                if self.best_lockout_moves == 0 or self.moves < self.best_lockout_moves:
                    self.best_lockout_moves = self.moves
            if emit_events:
                if self.strategy == "anti":
                    self._emit_bot_event(f"💀 极速锁盘完成！共走 {self.moves} 步，8 秒后开启新局")
                else:
                    self._emit_bot_event(f"🏁 本局结束：{self.score:,} 分 · 最大 {self.max_tile}，8 秒后开新局")
        self.updated_at = now
        return True

    def prune_viewers(self, now):
        stale = [vid for vid, ts in self.viewers.items() if now - ts > LIVE_VIEWER_TTL]
        for vid in stale:
            self.viewers.pop(vid, None)

    def summary(self, now):
        self.prune_viewers(now)
        return {
            "roomId": self.room_id,
            "name": self.name,
            "mode": self.mode,
            "isEndgame": False,
            "isBot": True,
            "botStyle": self.bot_style,
            "botStyleZh": self.bot_style_zh,
            "botRuns": self.runs_completed,
            "botBestScore": self.best_score,
            "botBestTile": self.best_tile,
            "botBestLockout": self.best_lockout_moves,
            "lastDir": self.last_dir,
            "score": self.score,
            "maxTile": self.max_tile,
            "moves": self.moves,
            "gameOver": self.game_over,
            "viewersCount": len(self.viewers),
            "agoSec": max(0, int(now - self.updated_at)),
        }

    def snapshot(self, viewer_id, now):
        self.prune_viewers(now)
        if viewer_id and viewer_id != self.room_id:
            self.viewers[viewer_id] = now
        data = self.summary(now)
        data["grid"] = [row[:] for row in self.grid]
        data["cheers"] = list(self.cheers[-10:])
        return data

    def add_cheer(self, sender, text, now):
        self.cheers.append({
            "id": uuid.uuid4().hex[:8],
            "from": sender,
            "text": text,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
        })
        if self.replies and (now - self.last_reply_at >= 5.0):
            self.last_reply_at = now
            self.cheers.append({
                "id": uuid.uuid4().hex[:8],
                "from": f"🤖 {self.name}",
                "text": self.rng.choice(self.replies),
                "time": datetime.datetime.now().strftime("%H:%M:%S"),
            })
        self.cheers = self.cheers[-12:]
        return list(self.cheers[-10:])


class BotArenaManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._bots = {
            p["roomId"]: ExhibitionBot(p, seed_offset=idx + 1)
            for idx, p in enumerate(BOT_PROFILES)
        }
        self._started = False

    def count(self):
        return len(self._bots)

    def has_room(self, room_id):
        return room_id in self._bots

    def start_background_loop(self):
        with self._lock:
            if self._started:
                return
            self._started = True

        def _loop():
            while True:
                now = time.time()
                with self._lock:
                    for bot in self._bots.values():
                        if now >= bot.next_move_at:
                            bot.step_once(now)
                            jitter = bot.rng.uniform(-0.15, 0.20)
                            bot.next_move_at = now + max(0.5, bot.interval + jitter)
                time.sleep(0.35)

        t = threading.Thread(target=_loop, name="BotArenaLoop", daemon=True)
        t.start()

    def get_room_summaries(self, now=None):
        now = now or time.time()
        with self._lock:
            return [bot.summary(now) for bot in self._bots.values()]

    def get_room_snapshot(self, room_id, viewer_id="", now=None):
        now = now or time.time()
        with self._lock:
            bot = self._bots.get(room_id)
            if not bot:
                return None
            return bot.snapshot(viewer_id, now)

    def add_cheer(self, room_id, sender, text, now=None):
        now = now or time.time()
        with self._lock:
            bot = self._bots.get(room_id)
            if not bot:
                return None
            return bot.add_cheer(sender, text, now)
