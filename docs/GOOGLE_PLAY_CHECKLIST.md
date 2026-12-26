# 2048 Arena — Google Play & Multi-Platform Release Checklist (v14.0)

## 1. Build Artifacts & Signing
- **Package ID (`applicationId`)**: `net.terrieradder.game2048`
- **Target & Compile SDK**: API 35 (Android 15), `minSdkVersion` 23 (Android 6.0+)
- **Dual Build Flavors** (managed via `scripts/build_apk.py`):
  - **Google Play Store AAB**: `python scripts/build_apk.py --flavor playStore --aab` → `2048-Arena-v14.0-playStore-release.aab` (verified via `jarsigner -verify -strict`).
    - Sets `window.__PLAY_STORE_BUILD__ = true`: removes external tipping links (PayPal / Ko-fi / WeChat QR), removes in-app APK self-updater, and hides public live Plaza chat to strictly comply with Google Play Payments, Device & Network Abuse (self-updating code), and UGC policies.
  - **Direct Official Website APK**: `python scripts/build_apk.py --flavor direct` → `2048-Arena-v14.0-direct-release.apk` (verified via `apksigner verify`), published to `/downloads/2048-Arena-latest.apk`.
- **Signing Key**: Permanent 10,000-day RSA 2048 PKCS12 keystore (`android/release.keystore`, gitignored). **CRITICAL**: Back up `android/release.keystore` and `android/keystore.properties` to offline encrypted storage before enrolling in **Play App Signing**!

## 2. Permissions Audit (`AndroidManifest.xml`)
- Requested permissions: **`android.permission.INTERNET` ONLY**.
- Zero dangerous permissions (no Location, Contacts, Storage, Camera, Microphone, Call Log, or Advertising ID `AD_ID`).

## 3. Google Play Data Safety Form Reference
| Data Category | Collected? | Shared with 3rd Parties? | Purpose | Optional? | Encrypted in Transit? |
|---|---|---|---|---|---|
| Nickname & Passphrase Hash (PBKDF2-SHA256) | Yes (optional account) | No | Cross-device cloud sync, leaderboards, friends | Yes (guest mode works fully offline) | Yes (HTTPS/TLS) |
| Gameplay Scores, Tiles, Workshop Levels | Yes (when submitted) | No | Public leaderboards & Community Workshop | Yes | Yes (HTTPS/TLS) |
| Custom Avatar Image (compressed Data URI) | Yes (user-uploaded) | No | Profile & leaderboard display | Yes | Yes (HTTPS/TLS) |
| Anonymous Session Telemetry (`prod` env) | Minimal (mode counts, client errors) | No | Reliability & balance analytics | Automatic when online | Yes (HTTPS/TLS) |
| Financial / Location / Contacts / Ads ID | **No** | **No** | N/A | N/A | N/A |

- **Public Privacy Policy URL**: `https://2048.terrier-adder.ts.net/privacy`
- **Public Terms & Community Guidelines URL**: `https://2048.terrier-adder.ts.net/terms`
- **Open-Source Attribution & License URL**: `https://2048.terrier-adder.ts.net/license`
- **Account Deletion Path**: In-app (`Me / Account → Manage → Danger Zone → Permanent Deletion`) AND Web (`https://2048.terrier-adder.ts.net/privacy#deletion`), permanently deleting cloud profile, sessions, leaderboards, friends, and DMs.

## 4. UGC & Content Rating Compliance
- **Community Workshop**: Includes inline **Report** (`POST /api/ugc/report`) + admin takedown queue (`/admin`), profanity/spam filter (`moderation.py`), and user **Block** (`POST /api/user/block`).
- **Content Rating (IARC)**: Expected **Everyone / PEGI 3** (abstract math puzzle; no violence, gambling, or ads; moderated UGC declared in questionnaire).
- **Monetization**: 100% Free, Zero Ads, Zero In-App Purchases.

## 5. Store Listing Draft Copy (EN & ZH)
- **App Name**: `2048 Arena`
- **Short Description (EN, ≤80 chars)**: `Classic 2048 + 18 creative modes, 1v1 duels, Community Workshop & AI Lab.`
- **Short Description (ZH, ≤80 chars)**: `经典 2048 与 18 大创意玩法、1v1 同种子联机、社区残局工坊与算法实验室。`
- **Store Graphics Ready** (auto-generated via `node scripts/generate_store_assets.mjs` into `store_assets/`):
  - App Icon: `512×512 PNG` (`icon-512.png`)
  - Feature Graphic: `1024×500 PNG` (`store_assets/feature-graphic-1024x500.png`)
  - Phone Screenshots (`1080×1920 PNG` × 5): `phone-1-home`, `phone-2-gameplay`, `phone-3-ailab`, `phone-4-colorblind`, `phone-5-creative18`

## 6. Release Track Workflow
1. **Internal Testing Track**: Upload `2048-Arena-v14.0-playStore-release.aab` → verify install, hardware Back key, offline resume, guest play, account delete, and Web Worker AI Lab on 2+ physical Android devices (Android 11–15).
2. **Closed Testing Track**: 12+ testers opted in for 14 consecutive days (required for personal Google Play developer accounts).
3. **Production Rollout**: Staged rollout `10% → 25% → 50% → 100%`, monitoring `/admin` client-error logs and Play Console Android Vitals (ANR < 0.47%, Crash < 1.09%).

## 7. Web Game Portal Distribution Readiness (itch.io / CrazyGames / Poki)
- **itch.io**: Ready via static ZIP export (`dist/` with relative asset paths and offline-safe local leaderboard fallback; no server required for single-player + AI Lab!).
- **CrazyGames / Poki**: Requires adding platform SDK hooks (`CrazyGames.SDK.game.gameplayStart/Stop` or `PokiSDK.gameplayStart/Stop`), disabling external outbound links, and removing account login wall (already satisfied by guest-first v14.0!).
