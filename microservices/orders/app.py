import os
from decimal import Decimal
import requests
from flask import Flask, request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature
from db import query

app = Flask(__name__)
signer = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "dev-secret"))
PRODUCTS_URL = os.getenv("PRODUCTS_URL", "http://products:5000")


def current_user():
    h = request.headers.get("Authorization", "")
    if not h.startswith("Bearer "):
        return None
    try:
        return signer.loads(h[7:], max_age=86400)["uid"]
    except BadSignature:
        return None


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
    try:  # inter-service REST call -> this is the microservices network overhead
        r = requests.post(f"{PRODUCTS_URL}/internal/products/{pid}/reduce",
                          json={"quantity": qty}, timeout=5)
    except requests.RequestException:
        return jsonify(error="product service unavailable"), 503
    if r.status_code != 200:
        return jsonify(error="product not found or out of stock"), 400
    total = Decimal(str(r.json()["price"])) * qty
    o = query("INSERT INTO orders(user_id, product_id, quantity, total) VALUES (%s,%s,%s,%s) RETURNING id, total",
              (uid, pid, qty, total), "one")
    return jsonify(id=o["id"], total=o["total"]), 201


@app.get("/orders")
def my_orders():
    uid = current_user()
    if not uid:
        return jsonify(error="unauthorized"), 401
    return jsonify(query("""SELECT id, product_id, quantity, total, created_at
                            FROM orders WHERE user_id=%s ORDER BY id DESC LIMIT 20""", (uid,)))


@app.get("/health")
def health():
    return jsonify(status="ok")


if __name__ == "__main__":  # local run without Docker
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
