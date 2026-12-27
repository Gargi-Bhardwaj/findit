import sqlite3

DB = "findit.db"

def get_connection():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row   # lets you access columns by name
    return conn

def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_type TEXT NOT NULL,
            item_name TEXT NOT NULL,
            category TEXT,
            description TEXT,
            location TEXT,
            item_date TEXT,
            image TEXT,
            status TEXT DEFAULT 'Reported',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # add the new column to databases created before this feature
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(items)")]
    if "hidden_detail" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN hidden_detail TEXT")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            claimant_name TEXT NOT NULL,
            claimant_contact TEXT NOT NULL,
            answer TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (item_id) REFERENCES items(id)
        )
    """)
    conn.commit()
    conn.close()

def add_item(report_type, name, category, description, location, item_date, image,
             hidden_detail=None):
    conn = get_connection()
    conn.execute(
        "INSERT INTO items (report_type, item_name, category, description, location, "
        "item_date, image, hidden_detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (report_type, name, category, description, location, item_date, image, hidden_detail),
    )
    conn.commit()
    conn.close()

def get_items(search=None, category=None, location=None, report_type=None,
              date_from=None, date_to=None):
    query = "SELECT * FROM items WHERE status != 'Returned'"
    params = []
    if search:
        query += " AND (item_name LIKE ? OR description LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]
    if category:
        query += " AND category = ?"
        params.append(category)
    if location:
        query += " AND location = ?"
        params.append(location)
    if report_type:
        query += " AND report_type = ?"
        params.append(report_type)
    if date_from:
        query += " AND item_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND item_date <= ?"
        params.append(date_to)
    query += " ORDER BY created_at DESC"
    conn = get_connection()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return rows

def get_item(item_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    conn.close()
    return row

def update_status(item_id, new_status):
    conn = get_connection()
    conn.execute("UPDATE items SET status = ? WHERE id = ?", (new_status, item_id))
    conn.commit()
    conn.close()


def get_stats():
    conn = get_connection()

    def count(where=""):
        return conn.execute(f"SELECT COUNT(*) FROM items {where}").fetchone()[0]

    stats = {
        "total": count(),
        "matched": count("WHERE status='Matched'"),
        "claimed": count("WHERE status='Claimed'"),
        "returned": count("WHERE status='Returned'"),
        "lost": count("WHERE report_type='Lost'"),
        "found": count("WHERE report_type='Found'"),
    }
    stats["categories"] = [
        dict(r) for r in conn.execute(
            "SELECT category, COUNT(*) AS n FROM items GROUP BY category ORDER BY n DESC LIMIT 5"
        )
    ]
    stats["recent"] = conn.execute(
        "SELECT * FROM items ORDER BY created_at DESC LIMIT 8"
    ).fetchall()
    stats["pending_claims"] = conn.execute(
        "SELECT COUNT(*) FROM claims WHERE status = 'Pending'"
    ).fetchone()[0]
    conn.close()
    return stats

def add_claim(item_id, name, contact, answer):
    conn = get_connection()
    conn.execute(
        "INSERT INTO claims (item_id, claimant_name, claimant_contact, answer) "
        "VALUES (?, ?, ?, ?)",
        (item_id, name, contact, answer),
    )
    # a claim puts the item into the Claimed (pending) state
    conn.execute(
        "UPDATE items SET status = 'Claimed' WHERE id = ? AND status IN ('Reported', 'Matched')",
        (item_id,),
    )
    conn.commit()
    conn.close()

def get_claims():
    conn = get_connection()
    rows = conn.execute("""
        SELECT c.id, c.item_id, c.claimant_name, c.claimant_contact, c.answer,
               c.status, c.created_at,
               i.item_name, i.location, i.hidden_detail, i.status AS item_status
        FROM claims c JOIN items i ON i.id = c.item_id
        ORDER BY CASE c.status WHEN 'Pending' THEN 0 ELSE 1 END, c.created_at DESC
    """).fetchall()
    conn.close()
    return rows

def review_claim(claim_id, decision):
    conn = get_connection()
    claim = conn.execute("SELECT item_id FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if claim is None:
        conn.close()
        return
    item_id = claim["item_id"]
    conn.execute("UPDATE claims SET status = ? WHERE id = ?", (decision, claim_id))

    if decision == "Approved":
        # one owner per item: other pending claims are closed
        conn.execute(
            "UPDATE claims SET status = 'Rejected' "
            "WHERE item_id = ? AND id != ? AND status = 'Pending'",
            (item_id, claim_id),
        )
        conn.execute("UPDATE items SET status = 'Claimed' WHERE id = ? AND status != 'Returned'",
                     (item_id,))
    else:
        # if nobody else is waiting, the item goes back to Reported
        open_claims = conn.execute(
            "SELECT COUNT(*) FROM claims WHERE item_id = ? AND status IN ('Pending', 'Approved')",
            (item_id,),
        ).fetchone()[0]
        if open_claims == 0:
            conn.execute("UPDATE items SET status = 'Reported' WHERE id = ? AND status = 'Claimed'",
                         (item_id,))
    conn.commit()
    conn.close()