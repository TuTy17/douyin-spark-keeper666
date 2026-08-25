import json
import threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = DATA_DIR / "logs"
SHOT_DIR = DATA_DIR / "shots"
PROFILE_DIR = DATA_DIR / "browser_profile"
PROFILES_DIR = DATA_DIR / "profiles"
CONFIG_PATH = DATA_DIR / "config.json"
ACCOUNTS_PATH = DATA_DIR / "accounts.json"
LEGACY_FRIENDS_PATH = DATA_DIR / "friends.json"
SELECTORS_PATH = DATA_DIR / "selectors.json"

_lock = threading.RLock()

DEFAULT_CONFIG = {
    "schedule": {"enabled": True, "start_hour": 9, "end_hour": 21},
    "behavior": {
        "min_gap_seconds": 45,
        "max_gap_seconds": 180,
        "type_min_ms": 50,
        "type_max_ms": 200,
    },
    "messages": [
        "早呀~ 冒个泡",
        "在吗？来续一下小火苗",
        "今日份火花已送达",
        "刚看到个好玩的，明天发你",
        "记得按时吃饭呀",
    ],
    "browser": {"headless": False},
}

DEFAULT_SELECTORS = {
    "home_url": "https://www.douyin.com/",
    "message_url": "https://www.douyin.com/message",
    "session_cookie": "sessionid",
    "close_popups": [
        ".login-guide-container [class*='close']",
        "[aria-label='关闭']",
    ],
    "search_entry": [
        "[data-e2e='message-search']",
        "div[class*='search'][class*='entry']",
    ],
    "search_input": ["input[placeholder*='搜索']"],
    "conv_item": ["[data-e2e='conversation-item']", ".candidate"],
    "editor": ["[contenteditable='true']"],
    "send_button": ["button:has-text('发送')"],
    "navbar_message_link": [
        "a[href*='message']",
        "[data-e2e='message-entry']",
    ],
    "home_search_input": [
        "input[data-e2e='searchbar-input']",
        "input[placeholder*='搜索']",
        "input[type='search']",
    ],
    "profile_message_btn": [
        "[data-e2e='profile-message']",
        "button:has-text('私信')",
    ],
}


def deep_merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _read(path: Path, default):
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def ensure_dirs():
    for d in (DATA_DIR, LOG_DIR, SHOT_DIR, PROFILE_DIR, PROFILES_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _migrate_legacy_accounts():
    legacy = _read(LEGACY_FRIENDS_PATH, [])
    accs = [
        {
            "id": 1,
            "name": "默认账号",
            "profile": "browser_profile",
            "enabled": True,
            "last_run": "",
            "last_status": "",
            "friends": legacy if isinstance(legacy, list) else [],
        }
    ]
    _write(ACCOUNTS_PATH, accs)
    return accs


def get_accounts():
    with _lock:
        if not ACCOUNTS_PATH.exists():
            return _migrate_legacy_accounts()
        return _read(ACCOUNTS_PATH, [])


def save_accounts(accs):
    with _lock:
        _write(ACCOUNTS_PATH, accs)


def account_profile_dir(acc):
    rel = acc.get("profile") or "browser_profile"
    d = DATA_DIR / rel
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_config():
    with _lock:
        return deep_merge(DEFAULT_CONFIG, _read(CONFIG_PATH, {}))


def save_config(cfg):
    with _lock:
        merged = deep_merge(DEFAULT_CONFIG, cfg)
        _write(CONFIG_PATH, merged)
        return merged


def get_selectors():
    with _lock:
        sels = deep_merge(DEFAULT_SELECTORS, _read(SELECTORS_PATH, {}))
    _write(SELECTORS_PATH, sels)
    return sels


def update_selector(key, value):
    with _lock:
        sels = deep_merge(DEFAULT_SELECTORS, _read(SELECTORS_PATH, {}))
        sels[key] = value
        _write(SELECTORS_PATH, sels)
