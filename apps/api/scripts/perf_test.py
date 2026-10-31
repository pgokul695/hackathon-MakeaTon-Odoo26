"""
Performance benchmark script for Brightloop Subscription Management Platform.
Tests critical endpoints against the database, measures latencies, and asserts p95 < 2.0s.
"""

import math
import sys
import time
import requests

BASE_URL = "http://localhost:8000"

ENDPOINTS = [
    ("GET", "/api/v1/health", "Health Check"),
    ("GET", "/api/v1/invoices/summary", "Invoices Summary"),
    ("GET", "/api/v1/payments/summary", "Payments Summary"),
    ("GET", "/api/v1/dashboard/overview?preset=this_month", "Dashboard Overview"),
    ("GET", "/api/v1/dashboard/revenue-timeseries?preset=this_month", "Revenue Timeseries"),
    ("GET", "/api/v1/dashboard/payments-by-method?preset=this_month", "Payments by Method"),
    ("GET", "/api/v1/dashboard/ageing", "Receivables Ageing"),
    ("GET", "/api/v1/dashboard/plan-mix", "Plan Mix"),
    ("GET", "/api/v1/invoices?limit=20", "List Invoices"),
    ("GET", "/api/v1/payments?limit=20", "List Payments"),
]

def percentile(data: list[float], p: float) -> float:
    if not data:
        return 0.0
    sorted_data = sorted(data)
    idx = math.ceil(p / 100.0 * len(sorted_data)) - 1
    return sorted_data[max(0, min(idx, len(sorted_data) - 1))]

def get_admin_token() -> str:
    res = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"email": "admin@brightloop.software", "password": "BrightloopAdmin@2026!"},
        timeout=10,
    )
    if res.status_code == 200:
        return res.json()["access_token"]
    # fallback
    res2 = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"email": "admin@gokulp.online", "password": "BrightloopAdmin@2026!"},
        timeout=10,
    )
    if res2.status_code == 200:
        return res2.json()["access_token"]
    raise RuntimeError(f"Admin login failed: {res.text}")

def main():
    print("=" * 80)
    print("BRIGHTLOOP PERFORMANCE & LATENCY BENCHMARK (p95 Target < 2.0s)")
    print("=" * 80)

    try:
        token = get_admin_token()
    except Exception as e:
        print(f"Failed to authenticate for benchmark: {e}")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}
    iterations = 10
    all_passed = True

    print(f"{'Endpoint':<35} | {'Reqs':<5} | {'p50 (ms)':<9} | {'p95 (ms)':<9} | {'Max (ms)':<9} | {'Status'}")
    print("-" * 80)

    for method, path, name in ENDPOINTS:
        latencies = []
        status_ok = True

        for _ in range(iterations):
            t0 = time.perf_counter()
            try:
                res = requests.request(
                    method,
                    f"{BASE_URL}{path}",
                    headers=headers,
                    timeout=5,
                )
                t1 = time.perf_counter()
                elapsed_ms = (t1 - t0) * 1000.0
                latencies.append(elapsed_ms)
                if res.status_code >= 400:
                    status_ok = False
            except Exception:
                status_ok = False
                latencies.append(5000.0)

        p50 = percentile(latencies, 50)
        p95 = percentile(latencies, 95)
        max_lat = max(latencies) if latencies else 0.0

        # Target: p95 < 2000ms (2 seconds)
        passed = status_ok and (p95 < 2000.0)
        status_str = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False

        print(f"{name:<35} | {len(latencies):<5} | {p50:<9.1f} | {p95:<9.1f} | {max_lat:<9.1f} | {status_str}")

    print("=" * 80)
    if all_passed:
        print("ALL PERFORMANCE BENCHMARKS PASSED (p95 < 2.0s achieved on all endpoints)")
        sys.exit(0)
    else:
        print("SOME BENCHMARKS FAILED (p95 exceeded 2.0s or errors occurred)")
        sys.exit(1)

if __name__ == "__main__":
    main()
