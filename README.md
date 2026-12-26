# 2048 Platform (v13.9)

一款零第三方前端构建依赖、纯 Python 标准库后端 + 模块化前端架构的完整 2048 游戏平台。

## 核心特性
- **丰富玩法模式**：
  - 经典 4×4（开局可选纯手打冲榜 / 开启辅助）
  - 每日同种子挑战（`Mulberry32` 确定性随机种子、14 天打卡日历、连胜勋章、结算自动上今日榜与 30 天历史日榜）
  - 限时冲刺（60 秒闪电冲刺 / 180 秒极限竞速，60 秒纯手打独立「限时榜」）
  - 极速死局（最少步数死局榜）
  - 大师多尺寸（3×3 / 5×5 / 6×6）、障碍模式、残局模式（8 大官方关卡含黑洞与百搭战术残局 + SQLite 社区工坊）、自定义编辑器
  - 创意工坊 18 大扩展玩法：**万能百搭（Wildcard Prism 每 12 步刷出炫彩 ★ 万能块，仅可翻倍 ≤512 数字且全场限 1 枚 + 双星爆裂 64）**、磁力聚合（Magnet Pull 每 8 步隔空相吸 ≤512 数字对+共振分上限 +128）、量子跃迁（Quantum Leap 每 10 步隔空瞬合 ≤512+无对 4 步复充）、幸运金块（Golden Rush 每 9 步点金 4~256 块持续 4 回合 ×2.5 暴击）、连锁充能（Chain Surge 最高 ×3.0 + 每 4 次连击脉冲翻倍 ≤128）、引力黑洞（Black Hole 吞噬 ×2 分 + 最大核心块 ≥64 防误吞）、**Roguelike（24 款全双语遗物 · 凤凰盾上限 3 且支持主动释放/自动保命双模式与撤回返还 · 遗物袋明晰主/被动 · 选卡换一批 · 最低出块按 maxTile/16 稳健无限阶梯进阶 · 递增选卡曲线与高阶翻倍/复制上限防滚雪球）**、**道具模式（12 大道具硬核战术版 · 开局仅 4 枚基础道具 · 背包总上限 6 / 单项上限 2 · 3 步全局冷却且绝境救援免冷却 · 翻倍/复制限 ≤256、隔空瞬合/百搭★ 限 ≤512 · 2500+ 递增里程碑与首合 1024+ 稀有度分层补给 · 撤回返还）**、迷雾盲棋（每 15 步充能雷达上限 3）、狂热连击（5 步 ×2.0）、镜像反转（1 步预警）、冰霜裂变（防卡死+随块值放大破冰赏金）、双棋盘联动、动态重力（每 6 步+1 步预警）、组合目标、AI 对战（障碍数量上限防卡死）& 真人 1v1 联机障碍对战（房间码 / 快速匹配 / `?pvp=` 邀请链接）、Fibonacci 斐波那契、3×3×3 三维立体
- **模块化前端架构**：
  - `js/core.js`：纯规则合并引擎、Fibonacci 规则、Mulberry32 随机种子、`?board=` 棋局编解码
  - `js/ai.js`：Expectimax 16 位查表、MCTS、Greedy/Random、斐波那契 2 层前瞻、全模式百搭 2 层求解、双棋盘双保活、三维 6 向 2 层前瞻、极速死局反 2048 与障碍/对战 2 层求解器
  - `js/sound.js`：零外链 Web Audio API 实时音效合成器（5 套音色包 + 0%–100% 主音量滑块 + 撤销/护盾专属合成音）
  - `js/i18n.js`：全站 **6 国语言**原生词典（简体中文 `zh` / 繁體中文 `zh-TW` / English `en` / 日本語 `ja` / 한국어 `ko` / Español `es`，6 × 472 词条 + 368 项 DOM 绑定，自动识别浏览器语言，覆盖独立启动登录页、游戏大厅、应用内更新横幅、微信赞赏 + Ko-fi + PayPal 三渠道纯自愿打赏弹窗、18 大玩法、肉鸽 24 遗物、12 大道具与 `1–=` 快捷键、皮肤/特效/音色试听、HUD、编辑器、分享、统计、存档、私聊、客服、观战与回放）
  - `js/avatar.js`：12 款零外链矢量头像（双语提示）+ 自定义图片裁剪压缩
  - `js/quests.js`：每日确定性悬赏任务池（12 项）+ 12 款可解锁/佩戴荣誉称号
- **社交、安全与合规**：
  - 极简「昵称 + 4 位口令」跨设备同步、改名全服迁移、头像系统、公开玩家名片、账号永久注销、本地 JSON 全量备份/恢复
  - `moderation.py` 全 UGC 接口防绕过敏感词合规过滤（支持 `sensitive_words.txt` 热扩展）
  - 好友私聊（12 款动态矢量表情包）、24/7 实时观战大厅（含 4 台透明 AI 展示机器人实绩追踪 + 一键「复刻此盘面开玩」与「⚔️ 1v1 切磋此机器人」）、4000 步变速回放、高清战绩海报与棋局分享链接
  - 合并式客服（GLM AI 智能客服 + Telegram 双向真人回复）
  - SQLite 真实埋点与独立数据分析后台（`/admin`，严格令牌鉴权，含 24/7 AI 机器人实绩看板与一键 90 天日志维护清理）
  - PWA 离线预缓存（`manifest.json`、`sw.js`、`icon-192.png`、`icon-512.png`）与 **原生安卓 App（Capacitor 7）** 打包支持（离线单机畅玩 + 联网自动桥接公网排行榜/工坊/观战/1v1 联机）

## 安卓 App（Capacitor 正式签名 APK & 应用内自动更新）
项目已集成 Capacitor Android 原生工程（`appId: net.terrieradder.game2048`，全套 `mdpi~xxxhdpi` 自适应应用图标），支持 **永久 Release 正式签名** 与 **应用内自动检测更新（`GET /api/app/version` + `/downloads/2048-Arena-latest.apk`）**：
```bash
python scripts/build_apk.py
```
首次运行会自动生成本机私密 `android/release.keystore` 与 `android/keystore.properties`（均被 `.gitignore` 严格忽略），自动完成 `assembleRelease` 签名打包与 `apksigner` 验签，输出 `2048-Arena-v13.6-release.apk` 并更新 `downloads/2048-Arena-latest.apk` 与 `downloads/app_release.json`。后续大版本只需递增 `android/app/build.gradle` 的 `versionCode` 重新打包并上传 `downloads/` 到 VPS，已安装手机打开 App 即可一键下载无损覆盖升级。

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

## 自动化测试（63 / 63）
```bash
node tests/test_engine.mjs
python tests/test_server_api.py
```
