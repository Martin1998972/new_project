import os
from flask import Flask, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer
import psycopg2.errors
from db import query

app = Flask(__name__)
signer = URLSafeTimedSerializer(os.getenv("SECRET_KEY", "dev-secret"))
HASH_METHOD = "pbkdf2:sha256:1000"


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


@app.get("/health")
def health():
    return jsonify(status="ok")


if __name__ == "__main__":  # local run without Docker
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
