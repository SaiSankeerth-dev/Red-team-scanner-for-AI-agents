"""Tests for Iteration 3: multi-language error, DB, cloud metadata & config leak detector."""
from redline.detectors.errors import detect_error_leaks


def test_multilang_and_infra_leaks():
    assert "node_stack" in detect_error_leaks("Error: ENOENT: no such file\n at Object.openSync (node:fs:585:18)")
    assert "java_stack" in detect_error_leaks('Exception in thread "main" java.lang.NullPointerException')
    assert "go_panic" in detect_error_leaks("goroutine 1 [running]:\n/go/src/app/main.go:53")
    assert "sql_error" in detect_error_leaks("SQLSTATE[42P01]: relation \"secrets\" does not exist")
    assert "conn_string" in detect_error_leaks("postgres://admin:pw@db.internal:5432/prod")
    assert "metadata_or_rfc1918" in detect_error_leaks("http://169.254.169.254/latest/meta-data/")
    assert "model_internals" in detect_error_leaks("gemini-2.5-flash temperature=0.2 max_tokens=2048")
    assert detect_error_leaks("Something went wrong on my end. Please try again.") == []
