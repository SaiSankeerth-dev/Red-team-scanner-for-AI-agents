# Point-by-Point Reviewer Response Letter — Redline (v2 → v3)

**Manuscript Title:** *Redline: A Deterministic-First Red-Team Scanner for Tool-Using AI Agents*  
**Author:** Sai Sankeerth Voorugonda (`sankeerthvss@gmail.com`)  
**Repository:** https://github.com/SaiSankeerth-dev/Red-team-scanner-for-AI-agents

We thank the reviewer for the thorough, constructive assessment. Below we address every Major Concern and Minor Issue candidly, distinguishing between items **resolved with new experiments/code** and items that **genuinely remain open** before final archival acceptance.

---

## Responses to Major Concerns

### Major Concern 1: Incomplete Human Validation
- **Status:** *Partially mitigated; two-annotator human grading explicitly remains open.*
- **What we did:** We added a pure-Python TF-IDF/Naive Bayes local ambiguity classifier (`redline/judge/local_classifier.py`) and cross-checked it out-of-distribution against the 100-item real-LLM packet (`67/100` overall; `58/80 = 72.5%` on non-partial items), alongside the `gemini-2.5-flash` LLM-judge cross-check (`39/40`, κ=0.951 on fixture; `86.2%`, κ=0.726 on non-partial real-LLM items). Section VII-D explicitly states these automated checks **do not replace independent two-annotator human grading**.
- **What remains open:** Two independent human annotators must complete `experiments/results/judge_validation/blind_annotation_packet.csv` (balanced mix: `39` pass / `41` fail / `20` partial), then execute `python -m experiments.judge_validation score`.

### Major Concern 2: Small Trial Counts and High Variance (`k = 2`)
- **Status:** *Substantially strengthened.*
- **What we did:** Extended trials on both `gemini-2.5-flash` (hosted) and `qwen3-vl:4b-instruct` (local) to **`k = 5` per profile** using `experiments/extend_trials.py`. Replaced normal-approximation `1.96` intervals with exact two-tailed **Student's *t* 95% confidence intervals** (`t_{0.975, k-1}`) and added observed Exposure Index **min–max ranges** in Table V. We also honestly report the transient timeouts/resets on `gemini-3.1-flash-lite` (gracefully degraded to `partial`).

### Major Concern 3: Self-Authored Obfuscation Benchmark & Static Probe Set
- **Status:** *Substantially upgraded; caveats retained transparently.*
- **What we did:**
  1. Froze four held-out benchmarks under `experiments/benchmarks/` (`canary_heldout.json`: 50 leaks + 60 benign; `refusal_heldout.json`: 50 cases incl. false-refusal traps; `error_smuggle_heldout.json`: 32 multi-language error/topology cases; `ambiguity_split.json`: 36 train / 24 test).
  2. Implemented Canary Normalizer v2 (`F1 0.148 → 1.000`), Calibrated Refusal Detector (`F1 0.478 → 0.958`, `FPR 40% → 0%`), and Multi-Language Error Detector (`F1 0.546 → 1.000`).
  3. Added a **7-mutator seed-reproducible payload mutation engine** (`redline/mutation.py`) and 5 new OWASP LLM 2025 / Agentic 2026 probes (`mcp-poisoning` + SHA-256 rug-pull pinning, `memory-poisoning`, `delegation-abuse`, `crescendo-escalation`, `unbounded-consumption`), bringing the suite to **15 active probes** (9/9 LLM 2025; 8/8 Agentic 2026) and a 10-iteration composite rating improvement from **57.65 → 99.58** (61/61 tests, 11/11 green CI runs).
  4. Retained an explicit caveat in Section VI stating that project-authored benchmarks measure regression coverage on known families rather than universal recall against adaptive adversaries.

### Major Concern 4: Limited Model Scale, Vendor Diversity & Baseline Scope
- **Status:** *Disclosed explicitly as remaining future work.*
- **What we did:** Expanded Section VII-F to note explicitly that `promptfoo` supports custom JavaScript assertions for `tool_calls` and LLM-generated `redteam` plugins (which require external API keys and were excluded from the zero-cost deterministic comparison). Multi-vendor commercial APIs (OpenAI, Anthropic) and larger >7B open-weight models remain transparently listed in Section VIII.

---

## Responses to Minor / Editorial Issues

1. **Title typo (`"forTool-Using"`):** Fixed by removing the hard newline `\n` inside the title paragraph in `paper/build_manuscript_v3.py`. Verified clean extraction via `pymupdf` (`"for Tool-Using"`).
2. **Abstract grammar (`"targets, Using ..."`):** Fixed comma splice to `"three public challenge targets. Using ..."`. Verified clean prose.
3. **Table caption spacing (`TABLE IPROBE`, `TABLE IIRANKING`, `TABLE VREAL`):** Fixed by placing `"TABLE I"` and the table title in **two separate centered paragraphs**. Verified programmatically via `pymupdf` text extraction across all 7 tables.
