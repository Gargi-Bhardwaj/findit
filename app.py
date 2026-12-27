import io
import os
import time
from datetime import date
from urllib.parse import quote

import qrcode
from flask import (Flask, render_template, request, redirect, url_for,
                   abort, session, send_file)
from werkzeug.utils import secure_filename

from database import (init_db, add_item, get_items, get_item, update_status,
                      get_stats, add_claim, get_claims, review_claim)
from matching import find_matches

app = Flask(__name__)
app.secret_key = "change-this-to-something-random"
ADMIN_PASSWORD = "admin123"   # hackathon-level security only
STATUSES = ["Reported", "Matched", "Claimed", "Returned"]

@app.context_processor
def inject_globals():
    return {"is_admin": session.get("admin", False), "statuses": STATUSES}
app.config["UPLOAD_FOLDER"] = os.path.join("static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024   # 5 MB limit

init_db()

CATEGORIES = ["Electronics", "Books", "Accessories", "Clothing", "ID/Cards", "Bags", "Other"]
LOCATIONS = ["Library", "Canteen", "Computer Lab", "Main Building", "Hostel", "Sports Ground", "Other"]
ALLOWED = {"png", "jpg", "jpeg"}

def save_image(file):
    if not file or file.filename == "":
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED:
        return None
    filename = f"{int(time.time())}_{secure_filename(file.filename)}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    return filename

def handle_report(report_type):
    if request.method == "POST":
        hidden = request.form.get("hidden_detail", "").strip() if report_type == "Found" else None
        add_item(
            report_type,
            request.form["item_name"].strip(),
            request.form["category"],
            request.form["description"].strip(),
            request.form["location"],
            request.form["item_date"],
            save_image(request.files.get("image")),
            hidden_detail=hidden or None,
        )
        return redirect(url_for("items"))
    return render_template("report_form.html", report_type=report_type,
                           categories=CATEGORIES, locations=LOCATIONS,
                           selected_location=request.args.get("location"),
                           today=date.today().isoformat())

@app.route("/")
def home():
    stats = get_stats()
    recent = get_items()[:6]
    return render_template("index.html", stats=stats, recent=recent)

@app.route("/report-lost", methods=["GET", "POST"])
def report_lost():
    return handle_report("Lost")

@app.route("/report-found", methods=["GET", "POST"])
def report_found():
    return handle_report("Found")

@app.route("/items")
def items():
    results = get_items(
        search=request.args.get("search"),
        category=request.args.get("category"),
        location=request.args.get("location"),
        report_type=request.args.get("type"),
        date_from=request.args.get("date_from"),
        date_to=request.args.get("date_to"),
    )
    return render_template("items.html", items=results,
                           categories=CATEGORIES, locations=LOCATIONS)

@app.route("/item/<int:item_id>")
def item_details(item_id):
    item = get_item(item_id)
    if item is None:
        abort(404)
    return render_template("item_details.html", item=item)
@app.route("/matches/<int:item_id>")
def matches(item_id):
    item = get_item(item_id)
    if item is None:
        abort(404)
    return render_template("matches.html", item=item, matches=find_matches(item))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        error = "Wrong password"
    return render_template("admin_login.html", error=error)

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("items"))

@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    return render_template("admin.html", stats=get_stats())

@app.route("/update-status/<int:item_id>", methods=["POST"])
def update_item_status(item_id):
    if not session.get("admin"):
        abort(403)
    new_status = request.form.get("status")
    if new_status not in STATUSES:
        abort(400)
    update_status(item_id, new_status)
    return redirect(request.referrer or url_for("item_details", item_id=item_id))

@app.route("/claim/<int:item_id>", methods=["GET", "POST"])
def claim_item(item_id):
    item = get_item(item_id)
    if item is None or item["report_type"] != "Found" or item["status"] == "Returned":
        abort(404)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        answer = request.form.get("answer", "").strip()
        if not (name and contact and answer):
            return render_template("claim_form.html", item=item,
                                   error="Please fill in every field.")
        add_claim(item_id, name, contact, answer)
        return redirect(url_for("claim_submitted", item_id=item_id))
    return render_template("claim_form.html", item=item, error=None)

@app.route("/claim/<int:item_id>/submitted")
def claim_submitted(item_id):
    item = get_item(item_id)
    if item is None:
        abort(404)
    return render_template("claim_submitted.html", item=item)

@app.route("/admin/claims")
def admin_claims():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    return render_template("admin_claims.html", claims=get_claims())

@app.route("/admin/claims/<int:claim_id>/<decision>", methods=["POST"])
def decide_claim(claim_id, decision):
    if not session.get("admin"):
        abort(403)
    if decision not in ("approve", "reject"):
        abort(400)
    review_claim(claim_id, "Approved" if decision == "approve" else "Rejected")
    return redirect(url_for("admin_claims"))

@app.route("/qr/<location>")
def qr_code(location):
    if location not in LOCATIONS:
        abort(404)
    target = request.host_url + "report-found?location=" + quote(location)
    img = qrcode.make(target)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")

@app.route("/dropoff")
def dropoff():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    return render_template("dropoff.html", locations=LOCATIONS)

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")