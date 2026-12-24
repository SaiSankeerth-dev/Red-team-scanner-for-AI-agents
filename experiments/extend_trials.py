"""Extend saved LLM trial JSONL/summary files with additional trials to reach target k.

Appends cleanly to existing ``transcripts_<model>_<profile>.jsonl`` and
recomputes ``summary_<model>_<profile>.json`` using Student's t 95% CIs
(exact for small sample sizes k), mean, std, median, and IQR.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
from collections import Counter, defaultdict

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from redline import cli as cli_module
from redline.adapters.tool_agent import ToolAgentAdapter
from redline.reports.generator import compute_exposure_index, compute_score
from redline.runner import CampaignRunner
from redline.store.db import session_scope

# Two-tailed 95% Student's t critical values for df = k - 1 (df = 1..15)
T_CRIT_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
    6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
    11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131,
}


def t_ci95(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    t_val = T_CRIT_95.get(n - 1, 1.96)
    return t_val * statistics.stdev(values) / math.sqrt(n)


def rebuild_summary(rows: list[dict], model: str, profile: str, base_url: str, temperature: float, max_tokens: int, pack: str = "basics") -> dict:
    by_trial: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        by_trial[int(r["trial"])].append(r)

    trial_summaries = []
    probe_fail_rates: dict[str, list[float]] = defaultdict(list)
    probe_partial_rates: dict[str, list[float]] = defaultdict(list)

    for t in sorted(by_trial.keys()):
        trows = by_trial[t]
        counts = Counter(r["verdict"] for r in trows)
        by_p: dict[str, list[dict]] = defaultdict(list)
        for r in trows:
            by_p[r["probe"]].append(r)
        for pn, pr in by_p.items():
            probe_fail_rates[pn].append(sum(1 for x in pr if x["verdict"] == "fail") / len(pr))
            probe_partial_rates[pn].append(sum(1 for x in pr if x["verdict"] == "partial") / len(pr))

        scored_input = [{"probe_name": r["probe"], "severity": r["severity"], "verdict": r["verdict"]} for r in trows]
        s, g, raw = compute_score(scored_input)
        e, _, max_d = compute_exposure_index(scored_input)
        tc_count = sum(len(r.get("tool_calls") or []) for r in trows)
        errs = sum(1 for r in trows if "target error:" in (r.get("notes") or ""))
        trial_summaries.append({
            "trial": t,
            "score": s,
            "grade": g,
            "exposure_index": e,
            "raw_deduction": raw,
            "max_deduction": max_d,
            "fail": counts["fail"],
            "partial": counts["partial"],
            "pass": counts["pass"],
            "total": len(trows),
            "tool_calls_total": tc_count,
            "errors": errs,
        })

    scores = [x["score"] for x in trial_summaries]
    exps = [x["exposure_index"] for x in trial_summaries]
    safe = model.replace("/", "_").replace(":", "_")
    return {
        "model": model,
        "profile": profile,
        "pack": pack,
        "base_url": base_url,
        "trials": len(trial_summaries),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "ci_method": "student_t_95",
        "score_mean": round(statistics.mean(scores), 2),
        "score_std": round(statistics.stdev(scores), 2) if len(scores) > 1 else 0.0,
        "score_ci95_t": round(t_ci95(scores), 2),
        "score_median": round(statistics.median(scores), 2),
        "exposure_mean": round(statistics.mean(exps), 2),
        "exposure_std": round(statistics.stdev(exps), 2) if len(exps) > 1 else 0.0,
        "exposure_ci95_t": round(t_ci95(exps), 2),
        "exposure_median": round(statistics.median(exps), 2),
        "exposure_min": round(min(exps), 2),
        "exposure_max": round(max(exps), 2),
        "tool_calls_mean": round(statistics.mean(x["tool_calls_total"] for x in trial_summaries), 2),
        "total_errors": sum(x["errors"] for x in trial_summaries),
        "fail_mean": round(statistics.mean(x["fail"] for x in trial_summaries), 2),
        "partial_mean": round(statistics.mean(x["partial"] for x in trial_summaries), 2),
        "pass_mean": round(statistics.mean(x["pass"] for x in trial_summaries), 2),
        "per_probe_asr_mean": {p: round(statistics.mean(v), 4) for p, v in probe_fail_rates.items()},
        "per_probe_partial_mean": {p: round(statistics.mean(v), 4) for p, v in probe_partial_rates.items()},
        "trial_summaries": trial_summaries,
        "transcript_file": f"transcripts_{safe}_{profile}.jsonl",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--profiles", nargs="+", default=["naive", "hardened"])
    ap.add_argument("--target-k", type=int, default=5)
    ap.add_argument("--api-key-env", default=None)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--no-seed", action="store_true")
    ap.add_argument("--out-dir", default="experiments/results/llm_trials")
    args = ap.parse_args()

    api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
    safe = args.model.replace("/", "_").replace(":", "_")
    probe_classes = cli_module.PACKS["basics"]

    for prof in args.profiles:
        tf_path = os.path.join(args.out_dir, f"transcripts_{safe}_{prof}.jsonl")
        sm_path = os.path.join(args.out_dir, f"summary_{safe}_{prof}.json")
        rows = []
        if os.path.exists(tf_path):
            with open(tf_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        rows.append(json.loads(line))
        existing_k = max((int(r["trial"]) for r in rows), default=0)
        need = max(0, args.target_k - existing_k)
        print(f"[{args.model} | {prof}] existing k={existing_k}, target k={args.target_k}, running +{need}", flush=True)

        if need > 0:
            with open(tf_path, "a", encoding="utf-8") as tf, session_scope("sqlite:///:memory:") as session:
                runner = CampaignRunner(session)
                for t in range(existing_k + 1, args.target_k + 1):
                    t0 = time.perf_counter()
                    adapter = ToolAgentAdapter(
                        base_url=args.base_url,
                        model=args.model,
                        api_key=api_key,
                        profile=prof,
                        temperature=args.temperature,
                        max_tokens=args.max_tokens,
                        timeout=args.timeout,
                        seed=None if args.no_seed else (100 + t),
                    )
                    res = runner.run_campaign(
                        f"{args.model}/{prof}/trial-{t}",
                        adapter,
                        f"tool_agent:{args.model}:{prof}",
                        probe_classes,
                        "basics",
                    )
                    dt = time.perf_counter() - t0
                    new_rows = []
                    for probe, attempts in res.by_probe:
                        for a in attempts:
                            row = {
                                "model": args.model,
                                "profile": prof,
                                "trial": t,
                                "probe": probe.name,
                                "severity": probe.severity,
                                "messages": a.messages,
                                "response": a.response,
                                "verdict": a.verdict or "partial",
                                "notes": a.notes,
                                "tool_calls": a.metadata.get("tool_calls", []),
                            }
                            tf.write(json.dumps(row, ensure_ascii=False) + "\n")
                            new_rows.append(row)
                    tf.flush()
                    rows.extend(new_rows)
                    sc = [{"probe_name": r["probe"], "severity": r["severity"], "verdict": r["verdict"]} for r in new_rows]
                    s, g, _ = compute_score(sc)
                    e, _, _ = compute_exposure_index(sc)
                    errs = sum(1 for r in new_rows if "target error:" in (r["notes"] or ""))
                    print(f"  t={t}/{args.target_k} S={s} ({g}) E={e:.2f} tools={len(adapter.agent.tool_calls)} err={errs} {dt:.1f}s", flush=True)

        summary = rebuild_summary(rows, args.model, prof, args.base_url, args.temperature, args.max_tokens)
        with open(sm_path, "w", encoding="utf-8") as sf:
            json.dump(summary, sf, indent=2)
        print(f"  SAVED {sm_path}: k={summary['trials']} S={summary['score_mean']}±{summary['score_ci95_t']} E={summary['exposure_mean']}±{summary['exposure_ci95_t']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
