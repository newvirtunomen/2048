# 2048 Platform (v6.6)

一款零第三方前端构建依赖、纯 Python 标准库后端 + 模块化前端架构的完整 2048 游戏平台。

## 核心特性
- **丰富玩法模式**：
  - 经典 4×4（开局可选纯手打冲榜 / 开启辅助）
  - 每日同种子挑战（`Mulberry32` 确定性随机种子、14 天打卡日历、连胜勋章、结算自动上今日榜与 30 天历史日榜）
  - 限时冲刺（60 秒闪电冲刺 / 180 秒极限竞速，60 秒纯手打独立「限时榜」）
  - 极速死局（最少步数死局榜）
  - 大师多尺寸（3×3 / 5×5 / 6×6）、障碍模式、残局模式（6 大官方关卡 + SQLite 社区工坊）、自定义编辑器
  - 创意工坊 8 大扩展玩法：Roguelike 遗物、道具模式、双棋盘联动、动态重力、组合目标、AI 对战 & 真人 1v1 联机障碍对战（房间码 / 快速匹配 / `?pvp=` 邀请链接）、Fibonacci 斐波那契、3×3×3 三维立体
- **模块化前端架构**：
  - `js/core.js`：纯规则合并引擎、Fibonacci 规则、Mulberry32 随机种子、`?board=` 棋局编解码
  - `js/ai.js`：Expectimax 16 位查表、MCTS、Greedy/Random、斐波那契 2 层前瞻、双棋盘双保活、三维 6 向立体、极速死局反 2048 与障碍/对战 2 层求解器
  - `js/sound.js`：零外链 Web Audio API 实时音效合成器
  - `js/i18n.js`：中 / 英双语词典
  - `js/avatar.js`：12 款零外链矢量头像 + 自定义图片裁剪压缩
  - `js/quests.js`：每日确定性悬赏任务池 + 8 款可解锁/佩戴荣誉称号
- **社交、安全与合规**：
  - 极简「昵称 + 4 位口令」跨设备同步、改名全服迁移、头像系统、公开玩家名片、账号永久注销、本地 JSON 全量备份/恢复
  - `moderation.py` 全 UGC 接口防绕过敏感词合规过滤（支持 `sensitive_words.txt` 热扩展）
  - 好友私聊（12 款动态矢量表情包）、实时观战大厅、4000 步变速回放、高清战绩海报与棋局分享链接
  - 合并式客服（GLM AI 智能客服 + Telegram 双向真人回复）
  - SQLite 真实埋点与独立数据分析后台（`/admin`，严格令牌鉴权）
  - PWA 离线预缓存（`manifest.json`、`sw.js`）

## 快速启动
1. 复制 `.env.example` 为 `.env`，按需填写配置（留空亦可直接本地畅玩）：
   ```bash
   cp .env.example .env
   ```
2. 启动服务：
   ```bash
   python server.py
   ```
   浏览器打开 `http://127.0.0.1:8248/` 即可游玩（后台守护进程可使用 `pythonw watchdog.pyw`）。

## 自动化测试（48 / 48）
```bash
node tests/test_engine.mjs
python tests/test_server_api.py
```
