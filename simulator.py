"""
OOAK Local Simulator — test the bot in your browser without WhatsApp.
Run: python simulator.py
Then open: http://localhost:5001
"""
from flask import Flask, request, jsonify, render_template_string
import config
import app as ooak_app

sim = Flask(__name__)

# In-memory session store for the simulator
SIM_USER = {
    "phone": "+233555577016",
    "is_admin": False,
    "is_seller": False,
}

CHAT_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>OOAK Simulator</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #0a0b0d;
            color: #fff;
            height: 100vh;
            display: flex;
            flex-direction: column;
        }
        header {
            background: #1a1b1e;
            padding: 15px 20px;
            border-bottom: 1px solid #2a2b2e;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        header h1 { font-size: 18px; color: #a8e6cf; }
        header .role {
            font-size: 12px;
            padding: 6px 12px;
            background: #2a2b2e;
            border-radius: 12px;
            cursor: pointer;
            user-select: none;
        }
        header .role:hover { background: #3a3b3e; }
        #chat {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        .msg {
            max-width: 75%;
            padding: 12px 16px;
            border-radius: 12px;
            line-height: 1.5;
            white-space: pre-wrap;
            word-wrap: break-word;
            font-size: 15px;
        }
        .bot {
            background: #1a1b1e;
            align-self: flex-start;
            border: 1px solid #2a2b2e;
        }
        .user {
            background: #a8e6cf;
            color: #0a0b0d;
            align-self: flex-end;
        }
        .info {
            align-self: center;
            font-size: 12px;
            color: #666;
            padding: 6px 12px;
            background: #1a1b1e;
            border-radius: 12px;
            margin: 5px 0;
        }
        footer {
            padding: 15px;
            background: #1a1b1e;
            border-top: 1px solid #2a2b2e;
            display: flex;
            gap: 10px;
        }
        input[type=text] {
            flex: 1;
            background: #0a0b0d;
            border: 1px solid #2a2b2e;
            color: #fff;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 15px;
            outline: none;
        }
        input[type=text]:focus { border-color: #a8e6cf; }
        button {
            background: #a8e6cf;
            color: #0a0b0d;
            border: none;
            padding: 12px 24px;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            font-size: 15px;
        }
        button:hover { background: #8ed4b9; }
        button:disabled { opacity: 0.5; cursor: not-allowed; }
    </style>
</head>
<body>
    <header>
        <h1>🛒 OOAK Simulator</h1>
        <div class="role" id="roleToggle" onclick="toggleRole()">👤 Buyer</div>
    </header>
    <div id="chat">
        <div class="msg bot">👋 Welcome to OOAK Simulator!

Type <b>hi</b> below to start chatting with the bot.</div>
        <div class="info">Not connected to real WhatsApp — this is a local test.</div>
    </div>
    <footer>
        <input type="text" id="input" placeholder="Type a message..." autocomplete="off">
        <button id="send" onclick="sendMessage()">Send</button>
    </footer>
    <script>
        const chat = document.getElementById('chat');
        const input = document.getElementById('input');
        const sendBtn = document.getElementById('send');
        let role = 'buyer';

        function toggleRole() {
            role = role === 'buyer' ? 'seller' : (role === 'seller' ? 'admin' : 'buyer');
            const labels = { buyer: '👤 Buyer', seller: '🏪 Seller', admin: '👑 Admin' };
            document.getElementById('roleToggle').textContent = labels[role];
            addMsg('info', 'Switched to ' + labels[role]);
            fetch('/sim/role', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({role: role})
            });
        }

        function addMsg(type, text) {
            const div = document.createElement('div');
            div.className = 'msg ' + type;
            div.innerHTML = text;
            chat.appendChild(div);
            chat.scrollTop = chat.scrollHeight;
        }

        async function sendMessage() {
            const text = input.value.trim();
            if (!text) return;
            input.value = '';
            addMsg('user', escapeHtml(text));
            sendBtn.disabled = true;

            try {
                const res = await fetch('/sim/message', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: text, role: role})
                });
                const data = await res.json();
                if (data.replies && data.replies.length) {
                    for (const r of data.replies) {
                        await new Promise(res => setTimeout(res, 400));
                        addMsg('bot', r);
                    }
                } else {
                    addMsg('bot', '(no reply)');
                }
            } catch (e) {
                addMsg('bot', '⚠️ Error: ' + e.message);
            }
            sendBtn.disabled = false;
            input.focus();
        }

        function escapeHtml(t) {
            const d = document.createElement('div');
            d.textContent = t;
            return d.innerHTML;
        }

        input.addEventListener('keypress', e => {
            if (e.key === 'Enter') sendMessage();
        });
        input.focus();
    </script>
</body>
</html>
"""


# ============ CAPTURE BOT REPLIES ============

_captured = []


def _fake_send(to_number, body):
    """Capture outbound messages instead of sending via WhatsApp."""
    _captured.append((to_number, body))
    return type('R', (), {'status_code': 200})()


def _fake_send_safe(to_number, body, critical=False):
    _captured.append((to_number, body))
    return True


# Monkey-patch app.py's send functions
ooak_app.send_whatsapp = _fake_send
ooak_app.send_whatsapp_safe = _fake_send_safe


# ============ ROUTES ============

@sim.route("/")
def index():
    return render_template_string(CHAT_HTML)


@sim.route("/sim/role", methods=["POST"])
def set_role():
    data = request.get_json() or {}
    SIM_USER["is_admin"] = data.get("role") == "admin"
    SIM_USER["is_seller"] = data.get("role") == "seller"
    return jsonify({"ok": True})


@sim.route("/sim/message", methods=["POST"])
def handle_message():
    global _captured
    _captured = []

    data = request.get_json() or {}
    text = (data.get("message") or "").strip()
    role = data.get("role", "buyer")
    phone = SIM_USER["phone"]

    if not text:
        return jsonify({"replies": []})

    try:
        if role == "admin":
            ooak_app.handle_admin(config.ADMIN_WHATSAPP_NUMBER, text)
        elif role == "seller":
            seller = ooak_app.get_seller_by_phone(phone)
            if seller:
                ooak_app.handle_seller(phone, text)
            else:
                ooak_app.handle_customer(phone, text)
        else:
            ooak_app.handle_customer(phone, text)
    except Exception as e:
        _captured.append((phone, f"⚠️ Bot error: {e}"))

    replies = [body for (to_num, body) in _captured if to_num == phone]
    return jsonify({"replies": replies})


if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  🛒 OOAK Simulator")
    print("=" * 50)
    print("  Open in browser: http://localhost:5001")
    print("  Role toggle: click the badge in the header")
    print("  Ctrl+C to stop")
    print("=" * 50 + "\n")
    sim.run(host="0.0.0.0", port=5001, debug=False)