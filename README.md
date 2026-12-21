# Monolith vs Microservices (Flask + PostgreSQL + Docker + Locust + UI)

Same UI and API in both architectures -> http://localhost:8000

Detailed easy steps: **STEPS.txt**

Quick start (Docker):

    cd monolith && docker compose up --build -d      # or: cd microservices
    # open http://localhost:8000
    cd .. && python tools/run_test.py --arch monolith --users 10 --time 60

Without Docker (needs local PostgreSQL):

    pip install -r local/requirements.txt
    python local/setup_db.py
    python local/run_local.py monolith               # or: microservices

API: POST /register, POST /login, GET /products, GET /products/<id>,
POST /products (token), POST /orders (token), GET /orders (token), GET /health
