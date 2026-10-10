"""
OOAK Configuration — Ghana Marketplace (Twilio + Meta)
"""
from dotenv import load_dotenv
load_dotenv()

import os


# ============ PROVIDER ============
WHATSAPP_PROVIDER = os.environ.get("WHATSAPP_PROVIDER", "twilio")

# ============ TWILIO ============
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.environ.get("TWILIO_WHATSAPP_NUMBER")

# ============ META (kept for later) ============
WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")

# ============ ADMIN ============
ADMIN_WHATSAPP_NUMBER = os.environ.get("ADMIN_WHATSAPP_NUMBER")

# ============ SUPABASE ============
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

# ============ SIMULATOR ============
SIMULATOR_PASSWORD = os.environ.get("SIMULATOR_PASSWORD")
# ============ MARKETPLACE ============
COUNTRY = "Ghana"
COUNTRY_CODE = "GH"
CURRENCY = "GHS"
CURRENCY_SYMBOL = "GHS"

SEARCH_SCOPES = {
    "region_only": "My region only",
    "region_and_neighbors": "My region + nearby",
    "anywhere": "Anywhere in Ghana",
}

DEFAULT_SEARCH_SCOPE = "region_only"

# ============ TIMEOUTS ============
OFFER_EXPIRY_HOURS = 24
REQUEST_AUTO_CLOSE_HOURS = 24
STALE_REQUEST_HOURS = 24
PAID_HANDOFF_REMINDER_HOURS = 4
DELIVERY_WINDOW_HOURS = 48
SELLER_APPROVAL_REMINDER_HOURS = 6
BUYER_CONFIRMATION_REMINDER_HOURS = 24
SELLER_SILENT_HOURS = 48

# ============ RATE LIMITING (Bug G) ============
# Max messages per user per window
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_MESSAGES = 20

# ============ TRUST SCORE ============
TRUST_SCORE_DEFAULT = 50.0
TRUST_SCORE_COMPLETED_DEAL = 2.0
TRUST_SCORE_5_STAR = 1.0
TRUST_SCORE_DISPUTE_OPENED = -5.0
TRUST_SCORE_DISPUTE_LOST = -10.0
TRUST_SCORE_CLEAN_MONTH = 5.0

# ============ VALIDATION ============
_COMMON_REQUIRED = ["ADMIN_WHATSAPP_NUMBER", "SUPABASE_URL", "SUPABASE_KEY"]

_TWILIO_REQUIRED = [
    "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_WHATSAPP_NUMBER",
]

_META_REQUIRED = [
    "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN",
    "WHATSAPP_PHONE_NUMBER_ID",
]


def validate():
    """Raises immediately if required env vars are missing."""
    missing = [name for name in _COMMON_REQUIRED if not globals().get(name)]

    if WHATSAPP_PROVIDER == "twilio":
        missing += [name for name in _TWILIO_REQUIRED if not globals().get(name)]
    else:
        missing += [name for name in _META_REQUIRED if not globals().get(name)]

    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}"
        )