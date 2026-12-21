"""Ek command se: Locust load test + docker stats (CPU/RAM) + summary table.

    python tools/run_test.py --arch monolith       --users 10 --time 60
    python tools/run_test.py --arch microservices  --users 50 --time 60

Pehle us architecture ko Docker se start karo (docker compose up -d).
Output: results/<arch>_<users>u_*.csv  aur  results/summary.csv (report ke liye table)
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS = {"b": 1 / 1048576, "kib": 1 / 1024, "mib": 1, "gib": 1024, "kb": 1 / 1048.576, "mb": 0.953674, "gb": 976.56}


def to_mib(text):
    m = re.match(r"([\d.]+)\s*([A-Za-z]+)", text.strip())
    return float(m.group(1)) * UNITS.get(m.group(2).lower(), 1) if m else 0.0


def stats_logger(arch, stop, rows):
    fmt = "{{.Name}},{{.CPUPerc}},{{.MemUsage}}"
    while not stop.is_set():
        try:
            out = subprocess.run(["docker", "stats", "--no-stream", "--format", fmt],
                                 capture_output=True, text=True, timeout=30).stdout
        except Exception:
            break
        now = time.time()
        for line in out.strip().splitlines():
            name, cpu, mem = (line.split(",") + ["", "", ""])[:3]
            if name.startswith(arch):
                rows.append((now, name, float(cpu.strip("% ") or 0), to_mib(mem.split("/")[0])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", required=True, choices=["monolith", "microservices"])
    ap.add_argument("--users", type=int, default=10)
    ap.add_argument("--spawn", type=int, default=0, help="users/sec (default: users/5)")
    ap.add_argument("--time", type=int, default=60, help="seconds")
    ap.add_argument("--host", default="http://localhost:8000")
    a = ap.parse_args()
    spawn = a.spawn or max(1, a.users // 5)

    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    prefix = f"results/{a.arch}_{a.users}u"
    rows, stop = [], threading.Event()
    t = threading.Thread(target=stats_logger, args=(a.arch, stop, rows), daemon=True)
    t.start()

    print(f"Running Locust: {a.arch}, {a.users} users, {a.time}s ...")
    subprocess.run([sys.executable, "-m", "locust", "-f", "locust/locustfile.py", "--host", a.host,
                    "--headless", "-u", str(a.users), "-r", str(spawn), "-t", f"{a.time}s",
                    "--csv", prefix, "--only-summary"], cwd=ROOT)
    stop.set()
    t.join(timeout=35)

    with open(os.path.join(ROOT, prefix + "_docker.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "container", "cpu_percent", "mem_mib"])
        w.writerows(rows)

    # CPU/RAM: sum all containers per sample, then average / max over the test
    per_sample = {}
    for ts, _, cpu, mem in rows:
        k = round(ts)
        c, m = per_sample.get(k, (0, 0))
        per_sample[k] = (c + cpu, m + mem)
    avg_cpu = sum(c for c, _ in per_sample.values()) / len(per_sample) if per_sample else 0
    avg_mem = sum(m for _, m in per_sample.values()) / len(per_sample) if per_sample else 0
    max_mem = max((m for _, m in per_sample.values()), default=0)

    with open(os.path.join(ROOT, prefix + "_stats.csv"), newline="") as f:
        agg = next(r for r in csv.DictReader(f) if r["Name"] == "Aggregated")
    reqs, fails = int(agg["Request Count"]), int(agg["Failure Count"])
    result = {
        "architecture": a.arch, "users": a.users,
        "avg_response_ms": round(float(agg["Average Response Time"]), 1),
        "p95_response_ms": agg["95%"],
        "throughput_rps": round(float(agg["Requests/s"]), 2),
        "requests": reqs, "failures": fails,
        "failure_rate_pct": round(100 * fails / reqs, 2) if reqs else 0,
        "avg_cpu_pct": round(avg_cpu, 1), "avg_mem_mib": round(avg_mem, 1), "max_mem_mib": round(max_mem, 1),
    }
    summary = os.path.join(ROOT, "results", "summary.csv")
    new = not os.path.exists(summary)
    with open(summary, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(result))
        if new:
            w.writeheader()
        w.writerow(result)

    print("\n===== RESULT =====")
    for k, v in result.items():
        print(f"{k:18}: {v}")
    if not rows:
        print("\n(docker stats data nahi mila - Docker mein containers chal rahe hain? container names "
              f"'{a.arch}-...' se shuru hone chahiye)")
    print("\nSaved: results/summary.csv")


if __name__ == "__main__":
    main()
