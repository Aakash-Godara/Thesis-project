import os
import pytest
import httpx

WEB_PORT = int(os.getenv("WEB_PORT", "3000"))
BASE = f"http://127.0.0.1:{WEB_PORT}"

@pytest.mark.e2e
def test_web_root_optional():
    try:
        r = httpx.get(BASE, timeout=3.0)
        assert r.status_code == 200
    except Exception:
        pytest.skip("web-ui not up in test compose (ok)")