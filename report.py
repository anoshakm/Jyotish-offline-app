"""
report.py — Interpretation layer.

Turns the raw samskrit/calculations from jyotish.py into readable analysis:
personality, life-area predictions ("all the possibilities"), planet-by-planet
notes, current-status narrative and dasha guidance.
"""
from __future__ import annotations

import jyotish as J

BENEFICS = {"Jupiter", "Venus", "Mercury", "Moon"}
MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}

PLANET_THEME = {
    "Sun": "ego, authority, vitality, the father and self-confidence",
    "Moon": "emotions, mind, nurturing, the mother and public life",
    "Mars": "courage, drive, competition and technical skill",
    "Mercury": "intelligence, speech, commerce and communication",
    "Jupiter": "wisdom, expansion, fortune, ethics and guidance",
    "Venus": "love, beauty, comfort, art and relationships",
    "Saturn": "discipline, endurance, responsibility and karma",
    "Rahu": "ambition, innovation, foreign things and unconventional gains",
    "Ketu": "detachment, spirituality, intuition and past-life skills",
}

HOUSE_DOMAIN = [
    "yourself, your body and personality", "wealth, speech and family",
    "courage, siblings and skills", "home, mother and inner peace",
    "creativity, children and intelligence", "health, service and rivals",
    "marriage, partnership and the public", "longevity, transformation and the occult",
    "fortune, dharma and higher learning", "career, status and authority",
    "income, friends and aspirations", "loss, foreign lands and liberation",
]

LAGNA_PERSONALITY = {
    "Aries": "You are pioneering, direct and quick to act. Independence matters to you, "
             "and you thrive when you lead rather than follow.",
    "Taurus": "You are steady, patient and grounded. You value comfort, beauty and "
              "security, and you build slowly but unshakeably.",
    "Gemini": "You are curious, witty and adaptable. Communication and learning come "
              "naturally, and you enjoy variety and mental stimulation.",
    "Cancer": "You are caring, intuitive and emotionally deep. Family and belonging "
              "anchor you, and you read people's feelings effortlessly.",
    "Leo": "You are warm, generous and dignified. You shine when recognised, and you "
           "have a natural flair for leadership and self-expression.",
    "Virgo": "You are precise, analytical and service-minded. You notice details others "
             "miss and excel at perfecting systems and skills.",
    "Libra": "You are diplomatic, fair and relationship-oriented. Harmony and partnership "
             "drive you, and you have an eye for balance and beauty.",
    "Scorpio": "You are intense, private and powerful. You are drawn to depth, truth and "
               "transformation, and you rebound from anything.",
    "Sagittarius": "You are optimistic, philosophical and freedom-loving. You seek meaning, "
                   "travel and higher knowledge, and you inspire others.",
    "Capricorn": "You are ambitious, disciplined and pragmatic. You climb methodically "
                 "toward long-term goals and carry responsibility well.",
    "Aquarius": "You are original, humanitarian and independent. You think ahead of your "
                "time and value freedom, friendship and ideals.",
    "Pisces": "You are compassionate, imaginative and spiritually sensitive. You feel "
              "deeply, dream vividly and give generously.",
}

DASHA_TEXT = {
    "Sun": "a period of visibility, authority and recognition; identity and purpose come "
           "into focus, with dealings involving government or father-figures.",
    "Moon": "a period of emotional focus, public connection and nurturing; the mind is "
            "active and matters of home and mother are highlighted.",
    "Mars": "a period of drive, courage and competition; property, siblings and technical "
            "ventures advance, though temper needs watching.",
    "Mercury": "a period of intellect, communication and commerce; study, business, "
               "writing and negotiation flourish.",
    "Jupiter": "a period of growth, wisdom and fortune; children, education, wealth and "
               "guidance bring expansion and blessings.",
    "Venus": "a period of love, comfort, beauty and prosperity; relationships, art, "
             "luxuries and finances are emphasised.",
    "Saturn": "a period of discipline, hard work and karmic lessons; slow but lasting "
              "achievement through patience and responsibility.",
    "Rahu": "a period of ambition, expansion and unconventional opportunity; foreign "
            "connections, technology and sudden gains, tempered by illusion.",
    "Ketu": "a period of detachment, introspection and spiritual insight; worldly "
            "matters may recede as inner clarity grows.",
}

GOCHARA_FAVOURABLE = {
    "Sun": [3, 6, 10, 11], "Moon": [1, 3, 6, 7, 10, 11],
    "Mars": [3, 6, 11], "Mercury": [2, 4, 6, 8, 10, 11],
    "Jupiter": [2, 5, 7, 9, 11], "Venus": [1, 2, 3, 4, 5, 8, 9, 11, 12],
    "Saturn": [3, 6, 11], "Rahu": [3, 6, 10, 11], "Ketu": [3, 6, 11],
}

LIFE_AREAS = [
    ("Personality & Vitality", [1, 3]), ("Wealth & Finance", [2, 11]),
    ("Career & Profession", [10, 6]), ("Marriage & Relationships", [7, 2]),
    ("Education & Intellect", [4, 5]), ("Home & Family", [4, 2]),
    ("Children & Creativity", [5, 9]), ("Health & Wellbeing", [1, 6]),
    ("Fortune & Spirituality", [9, 12]), ("Foreign & Gains", [11, 12]),
]

RATING_TXT = {5: "Excellent", 4: "Strong", 3: "Balanced", 2: "Needs care", 1: "Challenging"}


def _planet_line(chart, p):
    info = chart["planets"][p]
    h = info["house"]
    bits = [f"{p} sits in the {h}th house ({HOUSE_DOMAIN[h-1]}) in "
            f"{info['sign_name']} ({info['deg_dms']}), nakshatra {info['nakshatra']}."]
    if info["dignity"] in ("Exalted", "Moolatrikona", "Own sign"):
        bits.append(f"Its {info['dignity'].lower()} position strengthens "
                    f"{PLANET_THEME[p]}.")
    elif info["dignity"] == "Debilitated":
        bits.append(f"As it is debilitated, {PLANET_THEME[p]} needs conscious effort "
                    f"and maturation.")
    elif info["dignity"] == "Enemy":
        bits.append("Placed in an inimical sign, its results come with friction.")
    if info["retrograde"]:
        bits.append("Retrograde motion gives an inward, revisiting, karmic quality.")
    if info["combust"]:
        bits.append("Combust with the Sun, its significations are somewhat veiled.")
    return " ".join(bits)


def house_strength(chart, h):
    occ = chart["house_occupants"][str(h)]
    score = 0.0
    for p in occ:
        pi = chart["planets"][p]
        score += pi["dignity_score"]
        score += 1.2 if p in BENEFICS else -1.0
        if pi and pi["retrograde"]:
            score -= 0.3
        if pi["combust"]:
            score -= 0.5
    lord = chart["house_lords"][str(h)]
    lordh = chart["planets"][lord]["house"]
    if lordh in (1, 2, 4, 5, 7, 9, 10, 11):
        score += 1.0
    elif lordh in (6, 8, 12):
        score -= 1.0
    score += chart["planets"][lord]["dignity_score"] * 0.5
    return score


def _rating(score):
    if score >= 3.5:
        return 5
    if score >= 1.5:
        return 4
    if score >= -0.5:
        return 3
    if score >= -2.5:
        return 2
    return 1


def build_report(chart):
    asc = chart["ascendant"]
    lagna = asc["sign_name"]
    moon = chart["planets"]["Moon"]
    sun = chart["planets"]["Sun"]

    # ---- personality ----
    personality = LAGNA_PERSONALITY.get(lagna, "")
    personality += (f" Your Moon in {moon['sign_name']} colours the mind with "
                    f"{PLANET_THEME['Moon']} shaped by that sign's nature, while your "
                    f"Sun in {sun['sign_name']} directs the soul's purpose toward "
                    f"{HOUSE_DOMAIN[sun['house']-1]}.")

    # ---- strengths & challenges ----
    best = sorted(range(1, 13), key=lambda h: house_strength(chart, h), reverse=True)
    strengths = [f"{h}th house – {HOUSE_DOMAIN[h-1].split(',')[0].strip().title()}"
                 for h in best[:3]]
    challenges = [f"{h}th house – {HOUSE_DOMAIN[h-1].split(',')[0].strip().title()}"
                  for h in best[-3:]]

    # ---- planet notes ----
    planet_notes = {p: _planet_line(chart, p) for p in chart["planet_order"]}

    # ---- life areas ----
    areas = []
    for name, houses in LIFE_AREAS:
        score = sum(house_strength(chart, h) for h in houses) / len(houses)
        r = _rating(score)
        # narrative
        h0 = houses[0]
        lord = chart["house_lords"][str(h0)]
        lordh = chart["planets"][lord]["house"]
        lordd = chart["planets"][lord]["dignity"]
        occ = chart["house_occupants"][str(h0)]
        txt = (f"This area is governed chiefly by your {h0}th house "
               f"({HOUSE_DOMAIN[h0-1]}), ruled by {lord}, which is placed in your "
               f"{lordh}th house in {chart['planets'][lord]['sign_name']} "
               f"({lordd}).")
        if occ:
            txt += " Occupants here: " + ", ".join(occ) + "."
        if r >= 4:
            txt += " Overall this is a supportive, productive zone of life."
        elif r == 3:
            txt += " Results are mixed and steadied by effort and timing."
        else:
            txt += " This is a growth area — patience and remedies help; maturity improves it."
        areas.append({"name": name, "rating": r, "label": RATING_TXT[r],
                      "score": round(score, 2), "text": txt, "houses": houses})

    # ---- current status narrative ----
    cur = chart["current"]
    chain = chart["dasha"]["current_chain"]
    cur_lines = []
    if chain:
        md = chain[0]
        cur_lines.append(
            f"You are running {md['lord']} Mahadasha "
            f"(until {md['end'][:10]}), {int(md['progress']*100)}% elapsed — "
            f"{DASHA_TEXT.get(md['lord'],'')}")
    if len(chain) > 1:
        ad = chain[1]
        cur_lines.append(f"Within it, {ad['lord']} Antardasha (till {ad['end'][:10]}) adds "
                         f"the flavour of {DASHA_TEXT.get(ad['lord'],'')}")
    if cur["sade_sati"]:
        cur_lines.append("Saturn is transiting the 12th/1st/2nd from your natal Moon "
                         "(Sade Sati) — a maturing, effortful phase; keep routine and "
                         "patience high.")
    else:
        cur_lines.append("Saturn is not in the Sade Sati zone from your Moon, which eases "
                         "general pressure on the mind.")

    natal_moon_sign = moon["sign"]
    fav, unfav = [], []
    for p, t in cur["transits"].items():
        rel = ((t["sign"] - natal_moon_sign) % 12) + 1
        if rel in GOCHARA_FAVOURABLE.get(p, []):
            fav.append(f"{p} in {t['sign_name']} ({rel}th from Moon)")
        else:
            unfav.append(f"{p} in {t['sign_name']} ({rel}th from Moon)")
    cur_lines.append("Supportive transits: " + ", ".join(fav[:6]) + ".")
    cur_lines.append("Transits needing care: " + ", ".join(unfav[:6]) + ".")

    # ---- predictions (possibilities) ----
    predictions = []
    if chain:
        md_lord = chain[0]["lord"]
        predictions.append(
            f"During the remaining {md_lord} Mahadasha, themes of "
            f"{PLANET_THEME.get(md_lord,'')} will keep surfacing. Lean into its "
            f"positive expression, especially in the houses ruled by {md_lord}.")
    predictions.append(
        f"Your strongest natal house is the {best[0]}th "
        f"({HOUSE_DOMAIN[best[0]-1]}). This is your natural channel of success.")
    predictions.append(
        f"Your {best[-1]}th house ({HOUSE_DOMAIN[best[-1]-1]}) is the weakest link; "
        f"conscious effort, discipline and remedial measures add the most value here.")
    for y in chart["yogas"]:
        if y["type"] == "positive":
            predictions.append(f"{y['name']}: {y['desc']}")
    for y in chart["yogas"]:
        if y["type"] == "challenging":
            predictions.append(f"{y['name']} (challenging): {y['desc']}")

    # ---- remedies (time-honoured) ----
    remedies = []
    weak_house = best[-1]
    remedies.append(f"Strengthen the {weak_house}th house by serving "
                    f"{HOUSE_DOMAIN[weak_house-1]}; small consistent actions compound.")
    remedies.append("Chant or reflect on the ruling planet of your Ascendant "
                    f"({asc['lord']}) on its weekday; donate to related causes.")
    if chart["planets"]["Saturn"]["dignity"] in ("Debilitated", "Enemy") or cur["sade_sati"]:
        remedies.append("Saturn: keep promises, be punctual, and do service (Shani) — "
                        "discipline is the real remedy.")
    remedies.append("Honour the Moon (your mind): adequate rest, water, and time with "
                    "family stabilise everything else.")

    return {
        "personality": personality,
        "summary": (
            f"{chart['meta'].get('name') or 'You'} have {lagna} Ascendant with the Moon in "
            f"{moon['sign_name']} and the Sun in {sun['sign_name']}. "
            f"The strongest area of the chart is the {best[0]}th house, "
            f"the most demanding is the {best[-1]}th."),
        "strengths": strengths,
        "challenges": challenges,
        "planet_notes": planet_notes,
        "life_areas": areas,
        "current_narrative": cur_lines,
        "predictions": predictions,
        "remedies": remedies,
    }
