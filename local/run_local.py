"""Bina Docker ke app chalao.

    python local/run_local.py monolith
    python local/run_local.py microservices

Dono http://localhost:8000 pe chalte hain. Band karne ke liye Ctrl+C.
Pehle:  python local/setup_db.py
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.getenv("PG_BASE", "postgresql://postgres:postgres@localhost:5432")
mode = sys.argv[1] if len(sys.argv) > 1 else ""
procs = []


def start(cwd, script, **env):
    e = dict(os.environ, SECRET_KEY="shared-secret", **env)
    procs.append(subprocess.Popen([sys.executable, script], cwd=os.path.join(ROOT, cwd), env=e))


if mode == "monolith":
    start("monolith", "app.py", DATABASE_URL=f"{BASE}/shop", PORT="8000")
elif mode == "microservices":
    start("microservices/auth", "app.py", DATABASE_URL=f"{BASE}/authdb", PORT="5001")
    start("microservices/products", "app.py", DATABASE_URL=f"{BASE}/productsdb", PORT="5002")
    start("microservices/orders", "app.py", DATABASE_URL=f"{BASE}/ordersdb", PORT="5003",
          PRODUCTS_URL="http://localhost:5002")
    time.sleep(1)
    start("local", "gateway.py", PORT="8000")
else:
    sys.exit("Usage: python local/run_local.py monolith|microservices")

print(f"\n{mode} running -> http://localhost:8000   (Ctrl+C to stop)\n")
try:
    while all(p.poll() is None for p in procs):
        time.sleep(1)
    print("Ek process band ho gaya - upar ka error check karo (Postgres chalu hai? setup_db.py chalaya?)")
except KeyboardInterrupt:
    pass
finally:
    for p in procs:
        p.terminate()
