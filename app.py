"""
OOAK — WhatsApp Marketplace Bot (Ghana)
"""
from datetime import datetime, timedelta
import hashlib
import hmac
import random
import re
import logging
import threading
import time
import os

from flask import Flask, request as flask_request, jsonify

import config
from regions import (
    GHANA_REGIONS, REGION_ORDER, get_region_name, get_region_capital,
    get_neighbors, detect_region_from_text, build_region_menu,
    region_from_menu_choice
)
from supabase_client import (
    get_all_regions, get_region, get_region_distance,
    get_all_categories, get_category,
    get_user_by_phone, get_user_by_id, get_or_create_user, update_user,
    update_user_region, update_user_state, update_user_admin_takeover,
    update_user_search_scope, update_user_pending_category,
    get_users_by_phones,
    get_seller_by_phone, get_seller_by_id, get_sellers_by_ids, is_seller,
    check_business_name_exists, create_seller, update_seller,
    update_seller_onboarding_state, update_seller_temp_data,
    merge_seller_temp_data,
    update_seller_admin_takeover, update_seller_region,
    update_seller_paused, complete_seller_onboarding,
    approve_seller, reject_seller,
    get_pending_sellers, get_all_sellers,
    get_sellers_needing_approval_reminder, mark_seller_reminded,
    get_sellers_for_request, add_seller_category, get_seller_categories,
    get_seller_active_offers, get_requests_by_status,
    create_request, get_request, update_request_status,
    get_latest_user_request, get_user_requests,
    get_stale_unapproved_requests, mark_stale_nudge_sent,
    create_broadcast, get_broadcast, get_active_offer, claim_active_offer,
    update_broadcast_status, get_pending_offers, has_broadcast_responses,
    get_expired_offers,
    create_deal, get_deal_by_request, update_deal_status,
    get_expired_delivery_windows, get_stale_paid_deals,
    mark_payment_nudge_sent, get_seller_silent_deals, mark_shipping_reminder_sent,
    log_message, get_admin_state, update_admin_state, claim_message,
    get_recent_message_count, get_autopilot, set_autopilot,
    update_trust_score, increment_completed_deals,
    get_stats_for_period,
)
from whatsapp import (
    send_whatsapp, send_whatsapp_list_safe, send_whatsapp_image_safe,
    send_whatsapp_buttons_safe, get_whatsapp_media_url, normalize,
    send_whatsapp_safe,
)
import sim_bridge

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

config.validate()

app = Flask(__name__)


# ============ HELPERS ============

def get_from_number():
    return config.WHATSAPP_PHONE_NUMBER_ID


def reply(to_number, body, request_id=None):
    if sim_bridge.capture(to_number, body):
        return True
    success = send_whatsapp_safe(to_number, body, critical=(request_id is not None))
    if success:
        log_message(request_id, get_from_number(), to_number, "outbound", body)
    return success


def reply_image(to_number, image_url, caption="", request_id=None):
    if sim_bridge.capture(to_number, f"[image] {caption}"):
        return True
    success = send_whatsapp_image_safe(to_number, image_url, caption, critical=(request_id is not None))
    if success and request_id:
        log_message(request_id, get_from_number(), to_number, "outbound", f"[image] {caption}")
    return success


def extract_budget(text):
    text_lower = text.lower()
    patterns = [
        r'budget\s*[:]?\s*[of]?\s*([\d,]+)',
        r'(?:ghs|cedis|¢)\s*([\d,]+)',
        r'([\d,]+)\s*(?:ghs|cedis|¢)',
        r'(?:around|about|~)\s*([\d,]+)',
        r'(?:max|up to)\s*([\d,]+)',
        r'\b([\d,]+)\b'
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            if isinstance(match, tuple):
                match = next((m for m in match if m), None)
            if match:
                cleaned = match.replace(',', '').strip()
                try:
                    return float(cleaned)
                except ValueError:
                    continue
    return None


def get_scope_label(scope):
    return config.SEARCH_SCOPES.get(scope, scope)


def is_rate_limited(phone):
    if normalize(phone) == normalize(config.ADMIN_WHATSAPP_NUMBER):
        return False
    try:
        count = get_recent_message_count(phone, config.RATE_LIMIT_WINDOW_SECONDS)
        return count > config.RATE_LIMIT_MAX_MESSAGES
    except Exception:
        return False


def _admin_context(admin_number, req_id, need_deal=False, need_seller=False):
    req = get_request(req_id)
    if not req:
        reply(admin_number, f"Request #{req_id} not found.")
        return None
    user = get_user_by_id(req["user_id"])
    if not user:
        reply(admin_number, "User not found.")
        return None

    ctx = {"req": req, "user": user}

    if need_deal:
        deal = get_deal_by_request(req_id)
        if not deal:
            reply(admin_number, f"No deal for request #{req_id}.")
            return None
        ctx["deal"] = deal
        if need_seller:
            ctx["seller"] = get_seller_by_id(deal["seller_id"])

    return ctx


def is_autopilot_on():
    if config.AUTO_ADMIN:
        return True
    try:
        return get_autopilot()
    except Exception:
        return False


# ============ WEBHOOK ============

def is_valid_meta_signature(req):
    if not config.WHATSAPP_APP_SECRET:
        return False
    signature_header = req.headers.get("X-Hub-Signature-256", "")
    if not signature_header.startswith("sha256="):
        return False
    their_signature = signature_header.removeprefix("sha256=")
    expected_signature = hmac.new(
        config.WHATSAPP_APP_SECRET.encode("utf-8"),
        req.get_data(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected_signature, their_signature)


@app.route("/webhook", methods=["GET"])
def webhook_verify():
    mode = flask_request.args.get("hub.mode")
    token = flask_request.args.get("hub.verify_token")
    challenge = flask_request.args.get("hub.challenge")
    if mode == "subscribe" and token == config.WHATSAPP_VERIFY_TOKEN:
        return (challenge, 200)
    return ("Forbidden", 403)


@app.route("/webhook", methods=["POST"])
def webhook():
    if not is_valid_meta_signature(flask_request):
        return ("Forbidden", 403)

    payload = flask_request.get_json(silent=True) or {}
    message, contact = extract_message(payload)
    if message is None:
        return ("", 200)

    from_number = normalize(message.get("from", ""))
    message_id = message.get("id")
    msg_type = message.get("type")

    body = ""
    media_id = None
    if msg_type == "interactive":
        interactive = message.get("interactive") or {}
        selection = interactive.get("list_reply") or interactive.get("button_reply") or {}
        body = (selection.get("id") or "").strip()
    elif msg_type == "image":
        image_obj = message.get("image") or {}
        media_id = image_obj.get("id")
        body = (image_obj.get("caption") or "").strip()
    elif msg_type == "text":
        body = ((message.get("text") or {}).get("body") or "").strip()

    if not from_number or (not body and not media_id):
        return ("", 200)

    if not claim_message(message_id):
        return ("", 200)

    log_message(None, from_number, get_from_number(), "inbound", body or f"[{msg_type}]")

    if is_rate_limited(from_number):
        logger.warning(f"Rate limited: {from_number}")
        return ("", 200)

    auto_close_expired_deals()
    check_stale_items()
    check_expired_offers()
    check_pending_sellers_reminder()
    check_stale_unapproved_requests()

    if from_number == normalize(config.ADMIN_WHATSAPP_NUMBER):
        handle_admin(from_number, body)
    elif is_seller(from_number):
        handle_seller(from_number, body, media_id)
    else:
        handle_customer(from_number, body)

    return ("", 200)


def extract_message(payload):
    try:
        value = payload["entry"][0]["changes"][0]["value"]
        messages = value.get("messages")
        if not messages:
            return None, None
        contacts = value.get("contacts") or [{}]
        return messages[0], contacts[0]
    except (KeyError, IndexError, TypeError):
        return None, None

@app.route("/health", methods=["GET"])
def health_check():
    # PURE HEALTH CHECK: Fast, no database calls.
    return jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat()}), 200


# ==========================================
# ADD THIS NEW ROUTE RIGHT HERE:
# ==========================================
@app.route("/tick", methods=["GET"])
def tick():
    # This is where the heavy maintenance goes.
    try:
        get_all_regions()
        auto_close_expired_deals()
        check_stale_items()
        check_expired_offers()
        check_pending_sellers_reminder()
        check_stale_unapproved_requests()
        
        # ONLY THIS LINE CHANGES: We return a tiny "OK" instead of a big JSON report.
        return "OK", 200
        
    except Exception as e:
        # If it crashes, just return a short error
        return f"Error: {str(e)}", 500

# ============ CUSTOMER ============

def handle_customer(from_number, body):
    user = get_or_create_user(from_number)
    if not user:
        reply(from_number, "Database error. Please try again.")
        return

    if user.get("admin_takeover"):
        active_req = get_latest_user_request(user["id"])
        label = active_req["id"] if active_req else "?"
        reply(config.ADMIN_WHATSAPP_NUMBER, f"Customer msg (req #{label}): {body}")
        return

    text = body.strip()
    text_lower = text.lower()

    if text_lower in ("help", "human", "agent"):
        trigger_customer_handoff(user)
        return

    if text_lower in ("menu", "start", "hi", "hello", "restart"):
        update_user_state(user["id"], "awaiting_role")
        send_role_menu(user)
        return

    if text_lower in ("my orders", "orders"):
        show_user_orders(user)
        return

    if text_lower.startswith("status "):
        parts = text_lower.split()
        if len(parts) >= 2 and parts[1].isdigit():
            show_order_status(user, int(parts[1]))
            return

    if text_lower == "scope":
        update_user_state(user["id"], "awaiting_scope")
        reply(from_number, "Where should we search for sellers?\n\n" + build_scope_menu())
        return

    if text_lower == "cancel":
        update_user_state(user["id"], "idle")
        reply(from_number, "Cancelled. Send 'menu' to start over.")
        return

    if text_lower == "policies":
        show_policies(from_number, "buyer")
        return

    if text_lower in ("profile", "my profile"):
        show_user_profile(user)
        return

    if text_lower == "feedback":
        reply(from_number, "Send your feedback as a message. Admin will read it.")
        return

    if text_lower in ("change region", "update region", "region"):
        update_user_state(user["id"], "awaiting_region")
        reply(from_number, "Which region are you in?\n\n" + build_region_menu())
        return

    detected = detect_region_from_text(text)
    if detected and detected != user.get("region_code") and user.get("region_code"):
        update_user_region(user["id"], detected, get_region_name(detected))
        reply(from_number, f"✅ Region updated to {get_region_name(detected)}!")
        user = get_user_by_id(user["id"])

    if text_lower.startswith("accept ") or text_lower.startswith("reject "):
        parts = text_lower.split()
        if len(parts) == 2 and parts[1].isdigit():
            req_id = int(parts[1])
            if text_lower.startswith("accept "):
                customer_accept(from_number, req_id)
            else:
                customer_reject(from_number, req_id)
            return
        reply(from_number, "Please reply: accept <id> or reject <id>")
        return

    if text_lower.startswith("received ") or text_lower.startswith("dispute "):
        parts = text_lower.split()
        if len(parts) == 2 and parts[1].isdigit():
            req_id = int(parts[1])
            if text_lower.startswith("received "):
                customer_confirm_receipt(from_number, req_id)
            else:
                customer_dispute(from_number, req_id)
            return
        reply(from_number, "Please reply: received <id> or dispute <id>")
        return

    state = user.get("conversation_state", "idle")

    if state == "awaiting_role":
        if text_lower in ("buy", "1", "i want to buy", "🛒 i want to buy"):
            handle_buyer_start(user)
            return
        if text_lower in ("sell", "2", "i want to sell", "🏪 i want to sell"):
            handle_seller_start(user)
            return
        if text_lower in ("about", "3"):
            reply(from_number, "OOAK is a WhatsApp marketplace for Ghana. Buy and sell safely. No app needed.")
            send_role_menu(user)
            return
        send_role_menu(user)
        return

    if state == "seller_business_name":
        business_name = text.strip()

        if len(business_name) < 3:
            reply(from_number, "Business name too short. Please try again.")
            return

        if check_business_name_exists(business_name):
            reply(from_number,
                  "That business name is already taken.\n"
                  "Please choose a different name.")
            return

        seller = create_seller(user["whatsapp_number"], business_name)
        if not seller:
            reply(from_number, "Error creating your business. Please try again.")
            return

        reply(from_number,
              f"✅ {business_name} saved!\n\n"
              f"What do you sell? Reply with numbers (comma-separated):\n"
              + build_category_menu())

        update_seller_onboarding_state(seller["id"], "categories")
        update_user_state(user["id"], "idle")
        return

    if state == "awaiting_region":
        code = region_from_menu_choice(text)
        if not code:
            reply(from_number, "Please reply with a number:\n\n" + build_region_menu())
            return
        update_user_region(user["id"], code, get_region_name(code))
        reply(from_number, f"✅ {get_region_name(code)} saved!")
        update_user_state(user["id"], "awaiting_category")
        user = get_user_by_id(user["id"])
        send_category_menu(user)
        return

    if state == "awaiting_category":
        cats = get_all_categories()
        if not text.isdigit() or not (1 <= int(text) <= len(cats)):
            send_category_menu(user, "Please choose a number:")
            return
        chosen = cats[int(text) - 1]
        update_user_pending_category(user["id"], chosen["id"])
        update_user_state(user["id"], "awaiting_details")

        examples = {
            "phones": [
                'iPhone 12 128GB, budget 2500',
                'Samsung Galaxy S21, budget 3000',
                'Tecno Spark 10, budget 900',
                'Google Pixel 7, budget 4200',
                'iPhone 14 Pro Max, budget 8000',
            ],
            "consoles": [
                'PS5 Disc Edition, budget 4500',
                'Xbox Series X, budget 4200',
                'Nintendo Switch OLED, budget 3200',
                'PS4 Pro with 2 controllers, budget 2500',
                'PS5 Digital + extra pad, budget 4800',
            ],
            "computers": [
                'MacBook Air M2, budget 6500',
                'Dell XPS 13, budget 5500',
                'HP Pavilion i5, budget 3800',
                'Lenovo ThinkPad used, budget 2200',
                'MacBook Pro 14" M3, budget 15000',
            ],
            "other": [
                'Nike Air Force 1 size 42, budget 600',
                'Sony WH-1000XM4 headphones, budget 1800',
                'Nike Dunk Low panda, budget 1200',
                'Apple Watch Series 9, budget 3200',
                'Adidas Ultraboost size 43, budget 800',
            ],
        }

        openers = ["Nice pick!", "Great choice!", "Cool!", "Alright!", "Got it!"]
        opener = random.choice(openers)
        category_examples = examples.get(chosen["code"], ['anything you need, budget 1000'])
        example = random.choice(category_examples)

        reply(from_number,
              f"{chosen['emoji']} {chosen['name']} — {opener}\n\n"
              f"Tell me what you want and your budget.\n"
              f"Example: \"{example}\"")
        return

    if state == "awaiting_details":
        budget = extract_budget(text_lower)
        category_id = user.get("pending_category_id")
        category = get_category(category_id) if category_id else None
        scope = user.get("preferred_search_scope", config.DEFAULT_SEARCH_SCOPE)

        new_req = create_request(
            user_id=user["id"],
            category_id=category_id,
            description=body,
            budget=budget,
            buyer_region_code=user.get("region_code"),
            buyer_region_name=user.get("region_name"),
            search_scope=scope,
        )
        if not new_req:
            reply(from_number, "Error saving request. Try again.")
            return

        update_user_state(user["id"], "idle")
        reply(from_number,
              f"✅ Request #{new_req['id']} sent for review.\n"
              f"📍 Searching: {get_scope_label(scope)}\n"
              f"We'll notify you when offers come in.")

        cat_label = category["name"] if category else "Uncategorized"
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"🆕 REQUEST #{new_req['id']}\n"
              f"From: {from_number}\n"
              f"Region: {user.get('region_name')}\n"
              f"Category: {cat_label}\n"
              f"Details: {body}\n"
              f"Budget: {budget or 'not specified'}\n"
              f"Scope: {get_scope_label(scope)}\n\n"
              f"Reply 'approve {new_req['id']}' to broadcast.")
        return

    if state == "awaiting_scope":
        if text in ("1", "2", "3"):
            scope_map = {"1": "region_only", "2": "region_and_neighbors", "3": "anywhere"}
            scope = scope_map[text]
            update_user_search_scope(user["id"], scope)
            update_user_state(user["id"], "idle")
            reply(from_number, f"✅ Search scope: {get_scope_label(scope)}")
            return
        reply(from_number, "Please reply 1, 2, or 3.")
        return

    update_user_state(user["id"], "awaiting_role")
    send_role_menu(user)


def send_role_menu(user):
    reply(user["whatsapp_number"],
          "👋 Welcome to OOAK!\n"
          "One Of A Kind Marketplace.\n\n"
          "What would you like to do?\n\n"
          "1. 🛒 I want to buy\n"
          "2. 🏪 I want to sell\n"
          "3. ℹ️ About OOAK")


def build_scope_menu():
    return (
        "1. 🟢 My region only\n"
        "2. 🟡 My region + nearby\n"
        "3. 🔴 Anywhere in Ghana"
    )


def send_category_menu(user, intro=None):
    cats = get_all_categories()
    if not cats:
        reply(user["whatsapp_number"], "No categories set up yet.")
        return
    lines = [intro] if intro else ["What are you looking for?"]
    lines.append("\nReply with a number:")
    for i, c in enumerate(cats, start=1):
        lines.append(f"{i}. {c['emoji']} {c['name']}")
    reply(user["whatsapp_number"], "\n".join(lines))


def handle_buyer_start(user):
    if not user.get("region_code"):
        update_user_state(user["id"], "awaiting_region")
        reply(user["whatsapp_number"], "Which region are you in?\n\n" + build_region_menu())
        return
    update_user_state(user["id"], "awaiting_category")
    send_category_menu(user, f"Great! You're in {user['region_name']}.")


def handle_seller_start(user):
    existing = get_seller_by_phone(user["whatsapp_number"])
    if existing:
        reply(user["whatsapp_number"], "You're already a seller. Send 'menu' to see your dashboard.")
        return
    reply(user["whatsapp_number"],
          "🏪 Welcome to OOAK Sellers!\n\n"
          "Let's set up your business.\n\n"
          "What's your business name?")
    update_user_state(user["id"], "seller_business_name")


def show_user_orders(user):
    reqs = get_user_requests(user["id"])
    if not reqs:
        reply(user["whatsapp_number"], "You have no orders yet.")
        return
    lines = ["📋 Your Orders:\n"]
    for r in reqs[:10]:
        status_emoji = {
            "admin_review": "⏳",
            "broadcast": "📢",
            "offer_pending": "💰",
            "closed": "✅",
        }.get(r.get("status"), "•")
        lines.append(f"{status_emoji} #{r['id']} — {r['item_description'][:40]}")
    reply(user["whatsapp_number"], "\n".join(lines))


def show_order_status(user, req_id):
    req = get_request(req_id)
    if not req or req["user_id"] != user["id"]:
        reply(user["whatsapp_number"], f"Request #{req_id} not found.")
        return
    reply(user["whatsapp_number"],
          f"📦 Order #{req_id}\n"
          f"Status: {req.get('status')}\n"
          f"Item: {req.get('item_description')}\n"
          f"Budget: {req.get('budget') or 'N/A'}")


def show_user_profile(user):
    reply(user["whatsapp_number"],
          f"👤 Your Profile\n\n"
          f"📞 {user['whatsapp_number']}\n"
          f"📍 Region: {user.get('region_name') or 'Not set'}\n"
          f"🔎 Search scope: {get_scope_label(user.get('preferred_search_scope', 'region_only'))}")


def show_policies(to_number, role):
    if role == "buyer":
        reply(to_number,
              "📜 OOAK Buyer Policies\n\n"
              "✅ Full refund if:\n"
              "  • Item not as described\n"
              "  • Damaged in transit\n"
              "  • Never arrived\n"
              "  • Wrong item sent\n\n"
              "❌ No refund if:\n"
              "  • You changed your mind\n"
              "  • You damaged the item\n\n"
              "🛡️ Confirm receipt within 48h or deal auto-completes.")
    else:
        reply(to_number,
              "📜 OOAK Seller Policies\n\n"
              "✅ Ship within 48h of payment\n"
              "✅ Photos build trust\n"
              "✅ Respond promptly\n\n"
              "❌ No fake listings\n"
              "❌ No scams\n\n"
              "Violations = permanent ban.")


def trigger_customer_handoff(user):
    update_user_admin_takeover(user["id"], True)
    recent = get_latest_user_request(user["id"])
    req_id = recent["id"] if recent else None
    reply(user["whatsapp_number"], "Connecting you with a real person now...")
    reply(config.ADMIN_WHATSAPP_NUMBER,
          f"🆘 Customer {user['whatsapp_number']} (req #{req_id}) needs help.")


# ============ CUSTOMER ACTIONS ============

def customer_accept(from_number, req_id):
    active = get_active_offer(req_id)
    if not active:
        reply(from_number, "No active offer.")
        return
    seller = get_seller_by_id(active["seller_id"])
    if not seller:
        reply(from_number, "Seller not found.")
        return

    create_deal(req_id, seller["id"], active["price"])
    update_broadcast_status(active["id"], "accepted")
    update_request_status(req_id, "closed", matched_at=datetime.utcnow().isoformat())

    reply(from_number,
          f"✅ Deal confirmed for request #{req_id}!\n\n"
          f"💰 Price: GHS {active['price']}\n"
          f"🏪 Seller: {seller['business_name']}\n\n"
          f"We'll connect you with the seller shortly.")
    reply(seller["whatsapp_number"],
          f"🎉 Your offer on request #{req_id} was accepted!\n"
          f"We'll arrange payment and delivery.")
    reply(config.ADMIN_WHATSAPP_NUMBER,
          f"💰 DEAL AGREED — Request #{req_id}\n"
          f"Seller: {seller['business_name']}\n"
          f"Price: GHS {active['price']}\n\n"
          f"Reply 'paid {req_id}' when payment received.")

    if is_autopilot_on():
        _auto_advance_deal(req_id)


def _auto_advance_deal(req_id):
    def chain():
        time.sleep(2)
        mark_paid(config.ADMIN_WHATSAPP_NUMBER, req_id)
        time.sleep(2)
        mark_handoff(config.ADMIN_WHATSAPP_NUMBER, req_id)
        time.sleep(3)
        deal = get_deal_by_request(req_id)
        if deal and deal.get("status") == "delivery_window":
            req = get_request(req_id)
            if req:
                customer_confirm_receipt(req_id, req_id)
    threading.Thread(target=chain, daemon=True).start()


def customer_reject(from_number, req_id):
    active = get_active_offer(req_id)
    if not active:
        reply(from_number, "No active offer.")
        return

    update_broadcast_status(active["id"], "rejected_by_customer")
    seller = get_seller_by_id(active["seller_id"])
    if seller:
        reply(seller["whatsapp_number"], f"Customer passed on request #{req_id}.")

    pending = get_pending_offers(req_id)
    if pending:
        next_offer = pending[0]
        update_broadcast_status(next_offer["id"], "active_offer")
        next_seller = get_seller_by_id(next_offer["seller_id"])
        send_offer_to_customer(from_number, req_id, next_offer, next_seller)
        reply(config.ADMIN_WHATSAPP_NUMBER, f"Request #{req_id}: next offer sent.")
    else:
        reply(from_number, f"No more offers for request #{req_id} yet. We'll keep looking.")
        reply(config.ADMIN_WHATSAPP_NUMBER, f"Request #{req_id}: no other offers.")


def send_offer_to_customer(customer_number, req_id, offer, seller):
    distance = offer.get("distance_km")
    if distance is None:
        badge = "🔴"
    elif distance < 50:
        badge = "🟢"
    elif distance < 300:
        badge = "🟡"
    else:
        badge = "🔴"

    msg = (
        f"📱 Offer for request #{req_id}\n\n"
        f"🏪 {seller['business_name']}\n"
        f"{badge} 📍 {seller.get('region_name', 'Unknown')}\n"
        f"⭐ Trust: {seller.get('trust_score', 50):.1f}/100\n"
        f"✅ Deals: {seller.get('completed_deals', 0)}\n\n"
        f"💰 Price: GHS {offer['price']}\n"
    )
    if offer.get("response_note"):
        msg += f"\n📝 {offer['response_note']}\n"
    msg += f"\nReply 'accept {req_id}' or 'reject {req_id}'"

    if offer.get("photo_url"):
        reply_image(customer_number, offer["photo_url"], msg, request_id=req_id)
    else:
        reply(customer_number, msg, request_id=req_id)


def customer_confirm_receipt(from_number, req_id):
    deal = get_deal_by_request(req_id)
    if not deal or deal.get("status") != "delivery_window":
        reply(from_number, f"Nothing pending for request #{req_id}.")
        return
    update_deal_status(deal["id"], "closed_successful",
                       closed_reason="customer_confirmed",
                       closed_at=datetime.utcnow().isoformat())
    update_trust_score(deal["seller_id"], config.TRUST_SCORE_COMPLETED_DEAL)
    increment_completed_deals(deal["seller_id"])

    req = get_request(req_id)
    if req:
        user = get_user_by_id(req["user_id"])
        seller = get_seller_by_id(deal["seller_id"])
        if user:
            reply(user["whatsapp_number"], f"✅ Request #{req_id} complete. Thank you!")
        if seller:
            reply(seller["whatsapp_number"], f"✅ Request #{req_id} complete. Thank you!")
    reply(config.ADMIN_WHATSAPP_NUMBER, f"Request #{req_id}: customer confirmed.")


def customer_dispute(from_number, req_id):
    deal = get_deal_by_request(req_id)
    if not deal or deal.get("status") not in ("handoff_pending", "delivery_window", "paid"):
        reply(from_number, f"Nothing to dispute for #{req_id}.")
        return
    update_deal_status(deal["id"], "closed_failed",
                       closed_reason="customer_disputed",
                       closed_at=datetime.utcnow().isoformat())
    update_trust_score(deal["seller_id"], config.TRUST_SCORE_DISPUTE_OPENED)

    reply(from_number,
          f"We're sorry. Request #{req_id} flagged.\n\n"
          f"Please send evidence:\n"
          f"• Photos\n"
          f"• Screenshots\n"
          f"• Description of issue")
    reply(config.ADMIN_WHATSAPP_NUMBER,
          f"⚠️ DISPUTE — Request #{req_id}. Follow up urgently.")


# ============ SELLER ============

def handle_seller(from_number, body, media_id=None):
    seller = get_seller_by_phone(from_number)
    if not seller:
        handle_customer(from_number, body)
        return

    if seller.get("admin_takeover"):
        reply(config.ADMIN_WHATSAPP_NUMBER, f"Seller ({seller['business_name']}): {body}")
        return

    if seller.get("onboarding_state") != "complete":
        handle_seller_onboarding(seller, body)
        return

    text = body.strip().lower()
    parts = text.split()

    if text in ("help", "human", "agent"):
        trigger_seller_handoff(seller)
        return

    if text in ("menu", "start", "hi", "hello"):
        send_seller_menu(seller)
        return

    if text in ("my offers", "offers"):
        show_seller_offers(seller)
        return

    if text in ("my deals", "deals"):
        show_seller_deals(seller)
        return

    if text == "stats":
        show_seller_stats(seller)
        return

    if text in ("pause", "stop"):
        update_seller_paused(seller["id"], True)
        reply(from_number, "⏸️ Paused. You won't get new requests. Send 'resume' to start again.")
        return

    if text in ("resume", "start again"):
        update_seller_paused(seller["id"], False)
        reply(from_number, "▶️ Resumed! You'll start receiving requests.")
        return

    if text in ("change region", "region"):
        update_seller(seller["id"], {"onboarding_state": "region"})
        reply(from_number, "Which region are you in?\n\n" + build_region_menu())
        return

    if text == "policies":
        show_policies(from_number, "seller")
        return

    if text == "update profile":
        reply(from_number,
              "What do you want to update?\n"
              "1. Categories\n"
              "2. Description\n"
              "3. Region")
        return

    if len(parts) >= 3 and parts[0] == "offer" and parts[1].isdigit():
        req_id = int(parts[1])
        try:
            price = float("".join(c for c in parts[2] if c.isdigit() or c == "."))
        except ValueError:
            reply(from_number, "Invalid price. Use: offer <id> <price>")
            return
        note = " ".join(parts[3:]) if len(parts) > 3 else None

        photo_url = None
        if media_id:
            photo_url = get_whatsapp_media_url(media_id)

        submit_seller_offer(seller, req_id, price, note, photo_url)
        return

    reply(from_number,
          "Commands:\n"
          "• offer <id> <price>\n"
          "• my offers\n"
          "• my deals\n"
          "• stats\n"
          "• pause / resume\n"
          "• menu")


def handle_seller_onboarding(seller, body):
    state = seller.get("onboarding_state")
    temp = seller.get("temp_data") or {}
    text = body.strip()

    if state == "categories":
        cats = get_all_categories()
        chosen = []
        for token in text.replace(" ", "").split(","):
            if token.isdigit() and 1 <= int(token) <= len(cats):
                chosen.append(cats[int(token) - 1]["id"])
        if not chosen:
            reply(seller["whatsapp_number"], "Please choose numbers:\n" + build_category_menu())
            return
        merge_seller_temp_data(seller["id"], {"category_ids": chosen})
        update_seller_onboarding_state(seller["id"], "region")
        reply(seller["whatsapp_number"],
              f"✅ Categories saved!\n\n"
              f"Which region are you in?\n\n" + build_region_menu())
        return

    if state == "region":
        code = region_from_menu_choice(text)
        if not code:
            reply(seller["whatsapp_number"], "Please choose a number:\n\n" + build_region_menu())
            return
        merge_seller_temp_data(seller["id"], {"region_code": code})
        update_seller_onboarding_state(seller["id"], "description")
        reply(seller["whatsapp_number"],
              f"✅ {get_region_name(code)} saved!\n\n"
              f"Write a short description of your business:\n"
              f"Example: \"Original phones, 2-year warranty\"")
        return

    if state == "description":
        seller = get_seller_by_id(seller["id"])
        temp = seller.get("temp_data") or {}
        region_code = temp.get("region_code")
        category_ids = temp.get("category_ids", [])
        region_name = get_region_name(region_code)

        complete_seller_onboarding(seller["id"], region_code, region_name, category_ids, text)

        for cid in category_ids:
            add_seller_category(seller["id"], cid)

        reply(seller["whatsapp_number"], "✅ Profile complete! Waiting for admin approval.")
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"🆕 NEW SELLER PENDING APPROVAL\n\n"
              f"Business: {seller['business_name']}\n"
              f"Region: {region_name}\n"
              f"Categories: {len(category_ids)}\n"
              f"Description: {text}\n"
              f"Phone: {seller['whatsapp_number']}\n\n"
              f"Reply 'approve seller {seller['id']}' or 'reject seller {seller['id']}'")
        return


def build_category_menu():
    cats = get_all_categories()
    return "\n".join(f"{i}. {c['emoji']} {c['name']}" for i, c in enumerate(cats, 1))


def send_seller_menu(seller):
    reply(seller["whatsapp_number"],
          f"🏪 {seller['business_name']}\n\n"
          f"⭐ Trust: {seller.get('trust_score', 50):.1f}\n"
          f"✅ Deals: {seller.get('completed_deals', 0)}\n\n"
          f"Commands:\n"
          f"• my offers\n"
          f"• my deals\n"
          f"• stats\n"
          f"• pause / resume\n"
          f"• update profile")


def show_seller_offers(seller):
    rows = get_seller_active_offers(seller["id"])
    if not rows:
        reply(seller["whatsapp_number"], "No active offers.")
        return
    lines = ["📤 Your Active Offers:\n"]
    for r in rows[:10]:
        status = r.get("status", "?")
        lines.append(f"• Request #{r['request_id']} — GHS {r.get('price', '?')} ({status})")
    reply(seller["whatsapp_number"], "\n".join(lines))


def show_seller_deals(seller):
    reply(seller["whatsapp_number"], "Deals feature coming soon.")


def show_seller_stats(seller):
    reply(seller["whatsapp_number"],
          f"📊 Your Stats\n\n"
          f"⭐ Trust: {seller.get('trust_score', 50):.1f}/100\n"
          f"✅ Deals: {seller.get('completed_deals', 0)}\n"
          f"📍 Region: {seller.get('region_name')}\n"
          f"📱 Categories: {len(get_seller_categories(seller['id']))}")


def trigger_seller_handoff(seller):
    update_seller_admin_takeover(seller["id"], True)
    reply(seller["whatsapp_number"], "Connecting you with our team...")
    reply(config.ADMIN_WHATSAPP_NUMBER, f"🆘 Seller {seller['business_name']} needs help.")


def submit_seller_offer(seller, req_id, price, note, photo_url):
    req = get_request(req_id)
    if not req or req["status"] not in ("broadcast", "offer_pending"):
        reply(seller["whatsapp_number"], f"Request #{req_id} closed.")
        return

    if get_deal_by_request(req_id):
        reply(seller["whatsapp_number"], f"Request #{req_id} already matched.")
        return

    broadcast = get_broadcast(req_id, seller["id"])
    if not broadcast:
        reply(seller["whatsapp_number"], f"You weren't matched to request #{req_id}.")
        return
    if broadcast.get("responded_at"):
        reply(seller["whatsapp_number"], "You already submitted an offer.")
        return

    try:
        claimed, rank = claim_active_offer(broadcast["id"], price, note, photo_url)
    except Exception as e:
        logger.error(f"Failed to claim offer: {e}")
        reply(seller["whatsapp_number"], "Something went wrong. Please try again.")
        return

    if claimed:
        update_request_status(req_id, "offer_pending")
        user = get_user_by_id(req["user_id"])
        updated_offer = get_broadcast(req_id, seller["id"])
        if user:
            send_offer_to_customer(user["whatsapp_number"], req_id, updated_offer, seller)
        reply(seller["whatsapp_number"], f"✅ Offer sent to customer!")
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"Request #{req_id}: {seller['business_name']} offered GHS {price}.")
    else:
        reply(seller["whatsapp_number"],
              f"✅ Offer recorded. You're #{rank} in line — next if customer declines.")


# ============ ADMIN ============

def send_admin_menu(to_number):
    sections = [
        {"title": "Requests", "rows": [
            {"id": "admin_approve", "title": "Approve request", "description": "Broadcast to sellers"},
            {"id": "admin_reject", "title": "Reject request", "description": "Decline"},
        ]},
        {"title": "Deals", "rows": [
            {"id": "admin_paid", "title": "Mark paid", "description": "agreed to paid"},
            {"id": "admin_handoff", "title": "Mark handoff", "description": "paid to delivery"},
            {"id": "admin_cancel", "title": "Cancel deal", "description": "Force-close"},
        ]},
        {"title": "Sellers", "rows": [
            {"id": "admin_sellers", "title": "Pending sellers", "description": "View approvals"},
            {"id": "admin_all_sellers", "title": "All sellers", "description": "View all businesses"},
        ]},
        {"title": "Takeover", "rows": [
            {"id": "admin_takeover_customer", "title": "Takeover customer", "description": "You chat"},
            {"id": "admin_release_customer", "title": "Release customer", "description": "Bot resumes"},
        ]},
        {"title": "Autopilot", "rows": [
            {"id": "admin_autopilot_on", "title": "Autopilot ON", "description": "Bot runs admin steps"},
            {"id": "admin_autopilot_off", "title": "Autopilot OFF", "description": "Manual admin mode"},
        ]},
    ]
    send_whatsapp_list_safe(to_number, "OOAK Admin", "Choose an action:", "Menu", sections)


def handle_admin(from_number, body):
    raw = body.strip()
    text = raw.lower()
    parts = text.split()

    if not parts:
        return

    cmd = parts[0]

    if cmd.startswith("admin_"):
        state = get_admin_state()
        handle_admin_menu_tap(from_number, cmd, state)
        return

    state = get_admin_state()
    if state.get("pending_command"):
        if handle_admin_pending(from_number, state, raw):
            return

    if text in ("menu", "start", "hi", "hello"):
        send_admin_menu(from_number)
        return

    if text == "stats":
        show_admin_stats(from_number)
        return

    if text == "list requests":
        list_pending_requests(from_number)
        return

    if text == "list sellers":
        list_pending_sellers(from_number)
        return

    if text == "list all sellers":
        list_all_sellers(from_number)
        return

    if text == "autopilot":
        on = is_autopilot_on()
        reply(from_number, f"🤖 Autopilot is {'ON' if on else 'OFF'}\n\nToggle with 'autopilot on' or 'autopilot off'.")
        return

    if text == "autopilot on":
        set_autopilot(True)
        reply(from_number, "🤖 Autopilot ON — bot will run admin steps automatically.")
        return

    if text == "autopilot off":
        set_autopilot(False)
        reply(from_number, "🤖 Autopilot OFF — manual admin mode.")
        return

    if cmd == "approve" and len(parts) >= 2:
        if parts[1] == "seller" and len(parts) >= 3 and parts[2].isdigit():
            approve_seller_cmd(from_number, int(parts[2]))
        elif parts[1].isdigit():
            approve_request(from_number, int(parts[1]))
    elif cmd == "reject" and len(parts) >= 2:
        if parts[1] == "seller" and len(parts) >= 3 and parts[2].isdigit():
            reject_seller_cmd(from_number, int(parts[2]))
        elif parts[1].isdigit():
            reject_request(from_number, int(parts[1]))
    elif cmd == "paid" and len(parts) == 2 and parts[1].isdigit():
        mark_paid(from_number, int(parts[1]))
    elif cmd == "handoff" and len(parts) == 2 and parts[1].isdigit():
        mark_handoff(from_number, int(parts[1]))
    elif cmd == "cancel" and len(parts) >= 2 and parts[1].isdigit():
        reason = " ".join(parts[2:]) if len(parts) > 2 else "admin_cancelled"
        cancel_deal(from_number, int(parts[1]), reason)
    elif cmd in ("takeover", "release", "msg"):
        handle_admin_chat_cmd(from_number, raw, parts, cmd)
    else:
        reply(from_number,
              "Type 'menu' for buttons or use:\n"
              "approve <id>\nreject <id>\npaid <id>\nhandoff <id>\n"
              "cancel <id> [reason]\ntakeover <id>\nrelease <id>\n"
              "msg <id> <text>\napprove seller <id>\n"
              "list requests\nlist sellers\nlist all sellers\n"
              "autopilot on|off\nstats")


def handle_admin_menu_tap(from_number, list_id, state):
    if list_id == "admin_autopilot_on":
        set_autopilot(True)
        reply(from_number, "🤖 Autopilot ON.")
        return
    if list_id == "admin_autopilot_off":
        set_autopilot(False)
        reply(from_number, "🤖 Autopilot OFF.")
        return

    actions = {
        "admin_approve", "admin_reject", "admin_paid", "admin_handoff",
        "admin_takeover_customer", "admin_release_customer",
    }
    if list_id in actions:
        update_admin_state(list_id.replace("admin_", ""))
        reply(from_number, "Reply with the request ID.")
    elif list_id == "admin_cancel":
        update_admin_state("cancel")
        reply(from_number, "Reply: <id> [reason]")
    elif list_id == "admin_sellers":
        list_pending_sellers(from_number)
    elif list_id == "admin_all_sellers":
        list_all_sellers(from_number)


def handle_admin_pending(from_number, state, text):
    action = state.get("pending_command")

    if action and action.startswith("reject_seller_reason:"):
        try:
            seller_id = int(action.split(":")[1])
        except (IndexError, ValueError):
            update_admin_state(None)
            reply(from_number, "Something went wrong. Please try again.")
            return True

        reason = text.strip() or "No reason provided"
        seller = get_seller_by_id(seller_id)

        if not seller:
            update_admin_state(None)
            reply(from_number, f"Seller #{seller_id} not found.")
            return True

        reject_seller(seller_id, reason)
        update_admin_state(None)

        reply(from_number, f"✅ Seller {seller['business_name']} rejected.\nReason: {reason}")
        reply(seller["whatsapp_number"],
              f"We're sorry. Your application was not approved.\n\n"
              f"Reason: {reason}\n\n"
              f"You can re-apply anytime with more details.")
        return True

    if action == "cancel":
        tokens = text.split(maxsplit=1)
        if tokens and tokens[0].isdigit():
            update_admin_state(None)
            reason = tokens[1] if len(tokens) > 1 else "admin_cancelled"
            cancel_deal(from_number, int(tokens[0]), reason)
            return True
        reply(from_number, "Reply: <id> [reason]")
        return True

    if not text.isdigit():
        update_admin_state(None)
        return False

    req_id = int(text)
    update_admin_state(None)

    if action == "approve":
        approve_request(from_number, req_id)
    elif action == "reject":
        reject_request(from_number, req_id)
    elif action == "paid":
        mark_paid(from_number, req_id)
    elif action == "handoff":
        mark_handoff(from_number, req_id)
    elif action == "takeover_customer":
        admin_takeover_customer(from_number, req_id)
    elif action == "release_customer":
        admin_release_customer(from_number, req_id)
    return True


def handle_admin_chat_cmd(from_number, raw, parts, cmd):
    id_index = 1
    if len(parts) <= id_index or not parts[id_index].isdigit():
        reply(from_number, f"Format: {cmd} <id>" + (" <msg>" if cmd == "msg" else ""))
        return
    req_id = int(parts[id_index])

    if cmd == "takeover":
        admin_takeover_customer(from_number, req_id)
    elif cmd == "release":
        admin_release_customer(from_number, req_id)
    elif cmd == "msg":
        raw_tokens = raw.split(None, id_index + 1)
        if len(raw_tokens) <= id_index + 1:
            reply(from_number, "Format: msg <id> <message>")
            return
        admin_relay_message(from_number, req_id, raw_tokens[-1])


def admin_takeover_customer(admin_number, req_id):
    ctx = _admin_context(admin_number, req_id)
    if not ctx:
        return
    update_user_admin_takeover(ctx["user"]["id"], True)
    reply(admin_number, f"You're handling request #{req_id}.")
    reply(ctx["user"]["whatsapp_number"], f"Hi, this is OOAK. I'll assist you with request #{req_id}.")


def admin_release_customer(admin_number, req_id):
    ctx = _admin_context(admin_number, req_id)
    if not ctx:
        return
    update_user_admin_takeover(ctx["user"]["id"], False)
    reply(admin_number, f"Bot back in charge of #{req_id}.")
    reply(ctx["user"]["whatsapp_number"], f"I'm back to help with request #{req_id}.")


def admin_relay_message(admin_number, req_id, msg):
    ctx = _admin_context(admin_number, req_id)
    if not ctx:
        return
    if not ctx["user"].get("admin_takeover"):
        reply(admin_number, f"Takeover first: takeover {req_id}")
        return
    reply(ctx["user"]["whatsapp_number"], msg)


def list_pending_requests(admin_number):
    rows = get_requests_by_status("admin_review")
    if not rows:
        reply(admin_number, "No pending requests.")
        return
    lines = ["📥 Pending Requests:\n"]
    for r in rows[:15]:
        lines.append(f"#{r['id']} — {r['item_description'][:40]} ({r.get('buyer_region_name', '?')})")
    reply(admin_number, "\n".join(lines))


def list_pending_sellers(admin_number):
    pending = get_pending_sellers()
    if not pending:
        reply(admin_number, "No pending sellers.")
        return
    lines = ["🏪 Pending Sellers:\n"]
    for s in pending[:15]:
        lines.append(f"#{s['id']} — {s['business_name']} ({s.get('region_name', '?')})")
    reply(admin_number, "\n".join(lines))


def list_all_sellers(admin_number):
    sellers = get_all_sellers()
    if not sellers:
        reply(admin_number, "No sellers registered.")
        return
    lines = [f"🏪 All Sellers ({len(sellers)}):\n"]
    for s in sellers[:20]:
        verified = "✅" if s.get("verified") else "⏳"
        paused = "⏸️" if s.get("paused") else ""
        lines.append(f"{verified}{paused} #{s['id']} — {s['business_name']} ({s.get('region_name', '?')})")
    reply(admin_number, "\n".join(lines))


def show_admin_stats(admin_number):
    start = (datetime.utcnow() - timedelta(hours=24)).isoformat()
    stats = get_stats_for_period(start)
    reply(admin_number,
          f"📊 Last 24h:\n"
          f"📥 Requests: {stats['requests']}\n"
          f"✅ Deals: {stats['deals']}\n"
          f"💰 Revenue: GHS {stats['revenue']:.0f}\n"
          f"👥 New sellers: {stats['new_sellers']}")


def approve_request(admin_number, req_id):
    req = get_request(req_id)
    if not req or req["status"] != "admin_review":
        reply(admin_number, f"Request #{req_id} not awaiting approval.")
        return

    sellers = get_sellers_for_request(req)
    if not sellers:
        reply(admin_number, f"No matching sellers for request #{req_id}.")
        return

    update_request_status(req_id, "broadcast")
    category = get_category(req["category_id"]) if req.get("category_id") else None
    cat_label = category["name"] if category else "General"

    for seller in sellers:
        create_broadcast(req_id, seller, seller.get("distance_km"))
        distance = seller.get("distance_km")
        if distance is None:
            badge = "🔴"
        elif distance < 50:
            badge = "🟢"
        elif distance < 300:
            badge = "🟡"
        else:
            badge = "🔴"
        reply(seller["whatsapp_number"],
              f"{badge} New {cat_label} request #{req_id}:\n"
              f"{req['item_description']}\n"
              f"Budget: {req['budget'] or 'not specified'}\n"
              f"📍 Buyer: {req.get('buyer_region_name')}\n\n"
              f"Reply 'offer {req_id} <price>'")

    reply(admin_number, f"✅ Broadcast to {len(sellers)} sellers.")


def reject_request(admin_number, req_id):
    ctx = _admin_context(admin_number, req_id)
    if not ctx:
        return
    update_request_status(req_id, "closed")
    reply(ctx["user"]["whatsapp_number"], f"No match found for request #{req_id}.")
    reply(admin_number, f"Request #{req_id} closed.")


def approve_seller_cmd(admin_number, seller_id):
    seller = get_seller_by_id(seller_id)
    if not seller:
        reply(admin_number, "Seller not found.")
        return
    approve_seller(seller_id)
    reply(admin_number, f"✅ {seller['business_name']} approved.")
    reply(seller["whatsapp_number"],
          f"🎉 Approved! Welcome to OOAK.\n"
          f"You'll now receive requests. Send 'menu' to see your dashboard.")


def reject_seller_cmd(admin_number, seller_id):
    seller = get_seller_by_id(seller_id)
    if not seller:
        reply(admin_number, "Seller not found.")
        return
    update_admin_state(f"reject_seller_reason:{seller_id}")
    reply(admin_number, "Reason for rejection? (Type it now)")


def mark_paid(admin_number, req_id):
    ctx = _admin_context(admin_number, req_id, need_deal=True, need_seller=True)
    if not ctx:
        return
    deal = ctx["deal"]
    if deal["status"] != "agreed":
        reply(admin_number, f"Deal is '{deal['status']}', not 'agreed'.")
        return
    update_deal_status(deal["id"], "paid", paid_at=datetime.utcnow().isoformat())

    reply(admin_number, f"Request #{req_id} marked paid. Reply 'handoff {req_id}' when shipped.")
    reply(ctx["user"]["whatsapp_number"],
          f"💰 Payment received for request #{req_id}.\n"
          f"Seller has 48h to ship.")
    if ctx["seller"]:
        reply(ctx["seller"]["whatsapp_number"],
              f"💰 Payment received for request #{req_id}.\n"
              f"Please ship within 48h. Reply 'shipped {req_id}' when sent.")


def mark_handoff(admin_number, req_id):
    ctx = _admin_context(admin_number, req_id, need_deal=True)
    if not ctx:
        return
    deal = ctx["deal"]
    if deal["status"] != "paid":
        reply(admin_number, f"Deal is '{deal['status']}', not 'paid'.")
        return

    now = datetime.utcnow()
    deadline = now + timedelta(hours=config.DELIVERY_WINDOW_HOURS)
    update_deal_status(deal["id"], "delivery_window",
                       handoff_at=now.isoformat(),
                       delivery_deadline=deadline.isoformat())

    reply(ctx["user"]["whatsapp_number"],
          f"📦 Item for request #{req_id} is on its way.\n"
          f"Reply 'received {req_id}' or 'dispute {req_id}' within {config.DELIVERY_WINDOW_HOURS}h.")
    reply(admin_number, f"Request #{req_id} handed off.")


def cancel_deal(admin_number, req_id, reason):
    ctx = _admin_context(admin_number, req_id, need_deal=True, need_seller=True)
    if not ctx:
        return
    deal = ctx["deal"]
    if deal["status"].startswith("closed"):
        reply(admin_number, f"No open deal for request #{req_id}.")
        return
    update_deal_status(deal["id"], "closed_failed",
                       closed_reason=reason,
                       closed_at=datetime.utcnow().isoformat())

    reply(ctx["user"]["whatsapp_number"], f"Request #{req_id} cancelled: {reason}.")
    if ctx["seller"]:
        reply(ctx["seller"]["whatsapp_number"], f"Request #{req_id} cancelled: {reason}.")
    reply(admin_number, f"Request #{req_id} cancelled.")


# ============ AUTO CHECKS ============

def auto_close_expired_deals():
    expired = get_expired_delivery_windows()
    for deal in expired:
        update_deal_status(deal["id"], "closed_successful",
                           closed_reason="window_expired",
                           closed_at=datetime.utcnow().isoformat())
        update_trust_score(deal["seller_id"], config.TRUST_SCORE_COMPLETED_DEAL)
        increment_completed_deals(deal["seller_id"])

        req = get_request(deal["request_id"])
        user = get_user_by_id(req["user_id"]) if req else None
        seller = get_seller_by_id(deal["seller_id"])
        if user:
            reply(user["whatsapp_number"], f"Request #{deal['request_id']} auto-closed (window expired).")
        if seller:
            reply(seller["whatsapp_number"], f"Request #{deal['request_id']} complete.")
        reply(config.ADMIN_WHATSAPP_NUMBER, f"Request #{deal['request_id']} auto-closed.")


def check_stale_items():
    silent = get_seller_silent_deals(config.SELLER_SILENT_HOURS)
    for deal in silent:
        mark_shipping_reminder_sent(deal["id"])
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"⚠️ Request #{deal['request_id']}: seller silent {config.SELLER_SILENT_HOURS}h.\n"
              f"Reply 'cancel {deal['request_id']} seller_silent' to cancel.")


def check_expired_offers():
    expired = get_expired_offers()
    for offer in expired:
        update_broadcast_status(offer["id"], "expired")
        req = get_request(offer["request_id"])
        if req:
            user = get_user_by_id(req["user_id"])
            seller = get_seller_by_id(offer["seller_id"])
            if user:
                reply(user["whatsapp_number"], f"Offer for #{req['id']} expired. Looking for others.")
            if seller:
                reply(seller["whatsapp_number"], f"Your offer on #{req['id']} expired.")

            pending = get_pending_offers(offer["request_id"])
            if pending:
                nxt = pending[0]
                update_broadcast_status(nxt["id"], "active_offer")
                ns = get_seller_by_id(nxt["seller_id"])
                if user and ns:
                    send_offer_to_customer(user["whatsapp_number"], offer["request_id"], nxt, ns)


def check_pending_sellers_reminder():
    sellers = get_sellers_needing_approval_reminder(config.SELLER_APPROVAL_REMINDER_HOURS)
    for s in sellers:
        mark_seller_reminded(s["id"])
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"⏰ Seller {s['business_name']} still pending.\n"
              f"Reply 'approve seller {s['id']}' or 'reject seller {s['id']}'")


def check_stale_unapproved_requests():
    stale = get_stale_unapproved_requests(config.STALE_REQUEST_HOURS)
    for req in stale:
        mark_stale_nudge_sent(req["id"])
        hours = int(config.STALE_REQUEST_HOURS)
        snippet = req["item_description"][:60]
        reply(config.ADMIN_WHATSAPP_NUMBER,
              f"⏰ Request #{req['id']} unapproved for {hours}h.\n"
              f"Details: {snippet}\n"
              f"Reply 'approve {req['id']}' or 'reject {req['id']}'")


# ============ SIMULATOR (env-gated) ============
if os.environ.get("ENABLE_SIMULATOR", "true").lower() == "true":
    try:
        from simulator_web import register_simulator
        register_simulator(app)
        logger.info("Simulator routes registered")
    except ImportError as e:
        logger.warning(f"Simulator not registered: {e}")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)