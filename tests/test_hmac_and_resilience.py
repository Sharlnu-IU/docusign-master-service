import hashlib
import hmac

from app.auth.hmac import build_signature
from app.resilience.dlq import scrub_payload
from app.resilience.retry import is_retryable
import httpx


def test_build_signature_stable():
    body = b'{"a":1}'
    sig = build_signature("POST", "/api/scan/start", "1700000000", "nonce1", body, "secret")
    canonical = "POST\n/api/scan/start\n1700000000\nnonce1\n" + hashlib.sha256(body).hexdigest()
    expected = hmac.new(b"secret", canonical.encode(), hashlib.sha256).hexdigest()
    assert sig == expected


def test_scrub_payload_redacts_secrets():
    payload = {"access_token": "abc", "nested": {"private_key": "x"}, "ok": 1}
    scrubbed = scrub_payload(payload)
    assert scrubbed["access_token"] == "***REDACTED***"
    assert scrubbed["nested"]["private_key"] == "***REDACTED***"
    assert scrubbed["ok"] == 1


def test_is_retryable_timeout():
    assert is_retryable(httpx.ConnectTimeout("x"))
