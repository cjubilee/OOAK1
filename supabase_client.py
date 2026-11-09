"""
Supabase Client for OOAK — Ghana Marketplace
Now schema-aware: routes to `public` (live) or `demo` based on OOAK_MODE.
"""
import os
from supabase import create_client, Client
from datetime import datetime, timedelta
import config
import logging
import mode
from regions import get_neighbors

logger = logging.getLogger(__name__)

# 1. Create the base client
supabase: Client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)

# 2. Apply the schema based on mode.py
# If schema is 'demo', every table call goes to demo.<table>
supabase.postgrest.schema(mode.SCHEMA)

# 3. Also update the RPC schema, so functions like claim_active_offer
# go to demo.claim_active_offer instead of public.claim_active_offer
supabase.rpc = supabase.postgrest.schema(mode.SCHEMA).rpc
# ── demo detection ──────────────────────────────────────────────────────
# sim_bridge.is_active() is True while a /sim request is being handled
# (interactive chat OR demo player). We stamp that onto every inserted
# row so the admin dashboard can filter real vs demo. If sim_bridge is
# not importable (production without simulator files), this safely
# returns False and every row is treated as real.
# ────────────────────────────────────────────────────────────────────────
def _is_demo():
    try:
        import sim_bridge
        return sim_bridge.is_active()
    except Exception:
        return False


def _select(table, error_context, build):
    try:
        query = supabase.table(table).select("*")
        query = build(query)
        result = query.execute()
        return result.data or []
    except Exception as e:
        logger.error(f"Error {error_context}: {e}")
        return []


def _select_one(table, error_context, build):
    rows = _select(table, error_context, build)
    return rows[0] if rows else None


def _insert(table, payload, error_context):
    try:
        if _is_demo():
            payload = {**payload, "is_demo": True}
        result = supabase.table(table).insert(payload).execute()
        return result.data[0] if result.data else None
    except Exception as e:
        logger.error(f"Error {error_context}: {e}")
        return None


def _update(table, row_id, updates, error_context, stamp=True):
    try:
        if stamp:
            updates = {**updates, "updated_at": datetime.utcnow().isoformat()}
        result = supabase.table(table).update(updates).eq("id", row_id).execute()
        return result.data[0] if result.data else None
    except Exception as e:
        logger.error(f"Error {error_context}: {e}")
        return None


# ============ REGION ============

def get_all_regions():
    return _select("regions", "getting regions", lambda q: q.eq("active", True))


def get_region(code):
    return _select_one("regions", "getting region", lambda q: q.eq("code", code))


def get_region_distance(from_code, to_code):
    if not from_code or not to_code:
        return None
    row = _select_one(
        "region_distances",
        "getting distance",
        lambda q: q.eq("from_region", from_code).eq("to_region", to_code),
    )
    if row:
        return row.get("distance_km")
    row = _select_one(
        "region_distances",
        "getting reverse distance",
        lambda q: q.eq("from_region", to_code).eq("to_region", from_code),
    )
    return row.get("distance_km") if row else None


# ============ CATEGORIES ============

def get_all_categories():
    return _select("categories", "getting categories", lambda q: q.eq("active", True).order("id"))


def get_category(category_id):
    return _select_one("categories", "getting category", lambda q: q.eq("id", category_id))


# ============ USERS ============

def get_user_by_phone(phone):
    return _select_one("users", "getting user", lambda q: q.eq("whatsapp_number", phone))


def get_user_by_id(user_id):
    return _select_one("users", "getting user", lambda q: q.eq("id", user_id))


def create_user(phone):
    return _insert("users", {
        "whatsapp_number": phone,
        "country": config.COUNTRY,
        "country_code": config.COUNTRY_CODE,
        "conversation_state": "awaiting_role",
        "admin_takeover": False,
    }, "creating user")


def get_or_create_user(phone):
    user = get_user_by_phone(phone)
    if not user:
        user = create_user(phone)
    return user


def update_user(user_id, updates):
    return _update("users", user_id, updates, "updating user")


def update_user_region(user_id, region_code, region_name):
    return update_user(user_id, {"region_code": region_code, "region_name": region_name})


def update_user_state(user_id, state):
    return update_user(user_id, {"conversation_state": state})


def update_user_admin_takeover(user_id, takeover):
    return update_user(user_id, {"admin_takeover": takeover})


def update_user_search_scope(user_id, scope):
    return update_user(user_id, {"preferred_search_scope": scope})


def update_user_pending_category(user_id, category_id):
    return update_user(user_id, {"pending_category_id": category_id})


def get_users_by_phones(phones):
    if not phones:
        return []
    return _select("users", "getting users by phones", lambda q: q.in_("whatsapp_number", phones))


# ============ SELLERS ============

def get_seller_by_phone(phone):
    return _select_one("sellers", "getting seller", lambda q: q.eq("whatsapp_number", phone))


def get_seller_by_id(seller_id):
    return _select_one("sellers", "getting seller", lambda q: q.eq("id", seller_id))


def get_sellers_by_ids(seller_ids):
    if not seller_ids:
        return []
    return _select("sellers", "getting sellers by ids", lambda q: q.in_("id", seller_ids))


def is_seller(phone):
    return get_seller_by_phone(phone) is not None


def check_business_name_exists(business_name):
    rows = _select("sellers", "checking business name", lambda q: q.eq("business_name", business_name))
    return len(rows) > 0


def create_seller(phone, business_name):
    return _insert("sellers", {
        "whatsapp_number": phone,
        "business_name": business_name,
        "onboarding_state": "categories",
        "active": True,
        "paused": False,
        "admin_takeover": False,
        "verified": False,
        "trust_score": config.TRUST_SCORE_DEFAULT,
        "completed_deals": 0,
        "dispute_rate": 0.0,
        "temp_data": {},
    }, "creating seller")


def update_seller(seller_id, updates):
    return _update("sellers", seller_id, updates, "updating seller")


def update_seller_onboarding_state(seller_id, state):
    return update_seller(seller_id, {"onboarding_state": state})


def update_seller_temp_data(seller_id, temp_data):
    return update_seller(seller_id, {"temp_data": temp_data})


def merge_seller_temp_data(seller_id, updates):
    seller = get_seller_by_id(seller_id)
    if not seller:
        return None
    current = seller.get("temp_data") or {}
    merged = {**current, **updates}
    return update_seller(seller_id, {"temp_data": merged})


def update_seller_admin_takeover(seller_id, takeover):
    return update_seller(seller_id, {"admin_takeover": takeover})


def update_seller_region(seller_id, region_code, region_name):
    return update_seller(seller_id, {"region_code": region_code, "region_name": region_name})


def update_seller_paused(seller_id, paused):
    return update_seller(seller_id, {"paused": paused})


def complete_seller_onboarding(seller_id, region_code, region_name, category_ids, description):
    return update_seller(seller_id, {
        "region_code": region_code,
        "region_name": region_name,
        "business_description": description,
        "onboarding_state": "complete",
        "temp_data": {},
    })


def approve_seller(seller_id):
    return update_seller(seller_id, {
        "verified": True,
        "verified_at": datetime.utcnow().isoformat(),
        "rejection_reason": None,
    })


def reject_seller(seller_id, reason):
    return update_seller(seller_id, {"active": False, "rejection_reason": reason})


def get_pending_sellers():
    return _select("sellers", "getting pending sellers",
                   lambda q: q.eq("onboarding_state", "complete").eq("verified", False).eq("active", True))


def get_all_sellers():
    return _select("sellers", "getting all sellers",
                   lambda q: q.eq("active", True).order("created_at", desc=True))


def get_sellers_needing_approval_reminder(hours):
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    try:
        result = (
            supabase.table("sellers")
            .select("*")
            .eq("onboarding_state", "complete")
            .eq("verified", False)
            .eq("active", True)
            .lt("created_at", cutoff)
            .execute()
        )
        sellers = result.data or []
        reminder_cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        return [
            s for s in sellers
            if not s.get("last_approval_reminder_at")
            or s["last_approval_reminder_at"] < reminder_cutoff
        ]
    except Exception as e:
        logger.error(f"Error getting sellers needing reminder: {e}")
        return []


def mark_seller_reminded(seller_id):
    return update_seller(seller_id, {"last_approval_reminder_at": datetime.utcnow().isoformat()})


def get_sellers_for_request(request):
    try:
        sellers_result = (
            supabase.table("sellers")
            .select("*")
            .eq("active", True)
            .eq("verified", True)
            .eq("paused", False)
            .eq("onboarding_state", "complete")
            .execute()
        )
        candidates = sellers_result.data or []
        if not candidates:
            return []

        category_id = request.get("category_id")
        seller_ids = [s["id"] for s in candidates]

        cat_result = (
            supabase.table("seller_categories")
            .select("seller_id")
            .eq("category_id", category_id)
            .in_("seller_id", seller_ids)
            .execute()
        )
        sellers_with_category = {row["seller_id"] for row in (cat_result.data or [])}

        buyer_region = request.get("buyer_region_code")
        search_scope = request.get("search_scope", "region_only")

        matching = []
        for seller in candidates:
            if seller["id"] not in sellers_with_category:
                continue

            seller_region = seller.get("region_code")

            if search_scope == "region_only":
                if seller_region != buyer_region:
                    continue
            elif search_scope == "region_and_neighbors":
                neighbors = get_neighbors(buyer_region)
                if seller_region != buyer_region and seller_region not in neighbors:
                    continue

            distance = get_region_distance(buyer_region, seller_region)
            seller["distance_km"] = distance
            matching.append(seller)

        matching.sort(key=lambda s: (s.get("distance_km") or 99999, -(s.get("trust_score") or 0)))
        return matching
    except Exception as e:
        logger.error(f"Error getting sellers for request: {e}")
        return []


def add_seller_category(seller_id, category_id):
    return _insert("seller_categories",
                   {"seller_id": seller_id, "category_id": category_id},
                   "adding seller category")


def get_seller_categories(seller_id):
    rows = _select("seller_categories", "getting seller categories",
                   lambda q: q.eq("seller_id", seller_id))
    return [row["category_id"] for row in rows]


def clear_seller_categories(seller_id):
    try:
        supabase.table("seller_categories").delete().eq("seller_id", seller_id).execute()
        return True
    except Exception as e:
        logger.error(f"Error clearing seller categories: {e}")
        return False


def get_seller_active_offers(seller_id):
    return _select("request_broadcasts", "getting seller offers",
                   lambda q: q.eq("seller_id", seller_id).in_("status", ["pending", "active_offer"]))


# ============ REQUESTS ============

def create_request(user_id, category_id, description, budget, buyer_region_code, buyer_region_name, search_scope):
    return _insert("requests", {
        "user_id": user_id,
        "category_id": category_id,
        "item_description": description,
        "budget": budget,
        "buyer_region_code": buyer_region_code,
        "buyer_region_name": buyer_region_name,
        "search_scope": search_scope,
        "status": "admin_review",
    }, "creating request")


def get_request(request_id):
    return _select_one("requests", "getting request", lambda q: q.eq("id", request_id))


def update_request_status(request_id, status, **kwargs):
    updates = {"status": status, **kwargs}
    return _update("requests", request_id, updates, "updating request status", stamp=False)


def mark_stale_nudge_sent(request_id):
    return _update("requests", request_id, {"stale_nudge_sent": True},
                   "marking stale nudge", stamp=False)


def get_latest_user_request(user_id):
    rows = _select("requests", "getting latest request",
                   lambda q: q.eq("user_id", user_id).order("created_at", desc=True).limit(1))
    return rows[0] if rows else None


def get_user_requests(user_id):
    return _select("requests", "getting user requests",
                   lambda q: q.eq("user_id", user_id).order("created_at", desc=True))


def get_requests_by_status(status):
    return _select("requests", "getting requests by status",
                   lambda q: q.eq("status", status).order("created_at"))


def get_stale_unapproved_requests(hours):
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    return _select("requests", "getting stale unapproved requests",
                   lambda q: q.eq("status", "admin_review").eq("stale_nudge_sent", False).lt("created_at", cutoff))


def get_open_requests_for_autoclose(hours):
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    return _select("requests", "getting open requests",
                   lambda q: q.in_("status", ["broadcast", "offer_pending"]).lt("created_at", cutoff))


# ============ BROADCASTS ============

def create_broadcast(request_id, seller, distance_km):
    return _insert("request_broadcasts", {
        "request_id": request_id,
        "seller_id": seller["id"],
        "seller_business_name": seller["business_name"],
        "seller_region_code": seller.get("region_code"),
        "seller_region_name": seller.get("region_name"),
        "distance_km": distance_km,
        "status": "pending",
    }, "creating broadcast")


def get_broadcast(request_id, seller_id):
    return _select_one("request_broadcasts", "getting broadcast",
                       lambda q: q.eq("request_id", request_id).eq("seller_id", seller_id))


def get_active_offer(request_id):
    return _select_one("request_broadcasts", "getting active offer",
                       lambda q: q.eq("request_id", request_id).eq("status", "active_offer"))


def claim_active_offer(broadcast_id, price, note, photo_url):
    expires = datetime.utcnow() + timedelta(hours=config.OFFER_EXPIRY_HOURS)
    result = supabase.rpc("claim_active_offer", {
        "p_broadcast_id": broadcast_id,
        "p_price": price,
        "p_note": note,
        "p_photo_url": photo_url,
        "p_expires_at": expires.isoformat(),
    }).execute()

    if not result.data:
        raise RuntimeError(f"claim_active_offer returned no data for broadcast {broadcast_id}")

    row = result.data[0]
    return row["claimed"], row["rank"]


def update_broadcast_status(broadcast_id, status):
    return _update("request_broadcasts", broadcast_id, {"status": status},
                   "updating broadcast status", stamp=False)


def get_pending_offers(request_id):
    return _select("request_broadcasts", "getting pending offers",
                   lambda q: q.eq("request_id", request_id).eq("status", "pending")
                              .not_.is_("responded_at", "null").order("offer_rank"))


def has_broadcast_responses(request_id):
    rows = _select("request_broadcasts", "checking responses",
                   lambda q: q.eq("request_id", request_id)
                              .not_.is_("responded_at", "null").limit(1))
    return len(rows) > 0


def get_expired_offers():
    now = datetime.utcnow().isoformat()
    return _select("request_broadcasts", "getting expired offers",
                   lambda q: q.eq("status", "active_offer").lt("expires_at", now))


# ============ DEALS ============

def create_deal(request_id, seller_id, final_price):
    return _insert("deals", {
        "request_id": request_id,
        "seller_id": seller_id,
        "final_price": final_price,
        "status": "agreed",
    }, "creating deal")


def get_deal_by_request(request_id):
    return _select_one("deals", "getting deal", lambda q: q.eq("request_id", request_id))


def update_deal_status(deal_id, status, **kwargs):
    return _update("deals", deal_id, {"status": status, **kwargs}, "updating deal", stamp=False)


def get_expired_delivery_windows():
    now = datetime.utcnow().isoformat()
    return _select("deals", "getting expired windows",
                   lambda q: q.eq("status", "delivery_window").lt("delivery_deadline", now))


def get_stale_paid_deals(hours):
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    return _select("deals", "getting stale paid deals",
                   lambda q: q.eq("status", "paid").eq("payment_nudge_sent", False).lt("paid_at", cutoff))


def mark_payment_nudge_sent(deal_id):
    return _update("deals", deal_id, {"payment_nudge_sent": True}, "marking nudge", stamp=False)


def get_seller_silent_deals(hours):
    cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
    return _select("deals", "getting silent deals",
                   lambda q: q.eq("status", "paid").eq("shipping_reminder_sent", False).lt("paid_at", cutoff))


def mark_shipping_reminder_sent(deal_id):
    return _update("deals", deal_id, {"shipping_reminder_sent": True},
                   "marking shipping reminder", stamp=False)


# ============ MESSAGES ============

def log_message(request_id, from_number, to_number, direction, body):
    return _insert("messages", {
        "request_id": request_id,
        "from_number": from_number,
        "to_number": to_number,
        "direction": direction,
        "body": body,
    }, "logging message")


def get_recent_message_count(phone, seconds):
    try:
        cutoff = (datetime.utcnow() - timedelta(seconds=seconds)).isoformat()
        result = (
            supabase.table("messages")
            .select("id")
            .eq("from_number", phone)
            .eq("direction", "inbound")
            .gte("sent_at", cutoff)
            .execute()
        )
        return len(result.data or [])
    except Exception as e:
        logger.error(f"Error counting messages: {e}")
        return 0


# ============ ADMIN STATE ============

def get_admin_state():
    rows = _select("admin_state", "getting admin state", lambda q: q.limit(1))
    if rows:
        return rows[0]
    created = _insert("admin_state", {"pending_command": None}, "creating admin state")
    return created or {"pending_command": None}


def update_admin_state(pending_command):
    state = get_admin_state()
    if not state or not state.get("id"):
        return None
    return _update("admin_state", state["id"], {"pending_command": pending_command},
                   "updating admin state", stamp=False)


def get_autopilot():
    state = get_admin_state()
    return bool(state.get("autopilot")) if state else False


def set_autopilot(enabled):
    state = get_admin_state()
    if not state or not state.get("id"):
        return None
    return _update("admin_state", state["id"], {"autopilot": enabled},
                   "setting autopilot", stamp=False)


# ============ IDEMPOTENCY ============

def claim_message(message_id):
    try:
        supabase.table("processed_messages").insert({"message_id": message_id}).execute()
        return True
    except Exception as e:
        if "duplicate" in str(e).lower() or "unique" in str(e).lower():
            return False
        logger.error(f"Error claiming message {message_id}: {e}")
        return True


# ============ TRUST SCORE ============

def update_trust_score(seller_id, delta):
    seller = get_seller_by_id(seller_id)
    if not seller:
        return
    new_score = max(0, min(100, (seller.get("trust_score") or 50) + delta))
    update_seller(seller_id, {"trust_score": new_score})


def increment_completed_deals(seller_id):
    seller = get_seller_by_id(seller_id)
    if not seller:
        return
    update_seller(seller_id, {"completed_deals": (seller.get("completed_deals") or 0) + 1})


# ============ STATS ============

def get_stats_for_period(start_iso, end_iso=None):
    try:
        end_iso = end_iso or datetime.utcnow().isoformat()

        reqs = supabase.table("requests").select("id").gte("created_at", start_iso).lte("created_at", end_iso).execute()
        deals = supabase.table("deals").select("final_price, status, created_at").gte("created_at", start_iso).lte("created_at", end_iso).execute()
        sellers = supabase.table("sellers").select("id").gte("created_at", start_iso).lte("created_at", end_iso).execute()

        total_revenue = sum(
            d.get("final_price", 0) for d in (deals.data or [])
            if d.get("status") in ("paid", "delivery_window", "closed_successful")
        )

        return {
            "requests": len(reqs.data or []),
            "deals": len([d for d in (deals.data or []) if d.get("status") != "closed_failed"]),
            "revenue": total_revenue,
            "new_sellers": len(sellers.data or []),
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return {"requests": 0, "deals": 0, "revenue": 0, "new_sellers": 0}