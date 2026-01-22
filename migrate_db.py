import sqlite3
from pathlib import Path

DB_PATH = Path("data.sqlite3")

def column_exists(conn, table, column):
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in cur.fetchall()]
    return column in cols

def main():
    conn = sqlite3.connect(DB_PATH)
    try:
        if not column_exists(conn, "ventes", "motif_annulation"):
            conn.execute("ALTER TABLE ventes ADD COLUMN motif_annulation TEXT;")
            conn.commit()
            print("OK: colonne motif_annulation ajoutée")
        else:
            print("OK: colonne motif_annulation déjà présente")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
