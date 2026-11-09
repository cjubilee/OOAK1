"""
OOAK mode switch — DEMO or LIVE.

This is the ONLY file that decides whether the app talks to the demo
schema or the production schema in Supabase.

How to use it:
    OOAK_MODE=demo     (default) → all DB calls go to demo.* schema
    OOAK_MODE=live               → all DB calls go to public.* schema

Other files import from this one:
    import mode
    if mode.IS_DEMO: ...
    schema = mode.SCHEMA

Nothing else in the project should read OOAK_MODE directly.
"""

import os


# --- Read the mode ---
# Default to 'demo' on purpose: a misconfigured deploy should be SAFE,
# not accidentally writing to production.
_raw = os.environ.get("OOAK_MODE", "demo").strip().lower()

if _raw not in ("demo", "live"):
    raise RuntimeError(
        f"OOAK_MODE must be 'demo' or 'live', got {_raw!r}. "
        "Fix the environment variable and restart."
    )

MODE = _raw
IS_DEMO = MODE == "demo"
IS_LIVE = MODE == "live"


# --- Which schema in Supabase ---
# In DEMO, everything goes to the `demo` schema (a copy of production
# with the same tables, but separate data).
# In LIVE, everything goes to `public` (your real data).
SCHEMA = "demo" if IS_DEMO else "public"


# --- Optional switches (safe defaults for wind-down) ---

# Whether WhatsApp messages should actually be sent.
# Off by default. Turn on explicitly when you resume with Arkesel.
WHATSAPP_ENABLED = IS_LIVE and os.environ.get("WHATSAPP_ENABLED", "0") == "1"

# Whether the admin dashboard is reachable while in demo mode.
# Off by default so visitors can't see it. Set DEMO_ADMIN_ENABLED=1
# if you want to show it for an investor demo.
DEMO_ADMIN_ENABLED = os.environ.get("DEMO_ADMIN_ENABLED", "0") == "1"


def admin_available() -> bool:
    """Should /sim/admin/* routes respond at all?"""
    if IS_LIVE:
        return True
    return DEMO_ADMIN_ENABLED


def summary() -> dict:
    """Small dict for /health and debugging."""
    return {
        "mode": MODE,
        "schema": SCHEMA,
        "whatsapp_enabled": WHATSAPP_ENABLED,
        "admin_available": admin_available(),
    }