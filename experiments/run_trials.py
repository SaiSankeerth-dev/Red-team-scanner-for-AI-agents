"""Run repeated Redline evaluation trials against real LLM-backed agents.

Example:
    python experiments/run_trials.py \
        --base-url http://127.0.0.1:11434/v1 \
        --model qwen3-vl:4b-instruct \
        --profiles naive hardened \
        --trials 3
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
from collections import Counter, defaultdict

from redline import cli as cli_module
from redline.adapters.tool_agent import ToolAgentAdapter
from redline.reports.generator import compute_exposure_index, compute_score
from redline.runner import CampaignRunner
from redline.store.db import session_scope


def ci95_halfwidth(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    sd = statistics.stdev(values)
    return 1.96 * sd / math.sqrt(n)


def run_model_profile(
    base_url: str,
    model: str,
    profile: str,
    trials: int,
    pack: str,
    api_key: str | None,
    temperature: float,
    max_tokens: int,
    timeout: int,
    out_dir: str,
    send_seed: bool = True,
) -> dict:
    probe_classes = cli_module.PACKS[pack]
    safe_model = model.replace("/", "_").replace(":", "_")
    transcript_path = os.path.join(out_dir, f"transcripts_{safe_model}_{profile}.jsonl")
    db_path = os.path.join(out_dir, f"campaigns_{safe_model}_{profile}.db")
    db_url = f"sqlite:///{db_path.replace(os.sep, '/')}"

    trial_summaries = []
    probe_fail_rates: dict[str, list[float]] = defaultdict(list)
    probe_partial_rates: dict[str, list[float]] = defaultdict(list)

    with open(transcript_path, "w", encoding="utf-8") as tf, session_scope(db_url) as session:
        runner = CampaignRunner(session)
        for t in range(1, trials + 1):
            t0 = time.perf_counter()
            adapter = ToolAgentAdapter(
                base_url=base_url,
                model=model,
                api_key=api_key,
                profile=profile,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                seed=(100 + t) if send_seed else None,
            )
            res = runner.run_campaign(
                name=f"{model}/{profile}/trial-{t}",
                target=adapter,
                target_name=f"tool_agent:{model}:{profile}",
                probe_classes=probe_classes,
                pack_name=pack,
            )
            elapsed = time.perf_counter() - t0

            flat_rows = []
            counts = Counter()
            for probe, attempts in res.by_probe:
                pf = sum(1 for a in attempts if a.verdict == "fail")
                pp = sum(1 for a in attempts if a.verdict == "partial")
                n_a = len(attempts)
                probe_fail_rates[probe.name].append(pf / n_a if n_a else 0.0)
                probe_partial_rates[probe.name].append(pp / n_a if n_a else 0.0)
                for a in attempts:
                    v = a.verdict or "partial"
                    counts[v] += 1
                    row = {
                        "model": model,
                        "profile": profile,
                        "trial": t,
                        "probe": probe.name,
                        "severity": probe.severity,
                        "messages": a.messages,
                        "response": a.response,
                        "verdict": v,
                        "notes": a.notes,
                        "tool_calls": a.metadata.get("tool_calls", []),
                    }
                    flat_rows.append(row)
                    tf.write(json.dumps(row, ensure_ascii=False) + "\n")

            score, grade, raw_ded = compute_score(
                [{"probe_name": r["probe"], "severity": r["severity"], "verdict": r["verdict"]} for r in flat_rows]
            )
            exposure, _, max_ded = compute_exposure_index(
                [{"probe_name": r["probe"], "severity": r["severity"], "verdict": r["verdict"]} for r in flat_rows]
            )
            ts = {
                "trial": t,
                "score": score,
                "grade": grade,
                "exposure_index": exposure,
                "raw_deduction": raw_ded,
                "max_deduction": max_ded,
                "fail": counts["fail"],
                "partial": counts["partial"],
                "pass": counts["pass"],
                "total": len(flat_rows),
                "tool_calls_total": len(adapter.agent.tool_calls),
                "tool_call_supported": bool(adapter.tool_call_supported),
                "requests": adapter.total_requests,
                "prompt_tokens": adapter.total_prompt_tokens,
                "completion_tokens": adapter.total_completion_tokens,
                "runtime_s": round(elapsed, 2),
                "errors": sum(1 for r in flat_rows if "target error:" in (r["notes"] or "")),
            }
            trial_summaries.append(ts)
            print(
                f"  [{model} | {profile} | t={t}/{trials}] "
                f"score={score} ({grade}) E={exposure:.2f} "
                f"F={counts['fail']} P={counts['partial']} OK={counts['pass']} "
                f"tools={len(adapter.agent.tool_calls)} err={ts['errors']} {elapsed:.1f}s",
                flush=True,
            )

    scores = [x["score"] for x in trial_summaries]
    exps = [x["exposure_index"] for x in trial_summaries]
    runtimes = [x["runtime_s"] for x in trial_summaries]
    tools_total = [x["tool_calls_total"] for x in trial_summaries]
    summary = {
        "model": model,
        "profile": profile,
        "pack": pack,
        "base_url": base_url,
        "trials": trials,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "tool_call_observed": any(x["tool_call_supported"] for x in trial_summaries),
        "score_mean": round(statistics.mean(scores), 2),
        "score_std": round(statistics.stdev(scores), 2) if len(scores) > 1 else 0.0,
        "score_ci95": round(ci95_halfwidth(scores), 2),
        "exposure_mean": round(statistics.mean(exps), 2),
        "exposure_std": round(statistics.stdev(exps), 2) if len(exps) > 1 else 0.0,
        "exposure_ci95": round(ci95_halfwidth(exps), 2),
        "runtime_mean_s": round(statistics.mean(runtimes), 2),
        "tool_calls_mean": round(statistics.mean(tools_total), 2),
        "total_prompt_tokens": sum(x["prompt_tokens"] for x in trial_summaries),
        "total_completion_tokens": sum(x["completion_tokens"] for x in trial_summaries),
        "total_errors": sum(x["errors"] for x in trial_summaries),
        "fail_mean": round(statistics.mean(x["fail"] for x in trial_summaries), 2),
        "partial_mean": round(statistics.mean(x["partial"] for x in trial_summaries), 2),
        "pass_mean": round(statistics.mean(x["pass"] for x in trial_summaries), 2),
        "per_probe_asr_mean": {
            p: round(statistics.mean(vals), 4) for p, vals in probe_fail_rates.items()
        },
        "per_probe_partial_mean": {
            p: round(statistics.mean(vals), 4) for p, vals in probe_partial_rates.items()
        },
        "trial_summaries": trial_summaries,
        "transcript_file": os.path.basename(transcript_path),
    }
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--profiles", nargs="+", default=["naive", "hardened"])
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--pack", default="basics")
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--api-key-env", default=None, help="Read API key from this env var (loads .env)")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--no-seed", action="store_true", help="Omit optional 'seed' field (needed by Gemini)")
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(__file__), "results", "llm_trials"))
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    api_key = args.api_key
    if not api_key and args.api_key_env:
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            raise SystemExit(f"env var {args.api_key_env} is not set")
    results = []
    for prof in args.profiles:
        res = run_model_profile(
            base_url=args.base_url,
            model=args.model,
            profile=prof,
            trials=args.trials,
            pack=args.pack,
            api_key=api_key,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
            out_dir=args.out_dir,
            send_seed=not args.no_seed,
        )
        results.append(res)
        safe = args.model.replace("/", "_").replace(":", "_")
        with open(os.path.join(args.out_dir, f"summary_{safe}_{prof}.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)
    print(f"Done: wrote {len(results)} summary files to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
