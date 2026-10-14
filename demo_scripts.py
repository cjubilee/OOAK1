"""
OOAK Demo Scenarios — scripts for the simulator's one-click demo mode.
Each scenario is a list of (role, message, delay_seconds).
"""

# Happy path: buyer requests → admin approves → seller offers → buyer accepts → deal completes
HAPPY_PATH = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "iPhone 12 128GB, budget 2500", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 2400", 2.0),
    ("buyer", "accept 1", 2.0),
    ("buyer", "received 1", 3.0),
]

# Buyer rejects first offer, second seller wins
REJECT_FIRST = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "2", 1.2),  # Consoles
    ("buyer", "PS5 Disc Edition, budget 4500", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 4300", 2.0),
    ("buyer", "reject 1", 2.5),
    ("seller", "offer 1 4200", 2.0),
    ("buyer", "accept 1", 2.0),
    ("buyer", "received 1", 3.0),
]

# Seller silent after payment — admin nudged
SELLER_SILENT = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "3", 1.2),  # Computers
    ("buyer", "MacBook Air M2, budget 6500", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 6300", 2.0),
    ("buyer", "accept 1", 2.0),
    ("admin", "paid 1", 2.0),
    # Seller goes silent — admin alert fires
    ("admin", "handoff 1", 3.0),
]

# Customer disputes delivery
DISPUTE = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "4", 1.2),  # Other
    ("buyer", "Nike Air Force 1 size 42, budget 600", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 550", 2.0),
    ("buyer", "accept 1", 2.0),
    ("admin", "paid 1", 2.0),
    ("admin", "handoff 1", 2.0),
    ("buyer", "dispute 1", 3.0),
]

# Admin cancels mid-deal
ADMIN_CANCEL = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "Samsung Galaxy S24, budget 4500", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 4400", 2.0),
    ("buyer", "accept 1", 2.0),
    ("admin", "cancel 1 seller_unreachable", 2.5),
]

# Two sellers race — fastest wins, second queued
RACE = [
    ("buyer", "hi", 0),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "1", 1.2),
    ("buyer", "Tecno Spark 10, budget 900", 1.8),
    ("admin", "approve 1", 2.0),
    ("seller", "offer 1 850", 1.0),       # Seller A responds fast
    ("seller", "offer 1 880", 1.5),       # Seller B responds slower
    ("buyer", "accept 1", 2.5),
]

# All scenarios registered
SCENARIOS = {
    "happy_path": {
        "name": "✅ Happy Path",
        "description": "Full deal from request to completed",
        "script": HAPPY_PATH,
    },
    "reject_first": {
        "name": "🔁 Reject First Offer",
        "description": "Buyer rejects, second seller wins",
        "script": REJECT_FIRST,
    },
    "seller_silent": {
        "name": "⏰ Seller Silent",
        "description": "Seller doesn't ship — admin nudged",
        "script": SELLER_SILENT,
    },
    "dispute": {
        "name": "⚠️ Customer Dispute",
        "description": "Buyer disputes delivery",
        "script": DISPUTE,
    },
    "admin_cancel": {
        "name": "❌ Admin Cancels",
        "description": "Admin force-closes a deal",
        "script": ADMIN_CANCEL,
    },
    "race": {
        "name": "⚡ Seller Race",
        "description": "Two sellers compete",
        "script": RACE,
    },
}


def get_scenario(name):
    return SCENARIOS.get(name)


def list_scenarios():
    return [{"id": k, **v} for k, v in SCENARIOS.items()]