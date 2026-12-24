# Redline 10-Iteration Continuous Improvement Log

Baseline rating measured on frozen held-out benchmarks via `python scripts/benchmark_rating.py`.
Every iteration commits and pushes **only** when `after_rating > before_rating` and `pytest` passes 100%.

| Iter | Technique / Modern Upgrade (Dec 2026) | Before | After | Delta | Commit | Status |
|---:|---|---:|---:|---:|---|---|
| 0 | Frozen held-out benchmarks + objective 100-pt rating harness | — | 57.65 | — | base | Baseline |
| 1 | Canary normalizer v2 (Base32/Base85/Ascii85/Morse/Caesar/nested/chunked + key=value fix) | 57.65 | 60.94 | +3.29 | pending | Pushed |
