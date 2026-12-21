import os
from flask import Flask, request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature
from db import query

app = Flask(__name__)
signer = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "dev-secret"))


def current_user():
    h = request.headers.get("Authorization", "")
    if not h.startswith("Bearer "):
        return None
    try:
        return signer.loads(h[7:], max_age=86400)["uid"]
    except BadSignature:
        return None


@app.get("/products")
def list_products():
    term = request.args.get("q", "").strip()
    if term:
        return jsonify(query(
            "SELECT id, name, price, stock FROM products "
            "WHERE strpos(lower(name), lower(%s)) > 0 ORDER BY id",
            (term,)))
    return jsonify(query("SELECT id, name, price, stock FROM products ORDER BY id"))


@app.get("/products/<int:pid>")
def get_product(pid):
    p = query("SELECT id, name, price, stock FROM products WHERE id=%s", (pid,), "one")
    return (jsonify(p), 200) if p else (jsonify(error="not found"), 404)


@app.post("/products")
def add_product():
    if not current_user():
        return jsonify(error="unauthorized"), 401
    d = request.get_json(silent=True) or {}
    if not d.get("name") or d.get("price") is None:
        return jsonify(error="name and price required"), 400
    p = query("INSERT INTO products(name, price, stock) VALUES (%s, %s, %s) RETURNING id",
              (d["name"], d["price"], d.get("stock", 100)), "one")
    return jsonify(id=p["id"]), 201


# internal endpoint: only reachable by other services (not exposed by the gateway)
@app.post("/internal/products/<int:pid>/reduce")
def reduce_stock(pid):
    qty = int((request.get_json(silent=True) or {}).get("quantity", 1))
    p = query("UPDATE products SET stock = stock - %s WHERE id=%s AND stock >= %s RETURNING id, price",
              (qty, pid, qty), "one")
    return (jsonify(p), 200) if p else (jsonify(error="out of stock"), 400)


@app.get("/health")
def health():
    return jsonify(status="ok")


if __name__ == "__main__":  # local run without Docker
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
