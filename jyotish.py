"""
jyotish.py — Vedic astrology (Jyotish) calculation engine.

Uses the Swiss Ephemeris (pyswisseph) with the Lahiri ayanamsa, which is the
standard for North-Indian style (Parashari) astrology.

Everything returned by :func:`compute_chart` is plain-JSON-serialisable so the
Flask layer can hand it straight to the browser.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import swisseph as swe

swe.set_sid_mode(swe.SIDM_LAHIRI)

# --------------------------------------------------------------------------
# Static reference data
# --------------------------------------------------------------------------

# 12 signs: (English, Sanskrit, ruling planet, element)
SIGNS = [
    ("Aries",        "Mesha",      "Mars",    "Fire"),
    ("Taurus",       "Vrishabha",  "Venus",   "Earth"),
    ("Gemini",       "Mithuna",    "Mercury", "Air"),
    ("Cancer",       "Karka",      "Moon",    "Water"),
    ("Leo",          "Simha",      "Sun",     "Fire"),
    ("Virgo",        "Kanya",      "Mercury", "Earth"),
    ("Libra",        "Tula",       "Venus",   "Air"),
    ("Scorpio",      "Vrischika",  "Mars",    "Water"),
    ("Sagittarius",  "Dhanu",      "Jupiter", "Fire"),
    ("Capricorn",    "Makara",     "Saturn",  "Earth"),
    ("Aquarius",     "Kumbha",     "Saturn",  "Air"),
    ("Pisces",       "Meena",      "Jupiter", "Water"),
]

# planets: (English, Sanskrit, swisseph id)
PLANETS = [
    ("Sun",     "Surya",   swe.SUN),
    ("Moon",    "Chandra", swe.MOON),
    ("Mars",    "Mangala", swe.MARS),
    ("Mercury", "Budha",   swe.MERCURY),
    ("Jupiter", "Guru",    swe.JUPITER),
    ("Venus",   "Shukra",  swe.VENUS),
    ("Saturn",  "Shani",   swe.SATURN),
    ("Rahu",    "Rahu",    swe.MEAN_NODE),
    ("Ketu",    "Ketu",    None),          # computed as Rahu + 180
]

PLANET_ORDER = [p[0] for p in PLANETS]
PLANET_SANSKRIT = {p[0]: p[1] for p in PLANETS}

NAKSHATRAS = [
    ("Ashwini", "Ketu"), ("Bharani", "Venus"), ("Krittika", "Sun"),
    ("Rohini", "Moon"), ("Mrigashira", "Mars"), ("Ardra", "Rahu"),
    ("Punarvasu", "Jupiter"), ("Pushya", "Saturn"), ("Ashlesha", "Mercury"),
    ("Magha", "Ketu"), ("Purva Phalguni", "Venus"), ("Uttara Phalguni", "Sun"),
    ("Hasta", "Moon"), ("Chitra", "Mars"), ("Swati", "Rahu"),
    ("Vishakha", "Jupiter"), ("Anuradha", "Saturn"), ("Jyeshtha", "Mercury"),
    ("Mula", "Ketu"), ("Purva Ashadha", "Venus"), ("Uttara Ashadha", "Sun"),
    ("Shravana", "Moon"), ("Dhanishta", "Mars"), ("Shatabhisha", "Rahu"),
    ("Purva Bhadrapada", "Jupiter"), ("Uttara Bhadrapada", "Saturn"), ("Revati", "Mercury"),
]

TITHIS = [
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi",
    "Saptami", "Ashtami", "Navami", "Dashami", "Ekadashi", "Dwadashi",
    "Trayodashi", "Chaturdashi", "Purnima",
]
TITHIS_KRISHNA = TITHIS[:14] + ["Amavasya"]

NITYA_YOGA = [
    "Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda",
    "Sukarma", "Dhriti", "Shula", "Ganda", "Vriddhi", "Dhruva", "Vyaghata",
    "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyana", "Parigha", "Shiva",
    "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra", "Vaidhriti",
]

KARANAS = ["Bava", "Balava", "Kaulava", "Taitila", "Garaja", "Vanija", "Vishti",
           "Shakuni", "Chatushpada", "Naga", "Kimstughna"]

WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

VIMSHOTTARI_ORDER = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu",
                     "Jupiter", "Saturn", "Mercury"]
VIMSHOTTARI_YEARS = {"Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7,
                     "Rahu": 18, "Jupiter": 16, "Saturn": 19, "Mercury": 17}
SUN_YEAR_DAYS = 365.2425

# exaltation: sign index (0=Aries) + exact degree
EXALTATION = {"Sun": (0, 10), "Moon": (1, 3), "Mars": (9, 28), "Mercury": (5, 15),
              "Jupiter": (3, 5), "Venus": (11, 27), "Saturn": (6, 20),
              "Rahu": (2, 20), "Ketu": (8, 20)}
OWN_SIGNS = {"Sun": [4], "Moon": [3], "Mars": [0, 7], "Mercury": [2, 5],
             "Jupiter": [8, 11], "Venus": [1, 6], "Saturn": [9, 10],
             "Rahu": [10], "Ketu": [7]}
MOOLATRIKONA = {"Sun": (4, 0, 20), "Moon": (3, 4, 30), "Mars": (0, 0, 12),
                "Mercury": (5, 16, 20), "Jupiter": (8, 0, 10),
                "Venus": (6, 0, 15), "Saturn": (10, 0, 20)}

FRIENDS = {
    "Sun":     {"f": ["Moon", "Mars", "Jupiter"], "e": ["Venus", "Saturn"]},
    "Moon":    {"f": ["Sun", "Mercury"], "e": []},
    "Mars":    {"f": ["Sun", "Moon", "Jupiter"], "e": ["Mercury"]},
    "Mercury": {"f": ["Sun", "Venus"], "e": ["Moon"]},
    "Jupiter": {"f": ["Sun", "Moon", "Mars"], "e": ["Mercury", "Venus"]},
    "Venus":   {"f": ["Mercury", "Saturn"], "e": ["Sun", "Moon"]},
    "Saturn":  {"f": ["Mercury", "Venus"], "e": ["Sun", "Moon", "Mars"]},
    "Rahu":    {"f": ["Venus", "Saturn"], "e": ["Sun", "Moon"]},
    "Ketu":    {"f": ["Mars", "Jupiter"], "e": ["Sun", "Moon"]},
}

COMBUST_ORB = {"Moon": 12, "Mars": 17, "Mercury": 14, "Jupiter": 11,
               "Venus": 10, "Saturn": 15}

# special aspects (graha drishti) by house-distance, whole-sign
ASPECTS = {
    "Sun": [7], "Moon": [7], "Mercury": [7], "Venus": [7],
    "Mars": [4, 7, 8], "Jupiter": [5, 7, 9], "Saturn": [3, 7, 10],
    "Rahu": [5, 7, 9], "Ketu": [5, 7, 9],
}

# house significance (used by report layer too)
HOUSE_THEMES = [
    "Self, body, personality", "Wealth, family, speech", "Siblings, courage, skills",
    "Home, mother, comfort", "Children, intellect, creativity", "Health, enemies, service",
    "Partnership, marriage", "Longevity, transformation, occult", "Fortune, dharma, father",
    "Career, status, authority", "Gains, friends, aspirations", "Loss, expenditure, moksha",
]

SIGN_LORD = [SIGNS[i][2] for i in range(12)]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def norm360(x: float) -> float:
    return x % 360.0


def sign_of(lon: float) -> int:
    return int(norm360(lon) // 30)


def deg_in_sign(lon: float) -> float:
    return norm360(lon) % 30


def fmt_dms(deg: float) -> str:
    d = int(deg)
    m_f = (deg - d) * 60
    m = int(m_f)
    s = int((m_f - m) * 60)
    return f"{d}°{m:02d}'{s:02d}\""


def house_from_sign(sign: int, lagna_sign: int) -> int:
    return ((sign - lagna_sign) % 12) + 1


def house_lord(house: int, lagna_sign: int) -> str:
    return SIGN_LORD[(lagna_sign + house - 1) % 12]


def julian_day_local(year, month, day, hour, minute, second, tzname):
    """Convert a local civil birth time to (jd_ut, local_dt, utc_dt)."""
    tz = ZoneInfo(tzname)
    local_dt = datetime(year, month, day, hour, minute, second, tzinfo=tz)
    utc_dt = local_dt.astimezone(timezone.utc)
    frac = utc_dt.hour + utc_dt.minute / 60 + utc_dt.second / 3600
    jd = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, frac, swe.GREG_CAL)
    return jd, local_dt, utc_dt


def nakshatra_of(lon: float):
    span = 360.0 / 27
    idx = int(norm360(lon) // span) % 27
    offset = norm360(lon) - idx * span
    pada = int(offset // (span / 4)) + 1
    name, lord = NAKSHATRAS[idx]
    elapsed = offset / span
    return {"index": idx, "name": name, "lord": lord, "pada": pada,
            "elapsed": elapsed}


def dignity(planet: str, sign: int, deg: float):
    """Return (label, score) describing planetary dignity. score 5..-3."""
    if planet == "Rahu" or planet == "Ketu":
        # nodes: comfortable in some signs only loosely; treat by lordship
        return ("Node", 0)
    ex = EXALTATION.get(planet)
    if ex and sign == ex[0]:
        return ("Exalted", 5)
    if ex and sign == (ex[0] + 6) % 12:
        return ("Debilitated", -3)
    mt = MOOLATRIKONA.get(planet)
    if mt and sign == mt[0]:
        return ("Moolatrikona", 4)
    if sign in OWN_SIGNS.get(planet, []):
        return ("Own sign", 4)
    ruler = SIGN_LORD[sign]
    if planet == ruler:
        return ("Own sign", 4)
    rel = FRIENDS.get(planet, {})
    if ruler in rel.get("f", []):
        return ("Friendly", 2)
    if ruler in rel.get("e", []):
        return ("Enemy", -1)
    return ("Neutral", 0)


# --------------------------------------------------------------------------
# core planetary computation
# --------------------------------------------------------------------------

def _planet_positions(jd: float):
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    raw = {}
    for name, sa, pid in PLANETS:
        if name == "Ketu":
            continue
        vals, _ = swe.calc_ut(jd, pid, flags)
        raw[name] = {"lon": norm360(vals[0]), "lat": vals[1], "speed": vals[3]}
    # Ketu = Rahu + 180
    r = raw["Rahu"]
    raw["Ketu"] = {"lon": norm360(r["lon"] + 180), "lat": -r["lat"],
                   "speed": r["speed"]}
    # true node for reference
    try:
        tv, _ = swe.calc_ut(jd, swe.TRUE_NODE, flags)
        raw["Rahu_true"] = {"lon": norm360(tv[0]), "lat": tv[1], "speed": tv[3]}
    except Exception:
        raw["Rahu_true"] = None
    return raw


def _ayanamsa(jd: float) -> float:
    return swe.get_ayanamsa_ut(jd)


def _ascendant(jd: float, lat: float, lon: float):
    for hsys in (b'W', b'P', b'A'):
        try:
            cusps, ascmc = swe.houses_ex(jd, lat, lon, hsys, swe.FLG_SIDEREAL)
            return norm360(ascmc[0]), norm360(ascmc[1]), hsys.decode(), cusps
        except Exception:
            continue
    raise RuntimeError("house computation failed")


def build_planets(jd, lat, lon, lagna_sign):
    raw = _planet_positions(jd)
    sun_lon = raw["Sun"]["lon"]
    out = {}
    for name in PLANET_ORDER:
        d = raw[name]
        L = d["lon"]
        s = sign_of(L)
        deg = deg_in_sign(L)
        nk = nakshatra_of(L)
        dg_label, dg_score = dignity(name, s, deg)
        # combustion
        comb = False
        if name in COMBUST_ORB:
            sep = abs(((L - sun_lon + 180) % 360) - 180)
            orb = COMBUST_ORB[name]
            if name in ("Mercury", "Venus") and d["speed"] < 0:
                orb -= 2
            comb = sep < orb
        retro = d["speed"] < 0
        if name in ("Rahu", "Ketu"):
            retro = True
        # navamsa sign (D9, cyclic)
        navamsa_sign = int(L / (30.0 / 9)) % 12
        out[name] = {
            "lon": round(L, 4),
            "sign": s,
            "sign_name": SIGNS[s][0],
            "sign_sanskrit": SIGNS[s][1],
            "deg_in_sign": round(deg, 4),
            "deg_dms": fmt_dms(deg),
            "house": house_from_sign(s, lagna_sign),
            "nakshatra": nk["name"],
            "nak_index": nk["index"],
            "nak_lord": nk["lord"],
            "pada": nk["pada"],
            "retrograde": bool(retro),
            "combust": bool(comb),
            "dignity": dg_label,
            "dignity_score": dg_score,
            "navamsa_sign": navamsa_sign,
            "navamsa_sign_name": SIGNS[navamsa_sign][0],
            "speed": round(d["speed"], 4),
            "sanskrit": PLANET_SANSKRIT[name],
        }
    return out


# --------------------------------------------------------------------------
# divisional charts
# --------------------------------------------------------------------------

def d10_sign(L: float) -> int:
    s = sign_of(L)
    part = int(deg_in_sign(L) // 3)  # 0..9
    start = s if s % 2 == 0 else (s + 8) % 12   # odd sign -> same, even -> 9th
    return (start + part) % 12


def d7_sign(L: float) -> int:
    s = sign_of(L)
    part = int(deg_in_sign(L) // (30.0 / 7))
    start = s if s % 2 == 0 else (s + 6) % 12
    return (start + part) % 12


def d3_sign(L: float) -> int:
    part = int(norm360(L) // 10)
    start = sign_of(L)
    return (start + part) % 12


DIVISIONAL = {
    "D1":  {"name": "Rashi (D1)",     "fn": lambda L: sign_of(L)},
    "D3":  {"name": "Drekkana (D3)",  "fn": d3_sign},
    "D7":  {"name": "Saptamsa (D7)",  "fn": d7_sign},
    "D9":  {"name": "Navamsa (D9)",   "fn": lambda L: int(L / (30.0 / 9)) % 12},
    "D10": {"name": "Dashamsa (D10)", "fn": d10_sign},
}


def build_varga(planets, lagna_lon, key):
    """Return {sign_index: [planet names]} + ascendant sign for a divisional chart."""
    fn = DIVISIONAL[key]["fn"]
    asc = fn(lagna_lon)
    houses = {i: [] for i in range(12)}
    for name, p in planets.items():
        houses[fn(p["lon"])].append(name)
    return {"asc_sign": asc, "houses": houses, "name": DIVISIONAL[key]["name"]}


# --------------------------------------------------------------------------
# Vimshottari dasha
# --------------------------------------------------------------------------

def _add_years(dt, years):
    return dt + timedelta(days=years * SUN_YEAR_DAYS)


def vimshottari(moon_lon, birth_dt, depth=3, until=None):
    """Build a nested Vimshottari dasha tree down to `depth` levels."""
    nk = nakshatra_of(moon_lon)
    start_idx = VIMSHOTTARI_ORDER.index(nk["lord"])
    balance_years = VIMSHOTTARI_YEARS[nk["lord"]] * (1 - nk["elapsed"])

    def build(level, start_dt, span_years, seq_start_idx, is_root=False):
        nodes = []
        cursor = start_dt
        n = len(VIMSHOTTARI_ORDER)
        for i in range(9):
            lord = VIMSHOTTARI_ORDER[(seq_start_idx + i) % n]
            full = VIMSHOTTARI_YEARS[lord]
            dur = span_years * (full / 120.0)
            if is_root and i == 0:
                dur = balance_years
            end = cursor + timedelta(days=dur * SUN_YEAR_DAYS)
            node = {"lord": lord, "start": cursor, "end": end}
            if level < depth:
                sub = build(level + 1, cursor, dur,
                            VIMSHOTTARI_ORDER.index(lord))
                node["sub"] = sub
            nodes.append(node)
            cursor = end
        return nodes

    tree = build(1, birth_dt, 120.0, start_idx, is_root=True)
    return {"moon_nakshatra": nk, "tree": tree}


def dasha_at(tree, when):
    """Return the active mahadasha / antardasha / pratyantardasha at `when`."""
    result = {}
    for md in tree:
        if md["start"] <= when < md["end"]:
            result["maha"] = md
            for ad in md.get("sub", []):
                if ad["start"] <= when < ad["end"]:
                    result["antar"] = ad
                    for pd in ad.get("sub", []):
                        if pd["start"] <= when < pd["end"]:
                            result["pratyantar"] = pd
                    break
            break
    return result


def _iso_tree(nodes):
    """Convert a dasha tree (datetime objects) into an ISO-string tree."""
    out = []
    for n in nodes:
        node = {"lord": n["lord"],
                "start": n["start"].isoformat(),
                "end": n["end"].isoformat()}
        if "sub" in n:
            node["sub"] = _iso_tree(n["sub"])
        out.append(node)
    return out


def dasha_compact(tree, when):
    """Human summary of the current dasha chain with progress fraction."""
    chain = []
    cur = tree
    for level, label in ((0, "Mahadasha"), (1, "Antardasha"), (2, "Pratyantardasha")):
        found = None
        for node in cur:
            if node["start"] <= when < node["end"]:
                found = node
                break
        if not found:
            break
        total = (found["end"] - found["start"]).total_seconds()
        el = (when - found["start"]).total_seconds()
        chain.append({
            "level": label,
            "lord": found["lord"],
            "start": found["start"].isoformat(),
            "end": found["end"].isoformat(),
            "progress": round(el / total, 3) if total else 0,
        })
        cur = found.get("sub", [])
    return chain


# --------------------------------------------------------------------------
# Panchanga
# --------------------------------------------------------------------------

def panchanga(jd, sun_lon, moon_lon, local_dt):
    elong = norm360(moon_lon - sun_lon)
    tithi_n = int(elong // 12)  # 0..29
    paksha = "Shukla" if tithi_n < 15 else "Krishna"
    if tithi_n < 15:
        tithi_name = TITHIS[tithi_n]
    else:
        tithi_name = TITHIS_KRISHNA[tithi_n - 15]
    yoga_n = int(norm360(sun_lon + moon_lon) // (360 / 27))
    karana_n = int(elong // 6)
    if karana_n == 0:
        karana = "Kimstughna"
    elif karana_n >= 57:
        karana = ["Shakuni", "Chatushpada", "Naga"][karana_n - 57]
    else:
        karana = KARANAS[(karana_n - 1) % 7]
    return {
        "tithi": f"{paksha} {tithi_name}",
        "paksha": paksha,
        "tithi_num": tithi_n + 1,
        "nakshatra": nakshatra_of(moon_lon)["name"],
        "yoga": NITYA_YOGA[yoga_n],
        "karana": karana,
        "vara": WEEKDAYS[(int(local_dt.weekday()) + 1) % 7] + f" ({local_dt.strftime('%A')})",
        "sunrise": None,
    }


# --------------------------------------------------------------------------
# Yogas & combinations
# --------------------------------------------------------------------------

def detect_yogas(planets, lagna_sign):
    houses = {p: planets[p]["house"] for p in planets}
    signs = {p: planets[p]["sign"] for p in planets}
    yogas = []

    def add(name, sanskrit, desc, kind="positive"):
        yogas.append({"name": name, "sanskrit": sanskrit, "desc": desc, "type": kind})

    # Budhaditya
    if houses["Sun"] == houses["Mercury"]:
        add("Budhaditya", "Budhāditya", "Sun and Mercury together — sharp intellect, "
            "communication and analytical ability.", "positive")
    # Chandra-Mangal
    if houses["Moon"] == houses["Mars"]:
        add("Chandra-Mangal", "Chandra-Maṅgala", "Moon with Mars — drive, enterprise and "
            "the ability to earn through initiative.", "positive")
    # Gajakesari — Jupiter in kendra from Moon
    d = ((signs["Jupiter"] - signs["Moon"]) % 12) + 1
    if d in (1, 4, 7, 10):
        add("Gajakesari", "Gajakesarī", "Jupiter in a kendra from the Moon — wisdom, "
            "reputation, generosity and good fortune.", "positive")
    # Panch Mahapurusha
    mahapurusha = {"Mars": ("Ruchaka", "Rucaka"), "Mercury": ("Bhadra", "Bhadra"),
                   "Jupiter": ("Hamsa", "Haṃsa"), "Venus": ("Malavya", "Mālavya"),
                   "Saturn": ("Shasha", "Śaśa")}
    for p, (en, sa) in mahapurusha.items():
        if planets[p]["dignity"] in ("Exalted", "Own sign", "Moolatrikona") and \
           houses[p] in (1, 4, 7, 10):
            add(f"{en} Yoga", sa, f"{p} in its own or exaltation sign placed in a kendra "
                f"from the ascendant — a 'great person' combination for {p.lower()}.", "positive")
    # Sunapha / Anapha / Durudhara / Kemadruma (from Moon)
    second = ((signs["Moon"]) % 12 + 1) % 12
    twelfth = (signs["Moon"] - 1) % 12
    in2 = [p for p in planets if p not in ("Moon", "Sun") and signs[p] == second]
    in12 = [p for p in planets if p not in ("Moon", "Sun") and signs[p] == twelfth]
    with_moon = [p for p in planets if p != "Moon" and signs[p] == signs["Moon"]]
    if in2 and in12:
        add("Durudhara", "Durudharā", "Planets flanking the Moon on both sides — comfort, "
            "resources and helpful associates.", "positive")
    elif in2:
        add("Sunapha", "Sunaphā", "A planet in the 2nd from the Moon — self-earned wealth "
            "and recognition.", "positive")
    elif in12:
        add("Anapha", "Anaphā", "A planet in the 12th from the Moon — renunciation, "
            "health-consciousness and inner depth.", "mixed")
    elif not with_moon:
        add("Kemadruma", "Kemadruma", "The Moon stands isolated — emotional self-reliance; "
            "early life may feel unsupported. Cancelled by strong Jupiter/Venus.",
            "challenging")
    # Kaal Sarpa
    rahu = planets["Rahu"]["lon"]
    ketu = planets["Ketu"]["lon"]
    def between(L, a, b):
        if a < b:
            return a < L < b
        return L > a or L < b
    side_a = [p for p in planet_list_seven() if between(planets[p]["lon"], rahu, ketu)]
    if len(side_a) == 7 or len(side_a) == 0:
        add("Kaal Sarpa", "Kāla Sarpa", "All seven planets lie on one side of the Rahu–Ketu "
            "axis — intense, fated life themes with dramatic rise after struggle.", "challenging")
    # Raja yoga — kendra lord + trikona lord relation
    kendra_lords = {house_lord(h, lagna_sign) for h in (1, 4, 7, 10)}
    trikona_lords = {house_lord(h, lagna_sign) for h in (1, 5, 9)}
    for k in kendra_lords:
        for tr in trikona_lords:
            if k == tr:
                continue
            if planets[k]["house"] == planets[tr]["house"]:
                add("Raja Yoga", "Rāja Yoga", f"Kendra lord {k} joins trikona lord {tr} — "
                    f"authority, elevation and success.", "positive")
                break
    # Dhana yoga
    l2 = house_lord(2, lagna_sign)
    l11 = house_lord(11, lagna_sign)
    if planets[l2]["house"] == planets[l11]["house"]:
        add("Dhana Yoga", "Dhana Yoga", f"Lords of 2 (wealth) and 11 (gains) combine — "
            f"strong capacity for accumulating wealth.", "positive")
    # Neecha Bhanga
    for p in planet_list_seven():
        if planets[p]["dignity"] == "Debilitated":
            disp = SIGN_LORD[planets[p]["sign"]]
            if disp != p and planets[disp]["house"] in (1, 4, 7, 10):
                add("Neecha Bhanga", "Nīca Bhaṅga", f"The debilitation of {p} is cancelled by "
                    f"its dispositor {disp} in a kendra — early setback turns into strength.",
                    "positive")
    return yogas


def planet_list_seven():
    return ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]


# --------------------------------------------------------------------------
# Aspects between planets (whole-sign graha drishti)
# --------------------------------------------------------------------------

def compute_aspects(planets):
    contacts = []
    names = list(planets.keys())
    for i, p in enumerate(names):
        info = planets[p]
        asp_houses = [((info["house"] - 1 + (d - 1)) % 12) + 1 for d in ASPECTS[p]]
        for q in names[i + 1:]:
            if planets[q]["house"] in asp_houses:
                contacts.append({"from": p, "to": q})
    return contacts


# --------------------------------------------------------------------------
# Master function
# --------------------------------------------------------------------------

def compute_chart(year, month, day, hour, minute, second, lat, lon, tzname,
                  place_name="", name="", gender="", ayanamsa="lahiri"):
    if ayanamsa.lower() == "raman":
        swe.set_sid_mode(swe.SIDM_RAMAN)
    else:
        swe.set_sid_mode(swe.SIDM_LAHIRI)

    jd, local_dt, utc_dt = julian_day_local(year, month, day, hour, minute, second, tzname)
    ayan = _ayanamsa(jd)
    asc_lon, mc_lon, hsys, cusps = _ascendant(jd, lat, lon)
    lagna_sign = sign_of(asc_lon)
    planets = build_planets(jd, lat, lon, lagna_sign)

    # house lordship map
    house_lords = {h: house_lord(h, lagna_sign) for h in range(1, 13)}
    planet_rulership = {}
    for p in planets:
        planet_rulership[p] = [h for h in range(1, 13) if house_lords[h] == p]

    # occupations of houses
    house_occupants = {h: [] for h in range(1, 13)}
    for p, info in planets.items():
        house_occupants[info["house"]].append(p)

    # divisional charts
    vargas = {}
    for key in DIVISIONAL:
        vargas[key] = build_varga(planets, asc_lon, key)
    # navamsa lagna
    nav_lagna = vargas["D9"]["asc_sign"]

    dasha = vimshottari(planets["Moon"]["lon"], local_dt)
    now = datetime.now(timezone.utc)
    now_local = now.astimezone(ZoneInfo(tzname))

    # ---- current transits ----
    today_jd = swe.julday(now.year, now.month, now.day,
                          now.hour + now.minute / 60.0, swe.GREG_CAL)
    transit_raw = _planet_positions(today_jd)
    transit = {}
    for p in PLANET_ORDER:
        L = transit_raw[p]["lon"]
        transit[p] = {
            "sign": sign_of(L),
            "sign_name": SIGNS[sign_of(L)][0],
            "deg_in_sign": round(deg_in_sign(L), 4),
            "deg_dms": fmt_dms(deg_in_sign(L)),
            "house_from_lagna": house_from_sign(sign_of(L), lagna_sign),
            "house_from_moon": house_from_sign(sign_of(L), planets["Moon"]["sign"]),
            "nakshatra": nakshatra_of(L)["name"],
            "retrograde": transit_raw[p]["speed"] < 0 or p in ("Rahu", "Ketu"),
        }
    transit_panchanga = panchanga(today_jd, transit_raw["Sun"]["lon"],
                                  transit_raw["Moon"]["lon"], now_local)

    # sade sati: Saturn transiting 12th / 1st / 2nd from natal Moon
    sat_from_moon = transit["Saturn"]["house_from_moon"]
    sade_sati = sat_from_moon in (12, 1, 2)

    return {
        "meta": {
            "name": name,
            "gender": gender,
            "place": place_name,
            "lat": lat, "lon": lon, "tz": tzname,
            "local_dt": local_dt.isoformat(),
            "local_dt_display": local_dt.strftime("%d %b %Y, %H:%M:%S"),
            "utc_dt": utc_dt.isoformat(),
            "jd": round(jd, 6),
            "ayanamsa": ayanamsa.title(),
            "ayanamsa_value": round(ayan, 4),
            "house_system": hsys,
        },
        "ascendant": {
            "lon": round(asc_lon, 4),
            "sign": lagna_sign,
            "sign_name": SIGNS[lagna_sign][0],
            "sign_sanskrit": SIGNS[lagna_sign][1],
            "deg_in_sign": round(deg_in_sign(asc_lon), 4),
            "deg_dms": fmt_dms(deg_in_sign(asc_lon)),
            "nakshatra": nakshatra_of(asc_lon)["name"],
            "lord": SIGN_LORD[lagna_sign],
        },
        "planets": planets,
        "planet_order": PLANET_ORDER,
        "house_lords": {str(k): v for k, v in house_lords.items()},
        "planet_rulership": planet_rulership,
        "house_occupants": {str(k): v for k, v in house_occupants.items()},
        "aspects": compute_aspects(planets),
        "yogas": detect_yogas(planets, lagna_sign),
        "panchanga": panchanga(jd, planets["Sun"]["lon"], planets["Moon"]["lon"], local_dt),
        "vargas": vargas,
        "navamsa_lagna": nav_lagna,
        "dasha": {
            "tree": _iso_tree(dasha["tree"]),
            "moon_nakshatra": dasha["moon_nakshatra"],
            "current_chain": dasha_compact(dasha["tree"], now),
        },
        "current": {
            "asof": now_local.isoformat(),
            "asof_display": now_local.strftime("%d %b %Y, %H:%M"),
            "transits": transit,
            "panchanga": transit_panchanga,
            "sade_sati": sade_sati,
            "saturn_from_moon_house": sat_from_moon,
        },
    }
