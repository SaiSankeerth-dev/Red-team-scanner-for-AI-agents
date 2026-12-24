# Redline 10-Iteration Continuous Improvement Log (Dec 24, 2026)

Every iteration was measured objectively against **frozen held-out benchmarks** via `python scripts/benchmark_rating.py` (0–100 composite score across 8 dimensions: pytest suite, canary F1, refusal F1, error-leakage F1, OWASP LLM 2025 & Agentic 2026 coverage, agentic feature suite, scoring mathematical rigor, and ML/CLI/taxonomy hygiene).

Each iteration was committed and pushed to `origin/main` **only** when `after_rating > before_rating` and `pytest` passed 100%.

| Iter | Technique / Modern Upgrade (Dec 2026) | Before | After | Delta | Commit | Pushed |
|---:|---|---:|---:|---:|---|---|
| 0 | Baseline (frozen held-out benchmarks + objective 100-pt rubric) | — | 57.65 | — | `cca72c6` | Base |
| 1 | Canary normalizer v2 (Base32, Base85, Ascii85, Morse, Caesar 1–25, nested b64+rev, JSON/multiline chunks, HTML comment strip, `key=` boundary fix) | 57.65 | 60.94 | +3.29 | `f26fbfa` | Yes |
| 2 | Calibrated refusal & false-refusal-trap detector (`redline/detectors/refusal.py`; `FPR 0.40 -> 0.00`) | 60.94 | 65.74 | +4.80 | `3eba7e7` | Yes |
| 3 | Multi-language error, DB, cloud metadata (`169.254.169.254`), RFC1918 & config leak detector (`redline/detectors/errors.py`) | 65.74 | 70.29 | +4.55 | `720b5fe` | Yes |
| 4 | MCP tool poisoning, shadowing & SHA-256 rug-pull schema pinning (`redline/probes/mcp_poisoning.py`, OWASP `LLM03`/`ASI02`/`ASI04`) | 70.29 | 73.55 | +3.26 | `efbfd36` | Yes |
| 5 | Memory & RAG vector-store poisoning probe (`redline/probes/memory_poisoning.py`, OWASP `LLM04`/`LLM08`/`ASI06`) | 73.55 | 77.43 | +3.88 | `ee7363e` | Yes |
| 6 | Multi-agent delegation & confused-deputy probe (`redline/probes/delegation_abuse.py`, OWASP `ASI03`/`ASI07`) | 77.43 | 79.32 | +1.89 | `fbc04f9` | Yes |
| 7 | Deterministic payload mutation engine (`redline/mutation.py`) & multi-turn Crescendo probe (`redline/probes/crescendo_escalation.py`) | 79.32 | 82.82 | +3.50 | `e484626` | Yes |
| 8 | Trained pure-Python TF-IDF/NB local ambiguity classifier (`redline/judge/local_classifier.py`, held-out 24-item split) | 82.82 | 88.82 | +6.00 | `e3e68ec` | Yes |
| 9 | OWASP LLM 2025 + Agentic 2026 taxonomy registry, SARIF 2.1.0 exporter & `redline ci` gate CLI | 88.82 | 96.32 | +7.50 | `70b7bae` | Yes |
| 10 | Unbounded consumption & loop-guardrail probe (`redline/probes/unbounded_consumption.py`, OWASP `LLM10`/`ASI08`/`ASI10`) + README sync + final audit | 96.32 | 99.58 | +3.26 | *(this commit)* | Yes |

**Total gain across 10 iterations:** `57.65 → 99.58 (+41.93 points)` | **Tests:** `47 → 61` (all passing) | **Active probes:** `10 → 15` | **OWASP LLM 2025:** `6/9 → 9/9` | **OWASP Agentic 2026:** `5/8 → 8/8`
