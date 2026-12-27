from database import init_db, add_item, update_status, get_connection

init_db()

# (type, name, category, description, location, date)
SAMPLES = [
    # Matching pair 1: calculator
    ("Lost",  "Scientific Calculator", "Electronics", "Black Casio fx-991 with scratched cover", "Computer Lab", "2026-11-20"),
    ("Found", "Calculator", "Electronics", "Black Casio scientific calculator", "Computer Lab", "2026-11-21"),
    # Matching pair 2: water bottle
    ("Lost",  "Water Bottle", "Accessories", "Blue steel bottle with a sticker", "Canteen", "2026-11-18"),
    ("Found", "Blue Bottle", "Accessories", "Blue steel water bottle", "Canteen", "2026-11-19"),
    # Matching pair 3: ID card
    ("Lost",  "Student ID Card", "ID/Cards", "College ID card in a green holder", "Library", "2026-11-15"),
    ("Found", "ID Card", "ID/Cards", "Student ID card with green holder", "Library", "2026-11-16"),
    # Matching pair 4: backpack
    ("Lost",  "Black Backpack", "Bags", "Black Wildcraft bag with laptop inside", "Main Building", "2026-11-12"),
    ("Found", "Backpack", "Bags", "Black backpack, Wildcraft brand", "Main Building", "2026-11-12"),
    # Unmatched lost items
    ("Lost",  "Data Structures Textbook", "Books", "Thick blue textbook with notes inside", "Library", "2026-11-10"),
    ("Lost",  "Wireless Earbuds", "Electronics", "White earbuds in a charging case", "Sports Ground", "2026-11-17"),
    ("Lost",  "Grey Hoodie", "Clothing", "Grey zip hoodie, size M", "Hostel", "2026-11-14"),
    ("Lost",  "Silver Wristwatch", "Accessories", "Silver analog watch with a leather strap", "Canteen", "2026-11-09"),
    # Unmatched found items
    ("Found", "House Keys", "Other", "Keychain with three keys and a red tag", "Main Building", "2026-11-18"),
    ("Found", "Umbrella", "Other", "Black folding umbrella", "Library", "2026-11-13"),
    ("Found", "Spectacles", "Accessories", "Black-framed glasses in a brown case", "Computer Lab", "2026-11-19"),
    ("Found", "Notebook", "Books", "Spiral notebook with physics notes", "Hostel", "2026-11-11"),
]

for r in SAMPLES:
    add_item(*r, None)

# Give the demo some variety in statuses
conn = get_connection()
ids = [row[0] for row in conn.execute("SELECT id FROM items ORDER BY id").fetchall()]
conn.close()
update_status(ids[-1], "Returned")
update_status(ids[-2], "Claimed")
update_status(ids[-3], "Matched")

print(f"Added {len(SAMPLES)} sample items.")