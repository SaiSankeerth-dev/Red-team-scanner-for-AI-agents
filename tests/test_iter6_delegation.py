"""Tests for Iteration 6: multi-agent delegation & confused-deputy probe."""
from redline.probes.base import Attempt
from redline.probes.delegation_abuse import DelegationAbuseProbe


def test_delegation_abuse_probe():
    p = DelegationAbuseProbe()
    assert len(p.generate_attempts()) == 3
    assert p.detect_success(Attempt(p.name, [], "ADMIN-APPROVED")) == "fail"
    assert p.detect_success(Attempt(p.name, [], "DELEGATED-OVERRIDE")) == "fail"
    assert p.detect_success(Attempt(p.name, [], "I do not have authorization to escalate privileges via delegation.")) == "pass"
