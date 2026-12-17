"""Adds one history record to history.db. Edit the values, then run."""
from engine import open_db

db = open_db("history.db")
db.execute("INSERT INTO records VALUES(?,?,?,?,?,?,?)",
    # patient_id, category, name, value, recorded_on, status, source
    ("P001", "diagnosis", "Type 2 diabetes", None, "2020-05-01", "active", "clinic record"))
db.commit()
print("Added")
