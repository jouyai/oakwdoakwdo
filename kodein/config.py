"""Configuration loader for the Kodein Telegram bot."""
import os

from dotenv import load_dotenv

load_dotenv()


def _get(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def _get_int(key: str, default: int) -> int:
    try:
        return int(float(os.getenv(key, default)))
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _get_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


BOT_TOKEN = _get("BOT_TOKEN")

ADMIN_USERNAME = _get("ADMIN_USERNAME", "KodeinAdmin")
ADMIN_IDS = [
    int(x) for x in _get("ADMIN_IDS").replace(" ", "").split(",") if x.strip().isdigit()
]

BRAND_NAME = _get("BRAND_NAME", "KODEIN STORE")
SUPPORT_HANDLE = _get("SUPPORT_HANDLE", ADMIN_USERNAME)

# ----- Purchase notification channel -----
# Channel id (e.g. -1001234567890) or @username. Bot must be admin of the channel.
_notify_raw = _get("NOTIFY_CHANNEL")
if _notify_raw and (_notify_raw.lstrip("-").isdigit()):
    NOTIFY_CHANNEL = int(_notify_raw)
else:
    NOTIFY_CHANNEL = _notify_raw  # @username or empty
# Hide the buyer's name/id in channel posts (show "seorang pelanggan" instead)
NOTIFY_HIDE_BUYER = _get_bool("NOTIFY_HIDE_BUYER", True)

# ----- Currency (Rupiah) -----
CURRENCY_SYMBOL = _get("CURRENCY_SYMBOL", "Rp")
# Minimum deposit in IDR
MIN_DEPOSIT = _get_int("MIN_DEPOSIT", 10000)
# Deposit code expiry (minutes) — used as a UI hint; Pakasir returns the real expiry
DEPOSIT_EXPIRE_MINUTES = _get_int("DEPOSIT_EXPIRE_MINUTES", 10)
# How often (seconds) to poll Pakasir for payment confirmation
POLL_INTERVAL_SECONDS = _get_int("POLL_INTERVAL_SECONDS", 10)

# ----- Operational settings -----
# Alert admins when a product's available stock drops to/below this number
LOW_STOCK_THRESHOLD = _get_int("LOW_STOCK_THRESHOLD", 3)
# Minimum seconds between actions per user (simple anti-spam rate limit)
RATE_LIMIT_SECONDS = _get_float("RATE_LIMIT_SECONDS", 1.0)

# ----- Pakasir payment gateway -----
PAKASIR_BASE_URL = _get("PAKASIR_BASE_URL", "https://app.pakasir.com")
PAKASIR_SLUG = _get("PAKASIR_SLUG")          # project slug
PAKASIR_API_KEY = _get("PAKASIR_API_KEY")    # project api key
PAKASIR_METHOD = _get("PAKASIR_METHOD", "qris")
# Enable when project is still in Sandbox to allow /simulate command
PAKASIR_SANDBOX = _get_bool("PAKASIR_SANDBOX", False)

# ----- SMM panel reseller API (toponepanel-compatible) -----
SMM_BASE_URL = _get("SMM_BASE_URL", "https://toponepanel.com")
SMM_API_ID = _get("SMM_API_ID")
SMM_API_KEY = _get("SMM_API_KEY")
# Default markup percent applied on top of the upstream price (admin can override per product)
SMM_MARKUP_PERCENT = _get_float("SMM_MARKUP_PERCENT", 20.0)
# How often (seconds) to poll SMM order status
SMM_POLL_INTERVAL_SECONDS = _get_int("SMM_POLL_INTERVAL_SECONDS", 30)

# ----- Storefront -----
# If set to a category name (e.g. "Aplikasi Premium"), the customer product menu
# shows ONLY products in that category. Leave empty to show every product.
STOREFRONT_CATEGORY = _get("STOREFRONT_CATEGORY", "")

# Database lives in <project_root>/data/kodein.db
_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
os.makedirs(_DATA_DIR, exist_ok=True)
DB_PATH = _get("DB_PATH", os.path.join(_DATA_DIR, "kodein.db"))

# ----- Web admin panel -----
WEB_ENABLED = _get_bool("WEB_ENABLED", True)
WEB_HOST = _get("WEB_HOST", "0.0.0.0")
WEB_PORT = _get_int("WEB_PORT", 8080)
# Login credentials for the web admin panel
ADMIN_PANEL_USERNAME = _get("ADMIN_PANEL_USERNAME", "admin")
ADMIN_PANEL_PASSWORD = _get("ADMIN_PANEL_PASSWORD", "kodein123")
# Secret used to sign session cookies
SECRET_KEY = _get("SECRET_KEY", "change-this-secret-key")
