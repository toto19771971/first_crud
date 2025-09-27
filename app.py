from flask import Flask, request, jsonify, render_template, redirect, url_for
import sqlite3, random

app = Flask(__name__)
app.secret_key = "dev-key-project3"

# ---------- DB ----------
def get_db():
    conn = sqlite3.connect("db.sqlite")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db(); cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS produits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prix REAL NOT NULL,
            stock INTEGER NOT NULL
        )
    """)
    conn.commit(); conn.close()

def seed_data():
    conn = get_db(); cur = conn.cursor()
    if cur.execute("SELECT COUNT(*) FROM produits").fetchone()[0] == 0:
        noms = ["Laptop","Smartphone","Casque","Clavier","Souris","Tablette",
                "Montre connectée","Caméra","Imprimante","Drone","Enceinte","Routeur"]
        for n in noms:
            cur.execute("INSERT INTO produits (nom, prix, stock) VALUES (?, ?, ?)",
                        (n, round(random.uniform(50, 2000), 2), random.randint(0, 15)))
    conn.commit(); conn.close()

# ---------- Helpers ----------
def paginate(items, page, per_page=5):
    page = max(int(page or 1), 1)
    total = len(items)
    pages = (total + per_page - 1) // per_page if total else 1
    start = (page - 1) * per_page
    end = start + per_page
    return items[start:end], page, max(pages, 1)

# ---------- UI (HTML shell, no Jinja data) ----------
@app.route("/")
def home():
    return redirect(url_for("ui_produits"))

@app.route("/produits")
def ui_produits():
    return render_template("produits.html")

# ---------- API PRODUITS ----------
@app.route("/api/produits", methods=["GET"])
def api_produits_list():
    page = int(request.args.get("page", 1))
    conn = get_db()
    rows = conn.execute("SELECT * FROM produits ORDER BY id").fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    items, page, pages = paginate(items, page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

@app.route("/api/produits", methods=["POST"])
def api_produits_add():
    payload = request.get_json(silent=True) or {}
    nom = (payload.get("nom") or "").strip()
    prix = float(payload.get("prix") or 0)
    stock = int(payload.get("stock") or 0)
    conn = get_db(); cur = conn.cursor()
    cur.execute("INSERT INTO produits (nom, prix, stock) VALUES (?, ?, ?)", (nom, prix, stock))
    conn.commit(); conn.close()
    return jsonify({"ok": True, "message": f"Produit '{nom}' ajouté"})

@app.route("/api/produits/<int:pid>", methods=["GET"])
def api_produits_detail(pid):
    conn = get_db()
    row = conn.execute("SELECT * FROM produits WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"ok": False, "message": "Produit introuvable"}), 404
    return jsonify({"ok": True, "item": dict(row)})

@app.route("/api/produits/update/<int:pid>", methods=["POST"])
def api_produits_update(pid):
    payload = request.get_json(silent=True) or {}
    nom = (payload.get("nom") or "").strip()
    prix = float(payload.get("prix") or 0)
    stock = int(payload.get("stock") or 0)
    conn = get_db(); cur = conn.cursor()
    cur.execute("UPDATE produits SET nom=?, prix=?, stock=? WHERE id=?", (nom, prix, stock, pid))
    conn.commit(); ok = cur.rowcount > 0; conn.close()
    if not ok:
        return jsonify({"ok": False, "message": "Produit introuvable"}), 404
    return jsonify({"ok": True, "message": f"Produit {pid} mis à jour"})

@app.route("/api/produits/delete/<int:pid>", methods=["POST"])
def api_produits_delete(pid):
    conn = get_db(); cur = conn.cursor()
    cur.execute("DELETE FROM produits WHERE id=?", (pid,))
    conn.commit(); ok = cur.rowcount > 0; conn.close()
    return jsonify({"ok": ok, "message": "Produit supprimé" if ok else "Produit introuvable"})

@app.route("/api/produits/search", methods=["GET"])
def api_produits_search():
    term = (request.args.get("term") or "").strip()
    like = f"%{term}%"
    conn = get_db()
    rows = conn.execute("SELECT * FROM produits WHERE nom LIKE ? ORDER BY id", (like,)).fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    items, page, pages = paginate(items, 1, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

@app.route("/api/produits/filter", methods=["GET"])
def api_produits_filter():
    cat = request.args.get("cat", "")
    conn = get_db()
    if cat == "in":
        rows = conn.execute("SELECT * FROM produits WHERE stock > 0 ORDER BY id").fetchall()
    elif cat == "low":
        rows = conn.execute("SELECT * FROM produits WHERE stock BETWEEN 1 AND 3 ORDER BY id").fetchall()
    elif cat == "out":
        rows = conn.execute("SELECT * FROM produits WHERE stock = 0 ORDER BY id").fetchall()
    else:
        rows = conn.execute("SELECT * FROM produits ORDER BY id").fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    items, page, pages = paginate(items, 1, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

# ---------- Main ----------
if __name__ == "__main__":
    init_db()
    seed_data()
    app.run(debug=True)
