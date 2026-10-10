"""
OOAK Web Simulator — hosted on Render, accessible from any device.
Register with: from simulator_web import register_simulator; register_simulator(app)
"""
import uuid
from flask import request, jsonify, make_response, render_template_string
import config
import sim_bridge


CHAT_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>OOAK GH</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
               background: #0a0b0d; color: #fff; height: 100vh; display: flex; flex-direction: column; }
        header { background: #1a1b1e; padding: 15px 20px; border-bottom: 1px solid #2a2b2e;
                 display: flex; justify-content: space-between; align-items: center; }
        header h1 { font-size: 18px; color: #a8e6cf; }
        header .role { font-size: 12px; padding: 6px 12px; background: #2a2b2e;
                       border-radius: 12px; cursor: pointer; user-select: none; }
        header .role:hover { background: #3a3b3e; }
        #chat { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 10px; }
        .msg { max-width: 75%; padding: 12px 16px; border-radius: 12px; line-height: 1.5;
               white-space: pre-wrap; word-wrap: break-word; font-size: 15px; }
        .bot { background: #1a1b1e; align-self: flex-start; border: 1px solid #2a2b2e; }
        .user { background: #a8e6cf; color: #0a0b0d; align-self: flex-end; }
        .info { align-self: center; font-size: 12px; color: #666; padding: 6px 12px;
                background: #1a1b1e; border-radius: 12px; margin: 5px 0; }
        footer { padding: 15px; background: #1a1b1e; border-top: 1px solid #2a2b2e; display: flex; gap: 10px; }
        input[type=text] { flex: 1; background: #0a0b0d; border: 1px solid #2a2b2e; color: #fff;
                           padding: 12px 16px; border-radius: 8px; font-size: 15px; outline: none; }
        input[type=text]:focus { border-color: #a8e6cf; }
        button { background: #a8e6cf; color: #0a0b0d; border: none; padding: 12px 24px;
                 border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 15px; }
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
        <div class="info">Not connected to real WhatsApp — safe testing environment.</div>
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
                const res = await fetch('/sim/msg', {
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

        input.addEventListener('keypress', e => { if (e.key === 'Enter') sendMessage(); });
        input.focus();
    </script>
</body>
</html>
"""


def register_simulator(app):
    """Register /sim routes on the Flask app."""

    @app.route("/sim", methods=["GET"])
    def sim_index():
        pw = request.args.get("pw") or request.cookies.get("sim_pw")
        if not config.SIMULATOR_PASSWORD or pw != config.SIMULATOR_PASSWORD:
            return (
                "🔒 Access denied. Add ?pw=YOUR_PASSWORD to the URL.",
                403,
            )

        resp = make_response(render_template_string(CHAT_HTML))
        resp.set_cookie("sim_pw", pw, max_age=86400)

        if not request.cookies.get("sim_phone"):
            new_phone = "+233" + str(uuid.uuid4().int)[:9]
            resp.set_cookie("sim_phone", new_phone, max_age=86400)

        return resp

    @app.route("/sim/msg", methods=["POST"])
    def sim_msg():
        pw = request.cookies.get("sim_pw")
        if not config.SIMULATOR_PASSWORD or pw != config.SIMULATOR_PASSWORD:
            return jsonify({"error": "unauthorized"}), 403

        data = request.get_json() or {}
        text = (data.get("message") or "").strip()
        role = data.get("role", "buyer")

        if not text:
            return jsonify({"replies": []})

        # Lazy import to avoid circular import at module load
        import app as ooak_app

        if role == "admin":
            phone = config.ADMIN_WHATSAPP_NUMBER
        else:
            phone = request.cookies.get("sim_phone") or "+233000000000"

        sim_bridge.begin()
        try:
            if role == "admin":
                ooak_app.handle_admin(phone, text)
            elif role == "seller":
                seller = ooak_app.get_seller_by_phone(phone)
                if seller:
                    ooak_app.handle_seller(phone, text)
                else:
                    ooak_app.handle_customer(phone, text)
            else:
                ooak_app.handle_customer(phone, text)
        except Exception as e:
            sim_bridge.capture(phone, f"⚠️ Bot error: {e}")
        replies = sim_bridge.end()

        # Return only replies addressed to this session's phone
        visible = [body for (to, body) in replies if to == phone]
        return jsonify({"replies": visible})