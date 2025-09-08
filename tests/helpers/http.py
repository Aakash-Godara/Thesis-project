import time
import httpx

def wait_for_http(url: str, timeout_sec: int = 60) -> None:
    start = time.time()
    last = None
    while time.time() - start < timeout_sec:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code == 200:
                return
            last = f"status={r.status_code}"
        except Exception as e:
            last = str(e)
        time.sleep(1)
    raise TimeoutError(f"Service at {url} not ready, last={last}")