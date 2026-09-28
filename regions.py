"""
Ghana Regions — 16 regions with names, capitals, and adjacency.
"""
import re

# code -> (display name, capital)
GHANA_REGIONS = {
    "GAR": ("Greater Accra", "Accra"),
    "ASH": ("Ashanti", "Kumasi"),
    "WR":  ("Western", "Sekondi-Takoradi"),
    "WNR": ("Western North", "Sefwi Wiawso"),
    "CR":  ("Central", "Cape Coast"),
    "ER":  ("Eastern", "Koforidua"),
    "VR":  ("Volta", "Ho"),
    "OTI": ("Oti", "Dambai"),
    "NR":  ("Northern", "Tamale"),
    "NER": ("North East", "Nalerigu"),
    "SAV": ("Savannah", "Damongo"),
    "UER": ("Upper East", "Bolgatanga"),
    "UWR": ("Upper West", "Wa"),
    "BR":  ("Bono", "Sunyani"),
    "BER": ("Bono East", "Techiman"),
    "AHR": ("Ahafo", "Goaso"),
}

# Display order for numbered menus
REGION_ORDER = [
    "GAR", "ASH", "WR", "CR", "ER", "VR",
    "WNR", "BR", "BER", "AHR",
    "NR", "OTI", "NER", "SAV", "UER", "UWR",
]

# Neighboring regions
REGION_ADJACENCY = {
    "GAR": ["CR", "ER", "VR"],
    "ASH": ["BR", "BER", "ER", "CR", "WR", "AHR", "WNR"],
    "WR":  ["CR", "WNR", "ASH"],
    "WNR": ["WR", "ASH", "AHR", "BR"],
    "CR":  ["GAR", "WR", "ASH"],
    "ER":  ["GAR", "ASH", "VR", "BER", "OTI"],
    "VR":  ["GAR", "ER", "OTI"],
    "OTI": ["VR", "ER", "NR", "NER"],
    "NR":  ["OTI", "SAV", "NER", "BER"],
    "NER": ["NR", "OTI", "UER"],
    "SAV": ["NR", "UWR", "BR"],
    "UER": ["NER", "UWR"],
    "UWR": ["SAV", "UER"],
    "BR":  ["BER", "ASH", "WNR", "SAV"],
    "BER": ["BR", "ASH", "ER", "NR"],
    "AHR": ["ASH", "WNR", "BR"],
}

# City → Region code (for auto-detection from free text)
CITY_TO_REGION = {
    # Greater Accra
    "accra": "GAR", "tema": "GAR", "madina": "GAR", "teshie": "GAR",
    "dansoman": "GAR", "achimota": "GAR", "adenta": "GAR", "spintex": "GAR",
    "east legon": "GAR", "osu": "GAR", "labadi": "GAR", "nungua": "GAR",
    "dome": "GAR", "ashaiman": "GAR", "prampram": "GAR", "kasoa": "GAR",
    # Ashanti
    "kumasi": "ASH", "obuasi": "ASH", "ejisu": "ASH", "bekwai": "ASH",
    "konongo": "ASH", "mampong": "ASH", "asokwa": "ASH", "suame": "ASH",
    # Western
    "takoradi": "WR", "sekondi": "WR", "tarkwa": "WR", "prestea": "WR",
    "axim": "WR", "bogoso": "WR", "shama": "WR",
    # Western North
    "sefwi wiawso": "WNR", "bibiani": "WNR", "juaboso": "WNR", "enchi": "WNR",
    # Central
    "cape coast": "CR", "winneba": "CR", "swedru": "CR", "saltpond": "CR",
    "elmina": "CR", "mankessim": "CR", "dunkwa": "CR",
    # Eastern
    "koforidua": "ER", "nkawkaw": "ER", "suhum": "ER", "asamankese": "ER",
    "akim oda": "ER", "aburi": "ER", "nsawam": "ER", "kade": "ER",
    # Volta
    "ho": "VR", "hohoe": "VR", "keta": "VR", "akatsi": "VR", "sogakope": "VR",
    # Oti
    "dambai": "OTI", "jasikan": "OTI", "kadjebi": "OTI", "nkwanta": "OTI",
    # Northern
    "tamale": "NR", "yendi": "NR", "savelugu": "NR", "salaga": "NR",
    # North East
    "nalerigu": "NER", "walewale": "NER", "gambaga": "NER",
    # Savannah
    "damongo": "SAV", "bole": "SAV", "sawla": "SAV",
    # Upper East
    "bolgatanga": "UER", "navrongo": "UER", "bawku": "UER", "zebilla": "UER",
    # Upper West
    "wa": "UWR", "lawra": "UWR", "nandom": "UWR", "tumu": "UWR",
    # Bono
    "sunyani": "BR", "berekum": "BR", "wenchi": "BR", "sampa": "BR",
    # Bono East
    "techiman": "BER", "kintampo": "BER", "atebubu": "BER", "prang": "BER",
    # Ahafo
    "goaso": "AHR", "bechem": "AHR", "duayaw nkwanta": "AHR",
}


def get_region_name(code):
    entry = GHANA_REGIONS.get(code)
    return entry[0] if entry else None


def get_region_capital(code):
    entry = GHANA_REGIONS.get(code)
    return entry[1] if entry else None


def get_neighbors(code):
    return REGION_ADJACENCY.get(code, [])


def build_region_menu():
    lines = ["Which region are you in? Reply with a number:"]
    for i, code in enumerate(REGION_ORDER, start=1):
        name, _capital = GHANA_REGIONS[code]
        lines.append(f"{i}. {name}")
    return "\n".join(lines)


def region_from_menu_choice(text):
    """Accepts numbered choice OR typed region/capital name."""
    text = text.strip()
    if text.isdigit():
        idx = int(text) - 1
        if 0 <= idx < len(REGION_ORDER):
            return REGION_ORDER[idx]
        return None
    return detect_region_from_text(text)


def detect_region_from_text(text):
    """Look for region name or capital mentioned in free text.
    Uses word boundaries so 'Ho' doesn't match inside 'iPhone'.
    """
    text_lower = text.lower().strip()

    candidates = []

    # City names first
    for city, code in CITY_TO_REGION.items():
        candidates.append((city, code))

    # Region names + capitals
    for code, (name, capital) in GHANA_REGIONS.items():
        candidates.append((name.lower(), code))
        candidates.append((capital.lower(), code))

    # Longest first (so "Western North" matches before "Western")
    candidates.sort(key=lambda pair: len(pair[0]), reverse=True)

    for needle, code in candidates:
        # \b = word boundary — only match whole words
        pattern = r'\b' + re.escape(needle) + r'\b'
        if re.search(pattern, text_lower):
            return code

    return None