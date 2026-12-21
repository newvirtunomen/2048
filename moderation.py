#!/usr/bin/env python3
"""Lightweight, zero-dependency content moderation & sensitive word filter for 2048 platform.
Designed to protect UGC endpoints (nicknames, rename, chat, workshop, feedback, spectate)
with NFKC normalization, zero-width stripping, and obfuscation-resistant matching.
"""

import os
import re
import unicodedata

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CUSTOM_WORDS_FILE = os.path.join(BASE_DIR, "sensitive_words.txt")

# Built-in baseline compliance lexicon (illegal content, gambling/fraud, pornography,
# violence/drugs, severe abuse/profanity, spam/illegal promotion).
# Additional words can be appended line-by-line in sensitive_words.txt without code edits.
BUILTIN_WORDS = [
    # 违法犯罪 / 暴恐 / 涉毒 / 涉枪 / 诈骗灰产
    "法轮功", "法轮大法", "邪教", "反共", "台独", "藏独", "疆独", "港独", "六四事件", "天安门事件",
    "代孕", "代开发票", "假证", "办假证", "枪支买卖", "出售枪支", "冰毒", "海洛因", "大麻出售",
    "迷药", "春药", "窃听器", "针孔摄像", "黑客接单", "洗钱", "跑分", "刷单兼职", "杀猪盘",
    "裸聊", "裸贷", "套现", "高利贷", "黑彩", "私彩", "六合彩", "时时彩", "澳门新葡京",
    "威尼斯人", "线上赌场", "网赌", "赌博网站", "外围女", "招嫖", "嫖娼", "卖淫", "约炮",
    "色情网站", "成人视频", "黄片", "强奸", "乱伦", "恋童", "自杀教程", "教唆自杀", "制作炸药",
    # 辱骂 / 人身攻击 / 脏话
    "傻逼", "煞笔", "沙比", "草泥马", "操你妈", "肏你妈", "妈逼", "麻痹", "他妈的", "你妈死了",
    "去死吧", "死全家", "狗东西", "贱人", "婊子", "滚蛋", "智障", "脑残", "废物东西", "畜生",
    "cnm", "nmsl", "sb东西", "tmd", "rnm", "fuck", "shit", "bitch", "motherfucker", "asshole",
    "porn", "hentai", "casino", "gambling",
    # 仿冒官方 / 恶意引流
    "官方管理员", "系统管理员", "超级管理员", "客服专员", "微信加我", "加v领取", "加qq群领",
]

# Pre-compiled normalization helpers
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]+")
_SEP_RE = re.compile(r"[\s\.\-_·•,，。!！?？/\\|+*#~`'\"]+")


def _normalize(text: str, strip_separators: bool = False) -> str:
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    s = _ZERO_WIDTH_RE.sub("", s)
    if strip_separators:
        s = _SEP_RE.sub("", s)
    return s


def _load_word_set():
    words = []
    seen = set()
    for w in BUILTIN_WORDS:
        nw = _normalize(w, strip_separators=True)
        if nw and nw not in seen:
            seen.add(nw)
            words.append(nw)
    if os.path.exists(CUSTOM_WORDS_FILE):
        try:
            with open(CUSTOM_WORDS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    raw = line.strip()
                    if not raw or raw.startswith("#"):
                        continue
                    nw = _normalize(raw, strip_separators=True)
                    if nw and nw not in seen:
                        seen.add(nw)
                        words.append(nw)
        except Exception:
            pass
    return words


_WORDS_CACHE = None
_WORDS_MTIME = 0.0


def get_words():
    global _WORDS_CACHE, _WORDS_MTIME
    mtime = 0.0
    if os.path.exists(CUSTOM_WORDS_FILE):
        try:
            mtime = os.path.getmtime(CUSTOM_WORDS_FILE)
        except Exception:
            mtime = 0.0
    if _WORDS_CACHE is None or mtime != _WORDS_MTIME:
        _WORDS_CACHE = _load_word_set()
        _WORDS_MTIME = mtime
    return _WORDS_CACHE


def check_text(text: str):
    """Return (ok: bool, error_message: str).
    Rejects if any sensitive term appears in raw normalized or separator-stripped text.
    """
    if not text:
        return True, ""
    raw_norm = _normalize(text, strip_separators=False)
    compact = _normalize(text, strip_separators=True)
    for word in get_words():
        # For short pure-ASCII words (<= 4 chars like 'cnm', 'tmd', 'nmsl'), avoid false positives inside
        # longer normal English words by requiring word boundaries on raw_norm OR exact match on compact.
        if word.isascii() and len(word) <= 4:
            if compact == word or re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", raw_norm):
                return False, "包含不合规或敏感词汇，请修改后再试。"
        else:
            if word in compact or word in raw_norm:
                return False, "包含不合规或敏感词汇，请修改后再试。"
    return True, ""


def validate_nickname(name: str):
    """Validate nickname length, characters, and compliance."""
    cleaned = re.sub(r"[\r\n\t]+", " ", str(name or "")).strip()
    if not cleaned:
        return False, "", "昵称不能为空。"
    if len(cleaned) > 16:
        return False, "", "昵称最多 16 个字符。"
    if any(ord(ch) < 32 for ch in cleaned):
        return False, "", "昵称包含非法控制字符。"
    ok, msg = check_text(cleaned)
    if not ok:
        return False, "", "昵称" + msg
    return True, cleaned, ""


ALLOWED_AVATAR_PRESETS = {
    "cat", "fox", "panda", "shiba", "rabbit", "owl",
    "astronaut", "crown", "gem", "flame", "sakura", "tile2048",
}

_DATA_IMG_RE = re.compile(r"^data:image/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=]+$")


def validate_avatar(avatar: str):
    """Validate preset avatar ID or safe compressed raster Data URI (PNG/JPEG/WebP <= 64KB)."""
    val = str(avatar or "").strip()
    if not val:
        return True, "tile2048", ""
    if val in ALLOWED_AVATAR_PRESETS:
        return True, val, ""
    if len(val) <= 65536 and _DATA_IMG_RE.match(val):
        return True, val, ""
    return False, "", "头像格式不受支持或体积超过 64KB，请选择预设头像或上传常规图片。"


ALLOWED_TITLE_IDS = {
    "", "star_player", "tile_alchemist", "weekly_star", "aurora_collector", "speed_demon",
    "rogue_master", "comeback_king", "item_tactician", "algo_master", "duel_victor",
    "night_owl", "legend_2048",
}


def validate_title_id(title_id: str):
    val = str(title_id or "").strip()
    if val in ALLOWED_TITLE_IDS:
        return True, val, ""
    return False, "", "称号 ID 无效，请从称号图鉴中选择已解锁称号。"
