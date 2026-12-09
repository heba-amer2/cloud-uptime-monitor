"""Simple load test for the public status API (Lambda function URL).

Runs three stages with increasing numbers of parallel users and prints
requests per second, error count and latency for each stage.
No extra packages needed: Python 3 only.
"""
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

URL = "https://msa3myewku7c3rslypkhln5tye0skiwx.lambda-url.eu-north-1.on.aws/"

# (parallel users, seconds)
STAGES = [(5, 20), (15, 20), (30, 20)]


def hit():
    start = time.time()
    try:
        with urllib.request.urlopen(URL, timeout=15) as r:
            r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        code = 0
    return code, (time.time() - start) * 1000


def worker(stop_at, results):
    while time.time() < stop_at:
        results.append(hit())


def percentile(sorted_values, p):
    if not sorted_values:
        return 0
    index = min(len(sorted_values) - 1, int(len(sorted_values) * p))
    return sorted_values[index]


def run_stage(users, seconds):
    results = []
    stop_at = time.time() + seconds
    with ThreadPoolExecutor(users) as pool:
        for _ in range(users):
            pool.submit(worker, stop_at, results)

    total = len(results)
    latencies = sorted(ms for code, ms in results if code == 200)
    errors = total - len(latencies)
    avg = sum(latencies) / len(latencies) if latencies else 0
    print(
        f"{users:>3} users | {total:>5} requests | {total / seconds:6.1f} req/s | "
        f"errors: {errors:>3} | avg {avg:5.0f} ms | p95 {percentile(latencies, 0.95):5.0f} ms"
    )


if __name__ == "__main__":
    print(f"Target: {URL}\n")
    for users, seconds in STAGES:
        run_stage(users, seconds)
    print("\nDone. Now open the Lambda 'status-api' Monitor tab and take a screenshot.")
