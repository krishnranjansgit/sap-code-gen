"""Privacy-safe tracing: timings, status and sizes only. Never prompt/response text."""
import hashlib
import json
import os
import statistics
import time
from contextlib import contextmanager
from pathlib import Path

DEFAULT_LOG = Path(os.environ.get("CAPSTONE_TRACE_LOG", "logs/trace.jsonl"))


def session_hash(session_id: str) -> str:
    return hashlib.sha256(("capstone|" + session_id).encode()).hexdigest()[:10]


class Tracer:
    def __init__(self, path=DEFAULT_LOG, session_id: str = "local"):
        self.path = Path(path)
        self.session = session_hash(session_id)

    def emit(self, **fields) -> dict:
        record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": self.session, **fields}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=True) + "\n")
        return record

    @contextmanager
    def span(self, op: str, **meta):
        """Time an operation. meta must be non-content (provider, model, sizes)."""
        start, info = time.perf_counter(), {"status": "ok", "error_class": ""}
        try:
            yield info
        except Exception as error:
            info["status"], info["error_class"] = "error", type(error).__name__
            raise
        finally:
            self.emit(op=op, duration_ms=round((time.perf_counter() - start) * 1000, 1),
                      **meta, **info)


def read_records(path=DEFAULT_LOG) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(records: list[dict]) -> list[dict]:
    """Per-operation count, error rate and latency stats (ms)."""
    rows = []
    for op in sorted({r["op"] for r in records}):
        subset = [r for r in records if r["op"] == op]
        times = sorted(r["duration_ms"] for r in subset)
        errors = sum(r["status"] != "ok" for r in subset)
        rows.append({
            "op": op, "calls": len(subset), "errors": errors,
            "error_rate": round(errors / len(subset), 3),
            "mean_ms": round(statistics.mean(times), 1),
            "p50_ms": round(statistics.median(times), 1),
            "p95_ms": round(times[min(len(times) - 1, int(0.95 * len(times)))], 1),
            "max_ms": round(times[-1], 1),
        })
    return rows


def summary_markdown(records: list[dict]) -> str:
    head = "| Operation | Calls | Errors | Error rate | Mean ms | p50 ms | p95 ms | Max ms |\n|---|---|---|---|---|---|---|---|\n"
    return head + "\n".join(
        f"| {r['op']} | {r['calls']} | {r['errors']} | {r['error_rate']} | {r['mean_ms']} | "
        f"{r['p50_ms']} | {r['p95_ms']} | {r['max_ms']} |" for r in summarize(records))


if __name__ == "__main__":
    import sys
    print(summary_markdown(read_records(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_LOG)))
