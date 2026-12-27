from datetime import datetime
from difflib import SequenceMatcher
from database import get_connection

THRESHOLD = 60

def text_similarity(a, b):
    a, b = (a or "").lower().strip(), (b or "").lower().strip()
    if not a or not b:
        return 0
    return SequenceMatcher(None, a, b).ratio()

def date_close(d1, d2, days=2):
    try:
        diff = abs((datetime.strptime(d1, "%Y-%m-%d") - datetime.strptime(d2, "%Y-%m-%d")).days)
        return diff <= days
    except (ValueError, TypeError):
        return False

def score_pair(a, b):
    score = 0
    reasons = []
    if a["category"] == b["category"]:
        score += 30
        reasons.append("Same category")
    if a["location"] == b["location"]:
        score += 30
        reasons.append("Same location")

    # Compare name + description together
    text_a = f"{a['item_name']} {a['description'] or ''}"
    text_b = f"{b['item_name']} {b['description'] or ''}"
    sim = text_similarity(text_a, text_b)
    points = round(sim * 25)
    if points > 0:
        score += points
        reasons.append(f"Similar description ({int(sim * 100)}%)")

    if date_close(a["item_date"], b["item_date"]):
        score += 15
        reasons.append("Dates are close")
    return score, reasons

def find_matches(item):
    opposite = "Found" if item["report_type"] == "Lost" else "Lost"
    conn = get_connection()
    candidates = conn.execute(
        "SELECT * FROM items WHERE report_type = ? AND status != 'Returned'",
        (opposite,),
    ).fetchall()
    conn.close()

    matches = []
    for c in candidates:
        score, reasons = score_pair(item, c)
        if score >= THRESHOLD:
            matches.append({"item": c, "score": score, "reasons": reasons})
    matches.sort(key=lambda m: m["score"], reverse=True)
    return matches