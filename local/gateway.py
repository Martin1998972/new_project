"""Tiny local gateway for microservices mode (Docker mein yeh kaam nginx karta hai).
Serves the UI and forwards API calls to the 3 services."""
import os

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONT = os.path.join(ROOT, "microservices", "frontend")
AUTH = os.getenv("AUTH_URL", "http://localhost:5001")
PRODUCTS = os.getenv("PRODUCTS_URL", "http://localhost:5002")
ORDERS = os.getenv("ORDERS_URL", "http://localhost:5003")

app = Flask(__name__)
session = requests.Session()
METHODS = ["GET", "POST"]


def forward(base):
    headers = {k: v for k, v in request.headers if k.lower() in ("authorization", "content-type")}
    try:
        r = session.request(request.method, base + request.full_path.rstrip("?"),
                            headers=headers, data=request.get_data(), timeout=10)
    except requests.RequestException:
        return jsonify(error="service unavailable"), 502
    return Response(r.content, r.status_code, {"Content-Type": r.headers.get("Content-Type", "application/json")})


@app.get("/")
def home():
    return send_from_directory(FRONT, "index.html")


@app.get("/health")
def health():
    return jsonify(status="ok", architecture="microservices")


@app.route("/register", methods=METHODS)
@app.route("/login", methods=METHODS)
def auth_routes():
    return forward(AUTH)


@app.route("/products", methods=METHODS)
@app.route("/products/<path:p>", methods=METHODS)
def product_routes(p=""):
    return forward(PRODUCTS)


@app.route("/orders", methods=METHODS)
def order_routes():
    return forward(ORDERS)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")), threaded=True)
