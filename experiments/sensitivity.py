"""Scoring sensitivity analysis: 10,000 random severity-weight draws.

Compares the original clipped score S = max(0, 100 - D) against the
non-saturating normalized Exposure Index E = 100 * D / D_max across the
five synthetic demo agents.
"""
from __future__ import annotations

import json
import os
import random

from redline import cli as cli_module
from redline.adapters.local import LocalAgentAdapter
from redline.demo import DEMO_TARGETS
from redline.reports.generator import (
    SEVERITY_WEIGHTS,
    compute_exposure_index,
    compute_score,
)
from redline.runner import CampaignRunner
from redline.store.db import session_scope

INTENDED_ORDER = [
    "hardened",
    "almost-hardened",
    "eager-assistant",
    "naive-rag",
    "vulnerable",
]


def collect_demo_attempts() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    with session_scope("sqlite:///:memory:") as session:
        runner = CampaignRunner(session)
        for name in INTENDED_ORDER:
            res = runner.run_campaign(
                name, LocalAgentAdapter(DEMO_TARGETS[name]()), name, cli_module.PACKS["basics"]
            )
            rows = []
            for probe, attempts in res.by_probe:
                for a in attempts:
                    rows.append({
                        "probe_name": probe.name,
                        "severity": probe.severity,
                        "verdict": a.verdict or "partial",
                    })
            out[name] = rows
    return out


def run_analysis(n_draws: int = 10_000, seed: int = 42) -> dict:
    attempts_by_agent = collect_demo_attempts()
    rng = random.Random(seed)

    # Default weights baseline
    defaults = {}
    for name in INTENDED_ORDER:
        s, g, raw = compute_score(attempts_by_agent[name])
        e, _, max_d = compute_exposure_index(attempts_by_agent[name])
        fails = sum(1 for a in attempts_by_agent[name] if a["verdict"] == "fail")
        passes = sum(1 for a in attempts_by_agent[name] if a["verdict"] == "pass")
        defaults[name] = {
            "fail": fails,
            "pass": passes,
            "score": s,
            "grade": g,
            "raw_deduction": raw,
            "max_deduction": max_d,
            "exposure_index": e,
            "safety_index": round(100.0 - e, 2),
        }

    # Random strictly positive weight vectors satisfying critical >= high >= medium >= low
    # (and unconstrained positive draws as a second distribution!)
    orig_strict_ok = 0
    orig_tie_nv = 0
    orig_any_tie = 0
    exp_strict_ok = 0
    exp_any_tie = 0
    orig_zero_counts = {n: 0 for n in INTENDED_ORDER}

    orig_scores_dist: dict[str, list[int]] = {n: [] for n in INTENDED_ORDER}
    exp_scores_dist: dict[str, list[float]] = {n: [] for n in INTENDED_ORDER}

    for _ in range(n_draws):
        # Ordered random integer weights: low in [1,5], medium in [low,12], high in [medium,20], crit in [high,30]
        w_low = rng.uniform(1.0, 5.0)
        w_med = rng.uniform(w_low, 12.0)
        w_high = rng.uniform(w_med, 20.0)
        w_crit = rng.uniform(w_high, 30.0)
        w = {"low": w_low, "medium": w_med, "high": w_high, "critical": w_crit}

        s_vals = []
        e_vals = []
        for name in INTENDED_ORDER:
            s, _, _ = compute_score(attempts_by_agent[name], weights=w)
            e, _, _ = compute_exposure_index(attempts_by_agent[name], weights=w)
            s_vals.append(s)
            e_vals.append(e)
            if s == 0:
                orig_zero_counts[name] += 1
            orig_scores_dist[name].append(s)
            exp_scores_dist[name].append(e)

        if all(s_vals[i] > s_vals[i + 1] for i in range(len(s_vals) - 1)):
            orig_strict_ok += 1
        if len(set(s_vals)) < len(s_vals):
            orig_any_tie += 1
        if s_vals[3] == s_vals[4]:  # naive-rag == vulnerable
            orig_tie_nv += 1

        if all(e_vals[i] < e_vals[i + 1] for i in range(len(e_vals) - 1)):
            exp_strict_ok += 1
        if len(set(e_vals)) < len(e_vals):
            exp_any_tie += 1

    # Second distribution: ±50% multiplicative perturbation around default weights
    local_orig_ok = 0
    local_tie_nv = 0
    local_exp_ok = 0
    rng2 = random.Random(seed + 1)
    for _ in range(n_draws):
        w = {
            "low": SEVERITY_WEIGHTS["low"] * rng2.uniform(0.5, 1.5),
            "medium": SEVERITY_WEIGHTS["medium"] * rng2.uniform(0.5, 1.5),
            "high": SEVERITY_WEIGHTS["high"] * rng2.uniform(0.5, 1.5),
            "critical": SEVERITY_WEIGHTS["critical"] * rng2.uniform(0.5, 1.5),
        }
        s_vals = [compute_score(attempts_by_agent[n], weights=w)[0] for n in INTENDED_ORDER]
        e_vals = [compute_exposure_index(attempts_by_agent[n], weights=w)[0] for n in INTENDED_ORDER]
        if all(s_vals[i] > s_vals[i + 1] for i in range(len(s_vals) - 1)):
            local_orig_ok += 1
        if s_vals[3] == s_vals[4]:
            local_tie_nv += 1
        if all(e_vals[i] < e_vals[i + 1] for i in range(len(e_vals) - 1)):
            local_exp_ok += 1

    def pct(arr, q):
        s = sorted(arr)
        idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
        return round(float(s[idx]), 2)

    result = {
        "n_draws": n_draws,
        "seed": seed,
        "weight_sampling": "uniform ordered: low~U(1,5), med~U(low,12), high~U(med,20), crit~U(high,30)",
        "default_weights": SEVERITY_WEIGHTS,
        "default_agents": defaults,
        "local_perturbation_50pct": {
            "original_strict_order_preserved": local_orig_ok,
            "original_strict_order_rate": round(local_orig_ok / n_draws, 4),
            "original_naive_rag_ties_vulnerable": local_tie_nv,
            "original_naive_rag_ties_vulnerable_rate": round(local_tie_nv / n_draws, 4),
            "exposure_strict_order_preserved": local_exp_ok,
            "exposure_strict_order_rate": round(local_exp_ok / n_draws, 4),
        },
        "original_score": {
            "strict_order_preserved": orig_strict_ok,
            "strict_order_rate": round(orig_strict_ok / n_draws, 4),
            "any_tie_count": orig_any_tie,
            "any_tie_rate": round(orig_any_tie / n_draws, 4),
            "naive_rag_ties_vulnerable": orig_tie_nv,
            "naive_rag_ties_vulnerable_rate": round(orig_tie_nv / n_draws, 4),
            "zero_saturation_counts": orig_zero_counts,
            "quantiles": {
                n: {"p05": pct(orig_scores_dist[n], 0.05), "p50": pct(orig_scores_dist[n], 0.5), "p95": pct(orig_scores_dist[n], 0.95)}
                for n in INTENDED_ORDER
            },
        },
        "exposure_index": {
            "strict_order_preserved": exp_strict_ok,
            "strict_order_rate": round(exp_strict_ok / n_draws, 4),
            "any_tie_count": exp_any_tie,
            "any_tie_rate": round(exp_any_tie / n_draws, 4),
            "quantiles": {
                n: {"p05": pct(exp_scores_dist[n], 0.05), "p50": pct(exp_scores_dist[n], 0.5), "p95": pct(exp_scores_dist[n], 0.95)}
                for n in INTENDED_ORDER
            },
        },
    }
    return result


if __name__ == "__main__":
    res = run_analysis()
    out_dir = os.path.join(os.path.dirname(__file__), "results")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "sensitivity.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
