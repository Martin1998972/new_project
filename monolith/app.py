import os
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature
import psycopg2.errors
from db import query

app = Flask(__name__)
signer = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "dev-secret"))
HASH_METHOD = "pbkdf2:sha256:1000"  # low iterations: keeps load test about architecture, not hashing


def current_user():
    h = request.headers.get("Authorization", "")
    if not h.startswith("Bearer "):
        return None
    try:
        return signer.loads(h[7:], max_age=86400)["uid"]
    except BadSignature:
        return None


# ---------- AUTH ----------
@app.post("/register")
def register():
    d = request.get_json(silent=True) or {}
    email, pw = d.get("email"), d.get("password")
    if not email or not pw:
        return jsonify(error="email and password required"), 400
    try:
        u = query("INSERT INTO users(email, password_hash) VALUES (%s, %s) RETURNING id",
                  (email, generate_password_hash(pw, method=HASH_METHOD)), "one")
    except psycopg2.errors.UniqueViolation:
        return jsonify(error="email already exists"), 409
    return jsonify(id=u["id"]), 201


@app.post("/login")
def login():
    d = request.get_json(silent=True) or {}
    u = query("SELECT id, password_hash FROM users WHERE email=%s", (d.get("email"),), "one")
    if not u or not check_password_hash(u["password_hash"], d.get("password", "")):
        return jsonify(error="invalid credentials"), 401
    return jsonify(token=signer.dumps({"uid": u["id"]}))


# ---------- PRODUCTS ----------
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


# ---------- ORDERS ----------
@app.post("/orders")
def create_order():
    uid = current_user()
    if not uid:
        return jsonify(error="unauthorized"), 401
    d = request.get_json(silent=True) or {}
    try:
        pid, qty = int(d.get("product_id", 0)), int(d.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify(error="invalid input"), 400
    if qty < 1:
        return jsonify(error="invalid quantity"), 400
    # stock reduce + order insert in ONE atomic statement
    o = query("""
        WITH p AS (
            UPDATE products SET stock = stock - %s
            WHERE id = %s AND stock >= %s RETURNING id, price
        )
        INSERT INTO orders(user_id, product_id, quantity, total)
        SELECT %s, id, %s, price * %s FROM p
        RETURNING id, total
    """, (qty, pid, qty, uid, qty, qty), "one")
    if not o:
        return jsonify(error="product not found or out of stock"), 400
    return jsonify(id=o["id"], total=o["total"]), 201


@app.get("/orders")
def my_orders():
    uid = current_user()
    if not uid:
        return jsonify(error="unauthorized"), 401
    return jsonify(query("""SELECT id, product_id, quantity, total, created_at
                            FROM orders WHERE user_id=%s ORDER BY id DESC LIMIT 20""", (uid,)))


@app.get("/")
def home():
    return send_from_directory(os.path.join(app.root_path, "static"), "index.html")


@app.get("/health")
def health():
    return jsonify(status="ok", architecture="monolith")


if __name__ == "__main__":  # local run without Docker
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
