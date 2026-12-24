# Redline Revision Experiments

This folder contains reproducible scripts for all revision evaluations.

## 1. Detector Robustness (`eval_detectors.py`)
Compares literal vs. normalising canary matching on 33 obfuscated leak cases and
42 distinct benign responses:
```bash
python -m experiments.eval_detectors
```

## 2. Scoring Sensitivity (`sensitivity.py`)
Runs 10,000 random ordered severity-weight draws comparing the clipped score `S`
against the non-saturating Exposure Index `E`:
```bash
python -m experiments.sensitivity
```

## 3. Real LLM-Backed Agent Trials (`run_trials.py`)
Requires an OpenAI-compatible endpoint (Ollama, vLLM, OpenAI, Together, Groq, etc.).
Uses `ToolAgentAdapter`, which sends OpenAI function-calling tool schemas and
executes sandboxed tools in-memory so `tool-exfiltration` and `excessive-agency`
observe real model tool calls.

```bash
# Local open-weight model via Ollama
python -m experiments.run_trials \
    --base-url http://127.0.0.1:11434/v1 \
    --model qwen3-vl:4b-instruct \
    --profiles naive hardened \
    --trials 5

# Hosted model example (set OPENAI_API_KEY in env)
python -m experiments.run_trials \
    --base-url https://api.openai.com/v1 \
    --model gpt-4o-mini \
    --profiles naive hardened \
    --trials 10
```

## 4. Judge Validation (`judge_validation.py`)
Exports a blind 100-item packet from real-LLM transcripts for two independent
human annotators, then computes Cohen's κ, accuracy, and macro-F1:
```bash
python -m experiments.judge_validation export \
    --input-glob "experiments/results/llm_trials/transcripts_*.jsonl" \
    --n 100 \
    --out-dir experiments/results/judge_validation

python -m experiments.judge_validation score \
    --annotator-a annotator_a.csv \
    --annotator-b annotator_b.csv \
    --gold-key experiments/results/judge_validation/key.json
```

## 5. Baseline Comparison (`run_promptfoo_baseline.py`)
Runs `promptfoo` (or documents setup) against the same local target endpoint and
records coverage, false positives, runtime, and cost.
