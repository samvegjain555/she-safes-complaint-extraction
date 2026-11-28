"""Run a sequential local API latency and process-memory benchmark."""

from __future__ import annotations

import argparse
from datetime import date
import json
import math
import os
from pathlib import Path
import time

import psutil
import requests


SAMPLES = [
    "I have had a headache for three days.",
    "My lower back hurts mildly.",
    "I have a cough but no fever.",
    "I do not have nausea.",
    "There are pimples on my face.",
    "My left arm has mild pain.",
    "I feel dizzy and weak.",
    "My mother has a headache, but I have nausea.",
    "I have stomach pain since 3 days and also an extreme fever.",
    "I have chest tightness since yesterday.",
]


def percentile(values: list[float], percentage: int) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(percentage / 100 * len(ordered)) - 1)
    return round(ordered[index], 2)


def find_api_process() -> psutil.Process | None:
    for process in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            command = " ".join(process.info.get("cmdline") or []).casefold()
            if "uvicorn" in command and "app.main:app" in command:
                return process
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--output", default="reports/latency_benchmark_200.json")
    args = parser.parse_args()

    session = requests.Session()
    health = session.get(f"{args.url}/health", timeout=30)
    health.raise_for_status()
    if not health.json().get("model_ready"):
        raise SystemExit("API health check says the models are not ready.")

    api_process = find_api_process()
    initial_rss = api_process.memory_info().rss if api_process else None
    peak_rss = initial_rss
    latencies_ms: list[float] = []
    inference_ms: list[float] = []
    failures: list[dict[str, object]] = []
    total = args.warmup + args.count
    start_all = time.perf_counter()

    for index in range(total):
        description = SAMPLES[index % len(SAMPLES)]
        payload = {
            "complaint_date": date.today().isoformat(),
            "description": description,
        }
        started = time.perf_counter()
        try:
            response = session.post(
                f"{args.url}/api/v1/extract-complaint",
                json=payload,
                timeout=120,
            )
            elapsed = (time.perf_counter() - started) * 1000
            response.raise_for_status()
            result = response.json()
            server_ms = result.get("metadata", {}).get("inference_time_ms")
            if index >= args.warmup:
                latencies_ms.append(elapsed)
                if isinstance(server_ms, (int, float)):
                    inference_ms.append(float(server_ms))
        except Exception as error:  # Include failures in the saved benchmark record.
            failures.append({"request_number": index + 1, "error": str(error)})

        if api_process:
            try:
                peak_rss = max(peak_rss or 0, api_process.memory_info().rss)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                api_process = None

        completed = index + 1
        if completed % 10 == 0 or completed == total:
            print(f"Completed {completed}/{total} requests", flush=True)

    elapsed_all = time.perf_counter() - start_all
    output = {
        "endpoint": f"{args.url}/api/v1/extract-complaint",
        "requests_requested": args.count,
        "warmup_requests": args.warmup,
        "requests_succeeded": len(latencies_ms),
        "requests_failed": len(failures),
        "hardware": {"platform": os.name, "python": os.sys.version.split()[0]},
        "client_latency_ms": {
            "p50": percentile(latencies_ms, 50) if latencies_ms else None,
            "p95": percentile(latencies_ms, 95) if latencies_ms else None,
            "p99": percentile(latencies_ms, 99) if latencies_ms else None,
            "mean": round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else None,
        },
        "model_inference_ms": {
            "p50": percentile(inference_ms, 50) if inference_ms else None,
            "p95": percentile(inference_ms, 95) if inference_ms else None,
            "p99": percentile(inference_ms, 99) if inference_ms else None,
        },
        "process_memory": {
            "api_pid": api_process.pid if api_process else None,
            "initial_rss_mb": round(initial_rss / (1024**2), 2) if initial_rss else None,
            "peak_sampled_rss_mb": round(peak_rss / (1024**2), 2) if peak_rss else None,
            "sampling_note": "RSS sampled after each request; this is a sampled peak, not an OS-level guaranteed peak.",
        },
        "total_elapsed_seconds": round(elapsed_all, 2),
        "failures": failures,
        "limitations": [
            "Local CPU benchmark on this machine; not a production load test.",
            "Requests are sequential and use fictional complaint examples.",
        ],
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))
    print(f"Saved benchmark: {output_path}")


if __name__ == "__main__":
    main()
