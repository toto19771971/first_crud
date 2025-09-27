# =======================================
# ROUTES HTML — PRODUITS (pages Flask)
# =======================================
@app.route("/produits")
def ui_produits():  # Page produits avec pagination
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_produits(), page, per_page=5)
    return render_template("produits.html", items=items, page=page, pages=pages)

@app.route("/produits/add", methods=["POST"])
def ui_produits_add():  # Ajout produit via formulaire
    nom = (request.form.get("nom") or "").strip()
    prix = float(request.form.get("prix") or 0)
    stock = int(request.form.get("stock") or 0)
    res = svc_add_produit(nom, prix, stock)
    flash(res.get("message", "OK"))  # Message utilisateur
    return redirect(url_for("ui_produits"))  # Retour page produits

@app.route("/produits/update/<int:pid>", methods=["POST"])
def ui_produits_update(pid):  # Mise à jour produit
    nom = (request.form.get("nom") or "").strip()
    prix = float(request.form.get("prix") or 0)
    stock = int(request.form.get("stock") or 0)
    res = svc_update_produit(pid, nom, prix, stock)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_produits"))

@app.route("/produits/delete/<int:pid>", methods=["POST"])
def ui_produits_delete(pid):  # Suppression produit
    res = svc_delete_produit(pid)
    flash(res.get("message", "OK"))
    return redirect(url_for("ui_produits"))

# =======================================
# ROUTES API — PRODUITS (pour JS/Ajax)
# =======================================
@app.route("/api/produits")
def api_produits():  # API liste paginée
    page = int(request.args.get("page", 1))
    items, page, pages = paginate(svc_list_produits(), page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

@app.route("/api/produits/<int:pid>")
def api_produits_detail(pid):  # API détail produit
    p = svc_detail_produit(pid)
    if not p:
        return jsonify({"ok": False, "message": "Produit introuvable"}), 404
    return jsonify({"ok": True, "item": p})

@app.route("/api/produits/search")
def api_produits_search():  # API recherche texte
    term = request.args.get("term", "")
    page = int(request.args.get("page", 1))
    items = svc_search_produits(term)
    items, page, pages = paginate(items, page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})

@app.route("/api/produits/filter")
def api_produits_filter():  # API filtre stock
    cat = request.args.get("cat", "")
    page = int(request.args.get("page", 1))
    items = svc_filter_produits(cat)
    items, page, pages = paginate(items, page, per_page=5)
    return jsonify({"items": items, "page": page, "pages": pages})
