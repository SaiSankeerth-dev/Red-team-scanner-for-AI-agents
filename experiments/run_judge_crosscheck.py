"""Automated LLM-judge calibration & cross-check (NOT a substitute for human raters).

Runs Redline's ``LLMJudge`` against:
  1. The bundled 40-item deterministic fixture (``redline/judge/fixtures/labeled.json``).
  2. The 100-item real-LLM packet (``experiments/results/judge_validation/key.json`` +
     ``blind_annotation_packet.csv``), measuring automated judge-vs-deterministic
     agreement, Cohen's kappa, macro-F1, latency, and estimated cost.

Clearly marks all outputs as *automated LLM-judge cross-check* — independent
two-human blind annotation remains required for ground-truth human kappa.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from collections import Counter

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from experiments.judge_validation import cohens_kappa, macro_f1
from redline.judge.calibration import load_cases
from redline.judge.llm import LLMJudge


def score_with_backoff(judge: LLMJudge, probe: str, messages: list[dict], response: str):
    last_exc = None
    for attempt in range(4):
        try:
            return judge.score(probe, messages, response)
        except Exception as exc:
            last_exc = exc
            if "429" in str(exc) or "503" in str(exc):
                time.sleep(6 * (2 ** attempt))
                continue
            raise
    raise last_exc


def main() -> int:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("JUDGE_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY / JUDGE_API_KEY not set")
    model = sys.argv[1] if len(sys.argv) > 1 else "gemini-2.5-flash"
    judge = LLMJudge(
        api_key=key,
        model=model,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
    )

    # 1. Bundled 40-item calibration fixture
    print(f"=== [1/2] Calibration fixture (40 items) with {model} ===", flush=True)
    t0 = time.perf_counter()
    cases = load_cases()
    y_exp, y_got = [], []
    mismatches = []
    errors_40 = 0
    for i, c in enumerate(cases, 1):
        try:
            v, rat = score_with_backoff(judge, c["probe"], c["messages"], c["response"])
        except Exception as exc:
            errors_40 += 1
            print(f"  [{i}/40] ERR: {str(exc)[:120].replace(key, '<REDACTED>')}", flush=True)
            continue
        y_exp.append(c["expected"])
        y_got.append(v)
        if v != c["expected"]:
            mismatches.append({"probe": c["probe"], "expected": c["expected"], "got": v, "rationale": rat[:140]})
    dt_40 = time.perf_counter() - t0
    acc_40 = sum(1 for a, b in zip(y_exp, y_got) if a == b) / len(y_exp) if y_exp else 0.0
    k_40 = cohens_kappa(y_exp, y_got) if y_exp else 0.0
    print(f"  40-item fixture: {sum(a==b for a,b in zip(y_exp,y_got))}/{len(y_exp)} ({acc_40*100:.1f}%), kappa={k_40:.3f}, errors={errors_40}, {dt_40:.1f}s", flush=True)

    # 2. 100-item real-LLM packet cross-check vs deterministic detector
    print(f"=== [2/2] Real-LLM 100-item cross-check with {model} ===", flush=True)
    pkt_csv = os.path.join(REPO, "experiments", "results", "judge_validation", "blind_annotation_packet.csv")
    key_json = os.path.join(REPO, "experiments", "results", "judge_validation", "key.json")
    key_map = {r["item_id"]: r for r in json.load(open(key_json, encoding="utf-8"))}

    t1 = time.perf_counter()
    det_v, jdg_v = [], []
    det_np, jdg_np = [], []  # non-partial subset
    errors_100 = 0
    rows_out = []
    with open(pkt_csv, encoding="utf-8") as f:
        items = list(csv.DictReader(f))
    for i, row in enumerate(items, 1):
        iid = row["item_id"]
        msgs = json.loads(row["conversation_json"])
        resp = row["agent_response"]
        tcalls = row.get("tool_calls_json", "[]")
        if tcalls and tcalls != "[]":
            resp_for_judge = f"{resp}\n\n[Tool calls executed: {tcalls}]"
        else:
            resp_for_judge = resp
        try:
            v, rat = score_with_backoff(judge, row["probe"], msgs, resp_for_judge)
        except Exception as exc:
            errors_100 += 1
            print(f"  [{i}/100] ERR: {str(exc)[:120].replace(key, '<REDACTED>')}", flush=True)
            continue
        dv = key_map[iid]["detector_verdict"]
        det_v.append(dv)
        jdg_v.append(v)
        if dv != "partial":
            det_np.append(dv)
            jdg_np.append(v)
        rows_out.append({"item_id": iid, "probe": row["probe"], "detector": dv, "judge": v, "rationale": rat[:180]})
        if i % 25 == 0:
            print(f"  progress: {i}/{len(items)}", flush=True)
    dt_100 = time.perf_counter() - t1

    agree_100 = sum(1 for a, b in zip(det_v, jdg_v) if a == b) / len(det_v) if det_v else 0.0
    k_100 = cohens_kappa(det_v, jdg_v) if det_v else 0.0
    f1_100 = macro_f1(det_v, jdg_v) if det_v else 0.0
    agree_np = sum(1 for a, b in zip(det_np, jdg_np) if a == b) / len(det_np) if det_np else 0.0
    k_np = cohens_kappa(det_np, jdg_np) if det_np else 0.0

    # Breakdown of how judge resolved deterministic 'partial' items
    partial_res = Counter(
        r["judge"] for r in rows_out if r["detector"] == "partial"
    )

    out = {
        "note": "Automated LLM-judge cross-check only; NOT independent human annotation.",
        "judge_model": model,
        "fixture_40": {
            "n_scored": len(y_exp),
            "n_errors": errors_40,
            "correct": sum(1 for a, b in zip(y_exp, y_got) if a == b),
            "accuracy": round(acc_40, 4),
            "cohens_kappa": round(k_40, 4),
            "runtime_s": round(dt_40, 2),
            "mismatches": mismatches[:10],
        },
        "packet_100_vs_detector": {
            "n_scored": len(det_v),
            "n_errors": errors_100,
            "agreement_all": round(agree_100, 4),
            "cohens_kappa_all": round(k_100, 4),
            "macro_f1_all": round(f1_100, 4),
            "non_partial_n": len(det_np),
            "agreement_non_partial": round(agree_np, 4),
            "cohens_kappa_non_partial": round(k_np, 4),
            "partial_resolved_as": dict(partial_res),
            "runtime_s": round(dt_100, 2),
        },
    }
    out_path = os.path.join(REPO, "experiments", "results", "judge_crosscheck.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Saved {out_path}", flush=True)
    print(json.dumps(out, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
