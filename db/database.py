import sqlite3
from pathlib import Path
from datetime import datetime
import csv

DB_PATH = Path("data.sqlite3")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS imports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fichier TEXT NOT NULL,
        date_import TEXT NOT NULL,
        nb_lignes INTEGER NOT NULL DEFAULT 0,
        nb_erreurs INTEGER NOT NULL DEFAULT 0
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_nom TEXT NOT NULL UNIQUE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS produits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        produit_nom TEXT NOT NULL UNIQUE,
        categorie TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS ventes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        import_id INTEGER,
        date_vente TEXT NOT NULL,
        facture_id TEXT,
        client_nom TEXT,
        produit_nom TEXT NOT NULL,
        categorie TEXT,
        canal TEXT,
        vendeur TEXT,
        ville TEXT,
        mode_paiement TEXT,
        quantite REAL NOT NULL,
        prix_unitaire REAL,
        remise REAL DEFAULT 0,
        total REAL,
        statut TEXT DEFAULT 'VALIDE',
        motif_annulation TEXT,
        date_saisie TEXT,
        FOREIGN KEY(import_id) REFERENCES imports(id) ON DELETE SET NULL
    );
    """)

    cur.execute("CREATE INDEX IF NOT EXISTS idx_ventes_date ON ventes(date_vente);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ventes_client ON ventes(client_nom);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ventes_produit ON ventes(produit_nom);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ventes_import ON ventes(import_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_imports_date ON imports(date_import);")

    conn.commit()
    conn.close()

def create_import(conn, fichier, nb_lignes, nb_erreurs):
    cur = conn.cursor()
    date_import = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "INSERT INTO imports (fichier, date_import, nb_lignes, nb_erreurs) VALUES (?, ?, ?, ?)",
        (fichier, date_import, nb_lignes, nb_erreurs)
    )
    return cur.lastrowid

def upsert_client(conn, client_nom):
    if not client_nom:
        return
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO clients (client_nom) VALUES (?)", (client_nom,))

def upsert_produit(conn, produit_nom, categorie):
    if not produit_nom:
        return
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO produits (produit_nom, categorie) VALUES (?, ?)",
        (produit_nom, categorie)
    )

def insert_vente(conn, import_id, vente):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO ventes (
            import_id, date_vente, facture_id, client_nom, produit_nom, categorie,
            canal, vendeur, ville, mode_paiement, quantite, prix_unitaire, remise,
            total, statut, motif_annulation, date_saisie
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        import_id,
        vente.get("date_vente"),
        vente.get("facture_id"),
        vente.get("client_nom"),
        vente.get("produit_nom"),
        vente.get("categorie"),
        vente.get("canal"),
        vente.get("vendeur"),
        vente.get("ville"),
        vente.get("mode_paiement"),
        vente.get("quantite"),
        vente.get("prix_unitaire"),
        vente.get("remise"),
        vente.get("total"),
        vente.get("statut", "VALIDE"),
        vente.get("motif_annulation"),
        vente.get("date_saisie")
    ))

def import_sales(fichier, cleaned_sales, nb_lignes, nb_erreurs):
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        import_id = create_import(conn, fichier, nb_lignes, nb_erreurs)

        for v in cleaned_sales:
            upsert_client(conn, v.get("client_nom"))
            upsert_produit(conn, v.get("produit_nom"), v.get("categorie"))
            insert_vente(conn, import_id, v)

        conn.commit()
        return import_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def list_imports(limit=200):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, date_import, fichier, nb_lignes, nb_erreurs
            FROM imports
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        return cur.fetchall()
    finally:
        conn.close()

def get_import_summary(import_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM ventes WHERE import_id = ?", (import_id,))
        nb_ventes = cur.fetchone()[0]
        cur.execute("SELECT MIN(date_vente), MAX(date_vente) FROM ventes WHERE import_id = ?", (import_id,))
        date_min, date_max = cur.fetchone()
        return nb_ventes, date_min, date_max
    finally:
        conn.close()

def delete_import(import_id):
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        cur = conn.cursor()
        cur.execute("DELETE FROM ventes WHERE import_id = ?", (import_id,))
        cur.execute("DELETE FROM imports WHERE id = ?", (import_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def export_import_to_csv(import_id, out_path, delimiter=";", encoding="utf-8"):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT
              date_vente, facture_id, client_nom, produit_nom, categorie, canal, vendeur, ville,
              mode_paiement, quantite, prix_unitaire, remise, total, statut, motif_annulation, date_saisie
            FROM ventes
            WHERE import_id = ?
            ORDER BY id ASC
        """, (import_id,))
        rows = cur.fetchall()

        headers = [
            "date_vente", "facture_id", "client_nom", "produit_nom", "categorie", "canal", "vendeur", "ville",
            "mode_paiement", "quantite", "prix_unitaire", "remise", "total", "statut", "motif_annulation", "date_saisie"
        ]

        with open(out_path, "w", newline="", encoding=encoding) as f:
            w = csv.writer(f, delimiter=delimiter)
            w.writerow(headers)
            for r in rows:
                w.writerow(list(r))

        return len(rows)
    finally:
        conn.close()

def list_distinct_values(column, limit=2000):
    if column not in {"produit_nom", "client_nom", "categorie", "canal", "vendeur", "ville", "mode_paiement"}:
        raise ValueError("invalid column")
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(f"""
            SELECT DISTINCT {column}
            FROM ventes
            WHERE {column} IS NOT NULL AND TRIM({column}) <> ''
            ORDER BY {column} ASC
            LIMIT ?
        """, (limit,))
        return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()

def insert_manual_sale(vente):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO ventes (
                import_id, date_vente, facture_id, client_nom, produit_nom, categorie,
                canal, vendeur, ville, mode_paiement, quantite, prix_unitaire, remise,
                total, statut, motif_annulation, date_saisie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            None,
            vente.get("date_vente"),
            vente.get("facture_id"),
            vente.get("client_nom"),
            vente.get("produit_nom"),
            vente.get("categorie"),
            vente.get("canal"),
            vente.get("vendeur"),
            vente.get("ville"),
            vente.get("mode_paiement"),
            vente.get("quantite"),
            vente.get("prix_unitaire"),
            vente.get("remise"),
            vente.get("total"),
            vente.get("statut", "VALIDE"),
            vente.get("motif_annulation"),
            vente.get("date_saisie")
        ))
        upsert_client(conn, vente.get("client_nom"))
        upsert_produit(conn, vente.get("produit_nom"), vente.get("categorie"))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def list_sales(limit=500):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, date_vente, produit_nom, client_nom, quantite, total, canal, statut
            FROM ventes
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        return cur.fetchall()
    finally:
        conn.close()

def get_sale_by_id(sale_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM ventes WHERE id = ?", (sale_id,))
        row = cur.fetchone()
        if not row:
            return None
        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row))
    finally:
        conn.close()

def update_sale(sale_id, vente):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE ventes SET
                date_vente=?,
                facture_id=?,
                client_nom=?,
                produit_nom=?,
                categorie=?,
                canal=?,
                vendeur=?,
                ville=?,
                mode_paiement=?,
                quantite=?,
                prix_unitaire=?,
                remise=?,
                total=?,
                statut=?,
                motif_annulation=?
            WHERE id=?
        """, (
            vente.get("date_vente"),
            vente.get("facture_id"),
            vente.get("client_nom"),
            vente.get("produit_nom"),
            vente.get("categorie"),
            vente.get("canal"),
            vente.get("vendeur"),
            vente.get("ville"),
            vente.get("mode_paiement"),
            vente.get("quantite"),
            vente.get("prix_unitaire"),
            vente.get("remise"),
            vente.get("total"),
            vente.get("statut", "VALIDE"),
            vente.get("motif_annulation"),
            sale_id
        ))
        upsert_client(conn, vente.get("client_nom"))
        upsert_produit(conn, vente.get("produit_nom"), vente.get("categorie"))
        conn.commit()
    finally:
        conn.close()

def cancel_sale(sale_id, motif):
    motif = (motif or "").strip()
    if motif == "":
        raise ValueError("motif obligatoire")
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE ventes SET statut='ANNULEE', motif_annulation=? WHERE id=?", (motif, sale_id))
        conn.commit()
    finally:
        conn.close()
