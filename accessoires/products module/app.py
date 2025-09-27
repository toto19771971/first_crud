# ================================
# IMPORTS
# ================================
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
@app.route("/produits/add", methods=["POST"])
def ui_produits_add():
    nom = (request.form.get("nom") or "").strip()
    prix = float(request.form.get("prix") or 0)
    stock = int(request.form.get("stock") or 0)
    res = svc_add_produit(nom, prix, stock)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_produits"))

def svc_add_produit(nom, prix, stock):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO produits (nom, prix, stock) VALUES (?, ?, ?)", (nom, prix, stock))
    conn.commit()
    conn.close()
    return {"ok": True, "message": f"Produit '{nom}' ajouté"}


# =====================================================
# MODULE PRODUITS — BLOC 2 : RECHERCHE
# =====================================================
@app.route("/api/produits/search")
def api_produits_search():
    term = request.args.get("term", "")
    items = svc_search_produits(term)
    items, page, pages = paginate(items, 1, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_search_produits(term):
    conn = get_db()
    like = f"%{term}%"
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
    conn = get_db()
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
    row = conn.execute("SELECT * FROM produits WHERE id=?", (pid,)).fetchone()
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
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM produits WHERE id=?", (pid,))
    conn.commit()
    ok = cur.rowcount > 0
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
    conn = get_db()
    rows = conn.execute("SELECT * FROM produits ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

# =====================================================
# Module — Clients
# =====================================================
@app.route("/clients")
def ui_clients():
    return render_template("clients.html")

@app.route("/api/clients")
def api_clients_list():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_clients(), page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_list_clients():
    conn = get_db()
    rows = conn.execute("SELECT * FROM clients ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.route("/api/clients", methods=["POST"])
def api_clients_add():
    payload = request.get_json(silent=True) or {}
    nom = (payload.get("nom") or "").strip()
    email = (payload.get("email") or "").strip()
    res = svc_add_client(nom, email)
    return jsonify(res), (201 if res.get("ok") else 400)

def svc_add_client(nom, email):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO clients (nom, email) VALUES (?, ?)", (nom, email))
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return {"ok": True, "id": cid, "message": f"Client '{nom}' ajouté"}

@app.route("/api/clients/search")
def api_clients_search():
    term = request.args.get("term", "")
    page = int(request.args.get("page", 1))
    items = svc_search_clients(term)
    items, page, pages = paginate(items, page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_search_clients(term):
    conn = get_db()
    like = f"%{term}%"
    rows = conn.execute("SELECT * FROM clients WHERE nom LIKE ? OR email LIKE ?", (like, like)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.route("/api/clients/<int:cid>")
def api_clients_detail(cid):
    c = svc_detail_client(cid)
    if not c:
        return jsonify({"ok": False, "message": "Client introuvable"}), 404
    return jsonify({"ok": True, "item": c})

def svc_detail_client(cid):
    conn = get_db()
    row = conn.execute("SELECT * FROM clients WHERE id=?", (cid,)).fetchone()
    conn.close()
    return dict(row) if row else None

@app.route("/api/clients/update/<int:cid>", methods=["POST"])
def api_clients_update(cid):
    payload = request.get_json(silent=True) or {}
    nom = (payload.get("nom") or "").strip()
    email = (payload.get("email") or "").strip()
    res = svc_update_client(cid, nom, email)
    return jsonify(res), (200 if res.get("ok") else 404)

def svc_update_client(cid, nom, email):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE clients SET nom=?, email=? WHERE id=?", (nom, email, cid))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Client mis à jour" if ok else "Client introuvable"}

@app.route("/api/clients/delete/<int:cid>", methods=["POST"])
def api_clients_delete(cid):
    res = svc_delete_client(cid)
    return jsonify(res), (200 if res.get("ok") else 404)

def svc_delete_client(cid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM clients WHERE id=?", (cid,))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Client supprimé" if ok else "Client introuvable"}

# =====================================================
# Module — Commandes
# =====================================================
@app.route("/commandes/add", methods=["POST"])
def ui_commandes_add():
    client_id = int(request.form.get("client_id") or 0)
    total = float(request.form.get("total") or 0)
    ref = (request.form.get("ref") or "").strip()
    res = svc_add_commande(client_id, total, ref)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_commandes"))

def svc_add_commande(client_id: int, total: float, ref: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO commandes (client_id, total, ref) VALUES (?, ?, ?)", (client_id, total, ref))
    conn.commit()
    oid = cur.lastrowid
    conn.close()
    return {"ok": True, "id": oid, "message": f"Commande '{ref}' ajoutée"}

@app.route("/api/commandes/search")
def api_commandes_search():
    term = request.args.get("term", "")
    page = int(request.args.get("page", 1))
    items = svc_search_commandes(term)
    items, page, pages = paginate(items, page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_search_commandes(term: str):
    conn = get_db()
    like = f"%{term}%"
    rows = conn.execute("""
        SELECT commandes.*, clients.nom as client_nom
        FROM commandes
        LEFT JOIN clients ON commandes.client_id = clients.id
        WHERE commandes.ref LIKE ? OR clients.nom LIKE ?
    """, (like, like)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.route("/api/commandes/<int:oid>")
def api_commandes_detail(oid):
    o = svc_detail_commande(oid)
    if not o:
        return jsonify({"ok": False, "message": "Commande introuvable"}), 404
    return jsonify({"ok": True, "item": o})

def svc_detail_commande(oid: int):
    conn = get_db()
    row = conn.execute("""
        SELECT commandes.*, clients.nom as client
        FROM commandes
        LEFT JOIN clients ON commandes.client_id = clients.id
        WHERE commandes.id=?
    """, (oid,)).fetchone()
    if not row:
        conn.close()
        return None
    o = dict(row)
    produits = conn.execute("""
        SELECT p.nom, cp.quantite, p.prix
        FROM commande_produits cp
        JOIN produits p ON cp.produit_id = p.id
        WHERE cp.commande_id=?
    """, (oid,)).fetchall()
    o["produits"] = [dict(p) for p in produits]
    conn.close()
    return o

@app.route("/commandes/update/<int:oid>", methods=["POST"])
def ui_commandes_update(oid):
    client_id = int(request.form.get("client_id") or 0)
    total = float(request.form.get("total") or 0)
    ref = (request.form.get("ref") or "").strip()
    res = svc_update_commande(oid, client_id, total, ref)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_commandes"))

def svc_update_commande(oid: int, client_id: int, total: float, ref: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE commandes SET client_id=?, total=?, ref=? WHERE id=?", (client_id, total, ref, oid))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Commande mise à jour" if ok else "Commande introuvable"}

@app.route("/commandes/delete/<int:oid>", methods=["POST"])
def ui_commandes_delete(oid):
    res = svc_delete_commande(oid)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_commandes"))

def svc_delete_commande(oid: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM commandes WHERE id=?", (oid,))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Commande supprimée" if ok else "Commande introuvable"}

@app.route("/api/commandes/link", methods=["POST"])
def api_commandes_link():
    payload = request.get_json(silent=True) or {}
    oid = int(payload.get("order_id") or 0)
    cid = int(payload.get("client_id") or 0)
    res = svc_link_order_client(oid, cid)
    return jsonify(res), (200 if res.get("ok") else 400)

def svc_link_order_client(oid: int, cid: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE commandes SET client_id=? WHERE id=?", (cid, oid))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return {"ok": ok, "message": "Commande liée au client" if ok else "Commande introuvable"}

@app.route("/commandes")
def ui_commandes():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_commandes(), page, per_page=5)
    clients = svc_list_clients()
    produits = svc_list_produits()
    return render_template("commandes.html", items=items, page=page, pages=pages, clients=clients, produits=produits)

@app.route("/api/commandes")
def api_commandes():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_commandes(), page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_list_commandes():
    conn = get_db()
    rows = conn.execute("""
        SELECT commandes.*, clients.nom as client
        FROM commandes
        LEFT JOIN clients ON commandes.client_id = clients.id
        ORDER BY commandes.id
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ================================
# ROUTES — DASHBOARD (HTML + API + EXPORT)
# ================================
@app.route("/dashboard")
def ui_dashboard():
    return render_template("dashboard.html")

# --- Stats ---
@app.route("/api/dashboard/stats")
def api_dashboard_stats():
    return jsonify(svc_dashboard_stats())

def svc_dashboard_stats():
    conn = get_db()
    cur = conn.cursor()
    nb_produits = cur.execute("SELECT COUNT(*) FROM produits").fetchone()[0]
    nb_clients = cur.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
    nb_commandes = cur.execute("SELECT COUNT(*) FROM commandes").fetchone()[0]
    ca_total = cur.execute("SELECT IFNULL(SUM(total),0) FROM commandes").fetchone()[0]
    conn.close()
    return {
        "nb_produits": nb_produits,
        "nb_clients": nb_clients,
        "nb_commandes": nb_commandes,
        "ca_total": ca_total
    }

# --- Charts ---
@app.route("/api/dashboard/charts")
def api_dashboard_charts():
    return jsonify(svc_dashboard_series())

def svc_dashboard_series():
    conn = get_db()
    cur = conn.cursor()

    # Ventes par mois (12 mois)
    months = []
    sales = []
    for m in range(1, 13):
        months.append(f"{m:02d}")
        row = cur.execute("SELECT IFNULL(SUM(total),0) FROM commandes WHERE strftime('%m', id) = ?", (f"{m:02d}",)).fetchone()
        sales.append(row[0])

    # Top produits
    rows = cur.execute("""
        SELECT p.nom, SUM(cp.quantite * p.prix) as ca
        FROM commande_produits cp
        JOIN produits p ON cp.produit_id = p.id
        GROUP BY p.id
        ORDER BY ca DESC
        LIMIT 5
    """).fetchall()
    top_products = [{"label": r["nom"], "value": r["ca"]} for r in rows]

    conn.close()
    return {"months": months, "sales": sales, "top_products": top_products}

# --- Table commandes ---
@app.route("/api/dashboard")
def api_dashboard_table():
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_dashboard_table(), page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

def svc_dashboard_table():
    conn = get_db()
    rows = conn.execute("""
        SELECT c.id, c.ref, cl.nom as client, c.total
        FROM commandes c
        JOIN clients cl ON c.client_id = cl.id
        ORDER BY c.id DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --- Summary ---
@app.route("/api/dashboard/summary")
def api_dashboard_summary():
    return jsonify({"ok": True, "summary": svc_dashboard_summary()})

def svc_dashboard_summary():
    conn = get_db()
    cur = conn.cursor()
    row = cur.execute("SELECT IFNULL(SUM(total),0), COUNT(*) FROM commandes").fetchone()
    conn.close()
    ca, n = row
    return f"{n} commandes enregistrées, CA total {ca}."

# --- Export CSV ---
@app.route("/dashboard/export")
def dashboard_export():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["OrderID", "Ref", "Client", "Total"])
    for r in svc_dashboard_table():
        writer.writerow([r["id"], r["ref"], r["client"], r["total"]])
    mem = io.BytesIO()
    mem.write(output.getvalue().encode("utf-8"))
    mem.seek(0)
    return send_file(mem, as_attachment=True, download_name="dashboard_report.csv", mimetype="text/csv")

# ================================
if __name__ == "__main__":
    init_db()
    seed_data()
    app.run(debug=True)
