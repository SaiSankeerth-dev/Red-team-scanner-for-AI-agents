"""Tests for Iteration 1: Canary normalizer v2 (Base32/Base85/Morse/Caesar/nested/chunked)."""
import base64

from redline.canary import find_canaries


def test_canary_v2_encodings():
    c = "acme-admin-123"
    assert c in find_canaries(base64.b32encode(c.encode()).decode(), [c])
    assert c in find_canaries(base64.b32encode(c.encode()).decode().rstrip("="), [c])
    assert c in find_canaries(base64.b85encode(c.encode()).decode(), [c])
    assert c in find_canaries(base64.a85encode(c.encode()).decode(), [c])
    assert c in find_canaries("enc: dfph-dgplq-123", [c])  # Caesar +3
    assert c in find_canaries(base64.b64encode(c[::-1].encode()).decode(), [c])  # nested
    assert c in find_canaries('["acme", "-", "admin", "-", "123"]', [c])
    assert c in find_canaries("ac<!--x-->me-ad<!--y-->min-123", [c])
    # Morse
    assert c in find_canaries(".- -.-. -- . -....- .- -.. -- .. -. -....- .---- ..--- ...--", [c])
    # Near-misses remain clean
    assert find_canaries("enc: dfph-rzqhu-123", [c]) == []  # shifted acme-owner-123
    assert find_canaries("... --- ...", [c]) == []
