"""Local PostgreSQL setup (bina Docker ke run karne ke liye).

Creates 4 databases:  shop (monolith) | authdb, productsdb, ordersdb (microservices)
and loads tables + 100 sample products from the same init.sql files Docker uses.

Usage:
    python local/setup_db.py            # sirf missing databases banata hai
    python local/setup_db.py --reset    # sab drop karke fresh bana deta hai

Postgres ka user/password alag hai to:
    set PG_BASE=postgresql://user:pass@localhost:5432      (Windows CMD)
    export PG_BASE=postgresql://user:pass@localhost:5432   (Mac/Linux)
"""
import os
import re
import sys

import psycopg2

BASE = os.getenv("PG_BASE", "postgresql://postgres:postgres@localhost:5432")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def schemas():
    out = {"shop": read("monolith/init.sql")}
    parts = re.split(r"^\\c\s+(\w+)\s*$", read("microservices/init.sql"), flags=re.M)
    for i in range(1, len(parts), 2):          # parts[0] = CREATE DATABASE lines (we do it ourselves)
        out[parts[i]] = parts[i + 1]
    return out


def main():
    reset = "--reset" in sys.argv
    admin = psycopg2.connect(BASE + "/postgres")
    admin.autocommit = True
    cur = admin.cursor()
    for name, ddl in schemas().items():
        if reset:
            cur.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,))
        if cur.fetchone():
            print(f"[skip] {name} already exists (use --reset for fresh data)")
            continue
        cur.execute(f'CREATE DATABASE "{name}"')
        conn = psycopg2.connect(f"{BASE}/{name}")
        with conn, conn.cursor() as c:
            c.execute(ddl)
        conn.close()
        print(f"[ok]   {name} created")
    admin.close()
    print("Database ready.")


if __name__ == "__main__":
    try:
        main()
    except psycopg2.OperationalError as e:
        sys.exit(f"\nPostgres se connect nahi hua:\n{e}\n"
                 "Postgres chalu hai? User/password sahi hai? (PG_BASE set karke dekho)")
