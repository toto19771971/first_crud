# ================================
# IMPORTS
# ================================
from app import svc_add_produit
from flask import Flask, request, render_template, redirect, url_for, flash, jsonify, send_file
import sqlite3, io, csv, random

# ================================
# CONFIG FLASK
# ================================
app = Flask(__name__)
app.secret_key = "dev-key-project3"

# ================================
# BASE.PY (Connexion DB SQLite + Init + Seed)
# ================================
def get_db():
    conn = sqlite3.connect("db.sqlite")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Produits
    cur.execute("""
        CREATE TABLE IF NOT EXISTS produits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prix REAL NOT NULL,
            stock INTEGER NOT NULL
        )
    """)
    # Clients
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            email TEXT NOT NULL
        )
    """)
    # Commandes
    cur.execute("""
        CREATE TABLE IF NOT EXISTS commandes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            total REAL NOT NULL,
            ref TEXT NOT NULL,
            FOREIGN KEY(client_id) REFERENCES clients(id)
        )
    """)
    # Table pivot commandes-produits
    cur.execute("""
        CREATE TABLE IF NOT EXISTS commande_produits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            commande_id INTEGER,
            produit_id INTEGER,
            quantite INTEGER,
            FOREIGN KEY (commande_id) REFERENCES commandes(id),
            FOREIGN KEY (produit_id) REFERENCES produits(id)
        )
    """)

    conn.commit()
    conn.close()

def seed_data():
    conn = get_db()
    cur = conn.cursor()

    # Produits
    if cur.execute("SELECT COUNT(*) FROM produits").fetchone()[0] == 0:
        noms = ["Laptop", "Smartphone", "Casque", "Clavier", "Souris", "Tablette",
                "Montre connectée", "Camera", "Imprimante", "Drone", "Enceinte", "Routeur"]
        for n in noms:
            cur.execute("INSERT INTO produits (nom, prix, stock) VALUES (?, ?, ?)",
                        (n, round(random.uniform(50, 2000), 2), random.randint(0, 15)))

    # Clients
    if cur.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0:
        noms = ["Alice", "Bob", "Charlie", "Diana", "Ethan", "Fiona",
                "George", "Hannah", "Ian", "Julia", "Kevin", "Laura"]
        for n in noms:
            cur.execute("INSERT INTO clients (nom, email) VALUES (?, ?)", (n, f"{n.lower()}@example.com"))

    # Commandes + pivot
    if cur.execute("SELECT COUNT(*) FROM commandes").fetchone()[0] == 0:
        for i in range(1, 13):
            client_id = random.randint(1, 12)
            total = round(random.uniform(100, 5000), 2)
            ref = f"CMD{i:03d}"
            cur.execute("INSERT INTO commandes (client_id, total, ref) VALUES (?, ?, ?)",
                        (client_id, total, ref))
            commande_id = cur.lastrowid
            for _ in range(random.randint(2, 3)):
                produit_id = random.randint(1, 12)
                quantite = random.randint(1, 5)
                cur.execute("INSERT INTO commande_produits (commande_id, produit_id, quantite) VALUES (?, ?, ?)",
                            (commande_id, produit_id, quantite))

    conn.commit()
    conn.close()

# ================================
# ROUTE — HOME
# ================================
@app.route("/")
def home():
    return redirect(url_for("ui_produits"))

# ================================
# HELPERS GÉNÉRIQUES
# ================================
def paginate(items, page, per_page=5):
    page = max(int(page or 1), 1)
    total = len(items)
    pages = (total + per_page - 1) // per_page if total else 1
    start = (page - 1) * per_page
    end = start + per_page
    return items[start:end], page, max(pages, 1)





# =====================================================
# MODULE PRODUITS — BLOC 1 : AJOUT
# =====================================================

@app.route("produits/add", methods=["POST"])
def ui_produits_add():
    nom = (request.form.get("nom", "").strip())
    prix = float(request.form.get("prix", 0))
    stock = int(request.form.get("stock", 0))
    res = svc_add_produit(nom, prix, stock)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_produits"))


def svc_add_produit(nom, prix, stock):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO produits (nom, prix, stock) VALUES (?,  ?, ?)", (nom, prix, stock))
    conn.commit()
    conn.close()
    return {"ok": True, "message": f"produit '{nom}' ajouté"}


# =====================================================
# MODULE PRODUITS — BLOC 2 : RECHERCHE
# =====================================================
@app.route("api/produits/search")
def api_produits_search():
    term = request.args.get("term", "")
    items = svc_search_produits(term)
    items, page, pages = paginate(items, 1, per_pages=5)
    return jsonify({"items":items,  "page": page, "pages": pages})

def svc_search_produits(term):
    conn = get_db()
    like  =f"%{term}%"
    rows = conn.execute("SELECT * FROM produits WHERE nom LIKE ?", (like,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
 



    # =====================================================
# MODULE PRODUITS — BLOC 3 : FILTRE
# =====================================================

@app.route("/api/produits/filter")
def api_produits_filter():
    cat = request.args.get("cat", "")
    items = svc_filter_produits(cat)
    items, page, pages = paginate(items, 1, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})
                    
def svc_filter_produits(cat):
    conn =get_db()
    if cat == "in":
        rows = conn.execute("SELECT * FROM produits WHERE stock > 0").fetchall()
    elif cat == "low":
        rows = conn.execute("SELECT * FROM produits WHERE stock BETWEEN 1 AND 3").fetchall()
    elif cat == "out":
        rows = conn.execute("SELECT * FROM produits WHERE stock = 0").fetchall()
    else:
        rows = conn.execute("SELECT * FROM produits").fetchall()
    conn.close()
    return [dict(r) for r in rows]



# =====================================================
# MODULE PRODUITS — BLOC 4 : DÉTAIL (VOIR)
# =====================================================
@app.route("/api/produits/<int:pid>")
def api_produits_detail(pid):
    p = svc_detail_produit(pid)
    if not p:
        return jsonify({"ok": False, "message": "Produit introuvable"}), 404
    return jsonify({"ok": True, "item": p})

def svc_detail_produit(pid):
    conn = get_db()
    row  = conn.execute("SELECT * FROM produits WHERE id=?", (pid,)).fetchone()
    conn.close()
    return dict(row) if row else None



# =====================================================
# MODULE PRODUITS — BLOC 5 : SUPPRESSION
# =====================================================

@app.route("/produits/delete/<int:pid>", methods=["POST"])
def ui_produits_delete(pid):
    res = svc_delete_produit(pid)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_produits"))

def svc_delete_produit(pid):
    conn  = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM produits WHERE id=?", (pid,))
    conn.commit()
    ok  = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Produit supprimé" if ok else "Produit introuvable"} 



# =====================================================
# MODULE PRODUITS — BLOC 6 : LISTE + PAGINATION
# =====================================================
@app.route("/produits")
def ui_produits():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_produits(), page, per_page=5)
    return render_template("produits.html", items=items, page=page, pages=pages)

@app.route("/api/produits")
def api_produits():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_produits(), page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_list_produits():
    conn  = get_db()
    rows = conn.execute("SELECT * FROM produits ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

