import os, time
import psycopg2
from psycopg2.pool import ThreadedConnectionPool
from psycopg2.extras import RealDictCursor

DSN = os.environ["DATABASE_URL"]


def _make_pool():
    for _ in range(30):
        try:
            return ThreadedConnectionPool(1, 10, DSN)
        except psycopg2.OperationalError:
            time.sleep(1)
    raise RuntimeError("Database not reachable")


pool = _make_pool()


def query(sql, params=(), fetch="all"):
    """fetch: 'all' | 'one' | None. Commits automatically."""
    conn = pool.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            if fetch == "all":
                res = cur.fetchall()
            elif fetch == "one":
                res = cur.fetchone()
            else:
                res = None
        conn.commit()
        return res
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)
