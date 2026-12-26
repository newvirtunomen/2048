# 2048 Arena (v16.0)

一款零第三方前端构建依赖、纯 Python 标准库后端 + 模块化前端（独立 CSS / Web Worker / 6 国语言）与双渠道 Android 原生封装（Direct APK + Google Play AAB）的完整 2048 游戏产品。

## 核心特性
- **丰富玩法模式**：
  - 经典 4×4（开局可选纯手打冲榜 / 开启辅助）
  - 每日同种子挑战（`Mulberry32` 确定性随机种子、14 天打卡日历、连胜勋章、结算自动上今日榜与 30 天历史日榜）
  - 限时冲刺（60 秒闪电冲刺 / 180 秒极限竞速，60 秒纯手打独立「限时榜」）
  - 极速死局（最少步数死局榜）
  - 大师多尺寸（3×3 / 5×5 / 6×6）、障碍模式、残局模式（8 大官方关卡含黑洞与百搭战术残局 + SQLite 社区工坊）、自定义编辑器
  - 创意工坊 18 大扩展玩法：**万能百搭（Wildcard Prism 每 12 步刷出炫彩 ★ 万能块，仅可翻倍 ≤512 数字且全场限 1 枚 + 双星爆裂 64）**、磁力聚合（Magnet Pull 每 8 步隔空相吸 ≤512 数字对+共振分上限 +128）、量子跃迁（Quantum Leap 每 10 步隔空瞬合 ≤512+无对 4 步复充）、幸运金块（Golden Rush 每 9 步点金 4~256 块持续 4 回合 ×2.5 暴击）、连锁充能（Chain Surge 最高 ×3.0 + 每 4 次连击脉冲翻倍 ≤128）、引力黑洞（Black Hole 吞噬 ×2 分 + 最大核心块 ≥64 防误吞）、**Roguelike（24 款全双语遗物 · 凤凰盾上限 3 且支持主动释放/自动保命双模式与撤回返还 · 遗物袋明晰主/被动 · 选卡换一批 · 最低出块按 maxTile/16 稳健无限阶梯进阶 · 递增选卡曲线与高阶翻倍/复制上限防滚雪球）**、**道具模式（12 大道具硬核战术版 · 开局仅 4 枚基础道具 · 背包总上限 6 / 单项上限 2 · 3 步全局冷却且绝境救援免冷却 · 翻倍/复制限 ≤256、隔空瞬合/百搭★ 限 ≤512 · 2500+ 递增里程碑与首合 1024+ 稀有度分层补给 · 撤回返还）**、迷雾盲棋（每 15 步充能雷达上限 3）、狂热连击（5 步 ×2.0）、镜像反转（1 步预警）、冰霜裂变（防卡死+随块值放大破冰赏金）、双棋盘联动、动态重力（每 6 步+1 步预警）、组合目标、AI 对战（障碍数量上限防卡死）& 真人 1v1 联机障碍对战（房间码 / 快速匹配 / `?pvp=` 邀请链接）、Fibonacci 斐波那契、3×3×3 三维立体
- **模块化前端架构与无障碍体验**：
  - 首页采用**游客优先 5 大一级模块架构**（游戏 / 竞技 / AI 实验室 / 社区 / 个人中心），桌面端顶部导航 + 移动端单手底部标签栏，零登录墙秒开畅玩
  - `css/app.css`：独立长期缓存设计系统（零 `backdrop-filter` / `background-attachment: fixed`），内置 **Okabe-Ito 色觉障碍友好配色**、**0ms 无动画模式**（自动尊重 `prefers-reduced-motion`）、**5/6 位超大数字方块自适应排版**与统一局内暂停遮罩
  - `js/core.js`：纯规则合并引擎、Fibonacci 规则、Mulberry32 随机种子、`?board=` 棋局编解码
  - `js/ai.js` & `js/ai_worker.js`：独立 **Web Worker AI 实验室** — Expectimax 16 位查表、**真 UCB1-MCTS**、Greedy/Random 固定种子批量评测（均值/中位数/达成率 SVG 对比图 + JSON/CSV 导出），以及带 **95% Wilson 置信区间**与确定性标签的残局蒙特卡洛概率求解器
  - `js/sound.js`：零外链 Web Audio API 实时音效合成器（5 套音色包 + 0%–100% 主音量滑块 + 撤销/护盾专属合成音）
  - `js/i18n.js`：全站 **6 国语言**原生词典（简体中文 `zh` / 繁體中文 `zh-TW` / English `en` / 日本語 `ja` / 한국어 `ko` / Español `es`，**6 × 557 词条 + 455+ 项 DOM 绑定，0 缺失**）
  - `js/art.js`：现代几何主义程序化美术与原创矢量引擎 — 5 阶质感方块 + `16384+` 无限黄金角程序化几何纹样（WCAG AAA 自动对比度校验）、黑洞吸积盘/棱镜百搭/冰晶/玄武岩 SVG、24 款四阶稀有度肉鸽遗物、12 大道具图标、18 大模式徽章与 6 阶排位盾徽
  - `js/avatar.js`：12 款几何徽章矢量头像（双语提示）+ 自定义图片裁剪压缩
  - `js/quests.js`：每日确定性悬赏任务池（12 项）+ 12 款可解锁/佩戴荣誉称号
- **社交、安全与发行合规**：
  - **PBKDF2-HMAC-SHA256**（120,000 次迭代，无缝自动升级旧 4 位口令）+ 4~16 位强口令 + **服务端会话 Token（`X-Session-Token`）** + 5 次失败防爆破锁定
  - **排行榜数学反作弊校验 + `runNonce` 防重放**、1v1 PvP **共享同种子 + 25 秒断线自动判负 + Elo 等级分**
  - **社区安全闭环**：玩家广场与工坊支持一键举报（`POST /api/ugc/report`）与用户屏蔽（`POST /api/user/block`），管理后台 `/admin` 支持审核下架与安全日志审计；内置 `ENABLE_PUBLIC_PLAZA` 应急开关
  - **隐私与开源合规**：提供公开 `/privacy`、`/terms`、`/license` 页面，以及云端个人档案合规导出（`POST /api/profile/export`）与一键永久注销
  - **零锁在线备份与回滚**：`scripts/backup_data.py`（SQLite `Connection.backup()` + SHA-256 校验清单 + 一键回滚），详见 `docs/OPERATIONS_AND_ROLLBACK.md`

## 安卓 App（双渠道构建：官网直装 APK & Google Play AAB）
项目已集成 Capacitor 7 Android 原生工程（`appId: net.terrieradder.game2048`，Target SDK 35，仅请求 `INTERNET` 最小权限，原生拦截物理返回键），支持双渠道永久正式签名打包：
```bash
# 1. 官网直装版（含应用内自动更新与社区全功能）-> 2048-Arena-v16.0-direct-release.apk
python scripts/build_apk.py --flavor direct

# 2. Google Play 商店合规版（移除外部打赏、自更新与打赏图，输出签名 AAB）-> 2048-Arena-v16.0-playStore-release.aab
python scripts/build_apk.py --flavor playStore --aab

# 3. itch.io 静态网页游戏包 & Google Play 商店宣传图/1080×1920 截图自动生成
node scripts/build_itch_bundle.mjs
node scripts/generate_store_assets.mjs
```
上架检查清单与数据安全申报参考详见 `docs/GOOGLE_PLAY_CHECKLIST.md`。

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

## 自动化测试（72 / 72 单元与接口 + 29 / 29 真实 Chrome E2E）
```bash
node tests/test_engine.mjs
python tests/test_server_api.py
```
