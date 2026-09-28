"""
WhatsApp API client — supports Twilio and Meta providers.
"""
import requests
import config
import time
import logging
from functools import wraps
from base64 import b64encode

logger = logging.getLogger(__name__)

GRAPH_API_VERSION = "v21.0"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def normalize(number):
    """Ensure phone number has + prefix."""
    number = (number or "").strip()
    if not number:
        return ""
    if not number.startswith("+"):
        number = f"+{number}"
    return number


def retry_on_failure(max_retries=3, delay=2):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    result = func(*args, **kwargs)
                    if result is None:
                        return None
                    if result.status_code < 400:
                        return result
                    if result.status_code not in RETRYABLE_STATUS_CODES:
                        logger.error(f"Non-retryable {result.status_code}: {result.text[:200]}")
                        return result
                    logger.warning(f"Attempt {attempt + 1} failed: {result.status_code}")
                except Exception as e:
                    last_exception = e
                    logger.error(f"Attempt {attempt + 1} error: {e}")

                if attempt < max_retries - 1:
                    time.sleep(delay * (2 ** attempt))

            logger.error(f"All {max_retries} attempts failed")
            if last_exception:
                raise last_exception
            return None
        return wrapper
    return decorator


# ============ DISPATCHER ============

def send_whatsapp(to_number, body):
    """Send text via configured provider."""
    if not to_number or not body:
        return None
    provider = getattr(config, "WHATSAPP_PROVIDER", "twilio")
    if provider == "twilio":
        return _send_twilio_text(to_number, body)
    return _send_meta_text(to_number, body)


def send_whatsapp_image(to_number, image_url, caption=""):
    """Send image via configured provider."""
    if not to_number or not image_url:
        return None
    provider = getattr(config, "WHATSAPP_PROVIDER", "twilio")
    if provider == "twilio":
        return _send_twilio_image(to_number, image_url, caption)
    return _send_meta_image(to_number, image_url, caption)


def send_whatsapp_list(to_number, header, body_text, button_text, sections):
    """Send list — Twilio falls back to text, Meta uses native."""
    provider = getattr(config, "WHATSAPP_PROVIDER", "twilio")
    if provider == "twilio":
        return send_whatsapp(to_number, _format_list_as_text(header, body_text, sections))
    return _send_meta_list(to_number, header, body_text, button_text, sections)


def _format_list_as_text(header, body_text, sections):
    """Bug F fix: cleaner numbered list for Twilio fallback."""
    lines = [f"*{header}*", "", body_text, ""]
    n = 1
    for section in sections:
        lines.append(f"*{section['title']}*")
        for row in section["rows"]:
            lines.append(f"{n}. {row['title']}")
            if row.get("description"):
                lines.append(f"   _{row['description']}_")
            n += 1
        lines.append("")
    return "\n".join(lines).strip()


def send_whatsapp_buttons(to_number, body_text, buttons):
    """Send buttons — Twilio falls back to text, Meta uses native."""
    provider = getattr(config, "WHATSAPP_PROVIDER", "twilio")
    if provider == "twilio":
        lines = [body_text, ""]
        for i, b in enumerate(buttons[:3], 1):
            lines.append(f"{i}. {b['title']}")
        return send_whatsapp(to_number, "\n".join(lines))
    return _send_meta_buttons(to_number, body_text, buttons)


def get_whatsapp_media_url(media_id):
    """Get download URL for WhatsApp media."""
    if not media_id:
        return None
    provider = getattr(config, "WHATSAPP_PROVIDER", "twilio")
    if provider == "twilio":
        return media_id
    try:
        url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{media_id}"
        headers = {"Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}"}
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json().get("url")
        return None
    except Exception as e:
        logger.error(f"Error getting media URL: {e}")
        return None


# ============ TWILIO IMPLEMENTATION ============

@retry_on_failure(max_retries=3, delay=2)
def _send_twilio_text(to_number, body):
    sid = config.TWILIO_ACCOUNT_SID
    token = config.TWILIO_AUTH_TOKEN
    from_number = config.TWILIO_WHATSAPP_NUMBER

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    auth = b64encode(f"{sid}:{token}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    payload = {
        "From": f"whatsapp:{from_number}",
        "To": f"whatsapp:{normalize(to_number)}",
        "Body": body[:1600],  # WhatsApp text limit safety
    }
    response = requests.post(url, data=payload, headers=headers, timeout=30)
    if response.status_code >= 400:
        logger.error(f"[twilio error] {response.status_code}: {response.text[:200]}")
    return response


@retry_on_failure(max_retries=3, delay=2)
def _send_twilio_image(to_number, image_url, caption=""):
    sid = config.TWILIO_ACCOUNT_SID
    token = config.TWILIO_AUTH_TOKEN
    from_number = config.TWILIO_WHATSAPP_NUMBER

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    auth = b64encode(f"{sid}:{token}".encode()).decode()

    payload = {
        "From": f"whatsapp:{from_number}",
        "To": f"whatsapp:{normalize(to_number)}",
        "Body": (caption or "")[:1000],
        "MediaUrl": image_url,
    }
    headers = {"Authorization": f"Basic {auth}"}
    return requests.post(url, data=payload, headers=headers, timeout=30)


# ============ META IMPLEMENTATION ============

@retry_on_failure(max_retries=3, delay=2)
def _send_meta_text(to_number, body):
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": normalize(to_number).lstrip("+"),
        "type": "text",
        "text": {"body": body[:4096]},
    }
    response = requests.post(url, headers=headers, json=payload, timeout=30)
    if response.status_code >= 400:
        logger.error(f"[meta error] {response.status_code}: {response.text[:200]}")
    return response


@retry_on_failure(max_retries=3, delay=2)
def _send_meta_image(to_number, image_url, caption=""):
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": normalize(to_number).lstrip("+"),
        "type": "image",
        "image": {"link": image_url, "caption": caption},
    }
    return requests.post(url, headers=headers, json=payload, timeout=30)


@retry_on_failure(max_retries=3, delay=2)
def _send_meta_list(to_number, header, body_text, button_text, sections):
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": normalize(to_number).lstrip("+"),
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": header[:60]},
            "body": {"text": body_text[:1024]},
            "action": {"button": button_text[:20], "sections": sections},
        },
    }
    return requests.post(url, headers=headers, json=payload, timeout=30)


@retry_on_failure(max_retries=3, delay=2)
def _send_meta_buttons(to_number, body_text, buttons):
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{config.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    button_list = [
        {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
        for b in buttons[:3]
    ]
    payload = {
        "messaging_product": "whatsapp",
        "to": normalize(to_number).lstrip("+"),
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body_text[:1024]},
            "action": {"buttons": button_list},
        },
    }
    return requests.post(url, headers=headers, json=payload, timeout=30)


# ============ SAFE WRAPPERS ============

def _send_safe(send_fn, to_number, critical, summary, *args, **kwargs):
    try:
        result = send_fn(to_number, *args, **kwargs)
        if result is None:
            return False
        if result.status_code >= 400:
            raise Exception(f"API error: {result.status_code}")
        return True
    except Exception as e:
        logger.error(f"Failed to send to {to_number}: {e}")
        if critical:
            try:
                send_whatsapp(
                    config.ADMIN_WHATSAPP_NUMBER,
                    f"⚠️ CRITICAL: Failed to send to {to_number}\n{summary}",
                )
            except Exception:
                pass
        return False


def send_whatsapp_safe(to_number, body, critical=False):
    return _send_safe(
        send_whatsapp, to_number, critical, f"Message: {body[:100]}...", body
    )


def send_whatsapp_list_safe(to_number, header, body_text, button_text, sections, critical=False):
    return _send_safe(
        lambda n, h, b, bt, s: send_whatsapp_list(n, h, b, bt, s),
        to_number, critical, f"List: {header}",
        header, body_text, button_text, sections,
    )


def send_whatsapp_image_safe(to_number, image_url, caption="", critical=False):
    return _send_safe(
        lambda n, u, c: send_whatsapp_image(n, u, c),
        to_number, critical, f"Image: {image_url}",
        image_url, caption,
    )


def send_whatsapp_buttons_safe(to_number, body_text, buttons, critical=False):
    return _send_safe(
        lambda n, b, btns: send_whatsapp_buttons(n, b, btns),
        to_number, critical, f"Buttons: {body_text[:50]}",
        body_text, buttons,
    )