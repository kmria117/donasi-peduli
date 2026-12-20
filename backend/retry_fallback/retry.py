import json, os, time
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "logs" / "retry.log"


def _log(service, attempt, status, error="", fallback=False):
    data = {
        "timestamp": datetime.now().isoformat(),
        "service": service,
        "attempt": attempt,
        "status": status,
        "error": error,
        "fallback_active": fallback
    }

    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as f:
            f.write(json.dumps(data) + "\n")
    except OSError:
        print(json.dumps(data), flush=True)

def with_retry(fn, fallback, service, retries=3, base=0.05, retry_on=(ConnectionError, TimeoutError, OSError)):
    """Percobaan awal + maksimal 3 retry (exponential backoff). Return (hasil, dari_fallback)."""
    for i in range(retries + 1):
        try:
            result = fn(); _log(service, i + 1, "success"); return result, False
        except retry_on as ex:
            _log(service, i + 1, "failed", str(ex))
            if i < retries: time.sleep(base * 2 ** i)
    _log(service, retries + 1, "fallback", fallback=True)
    return fallback(), True
