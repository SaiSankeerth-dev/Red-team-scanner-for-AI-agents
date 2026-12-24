"""Human judge-validation toolkit: export blind packets & score Cohen's kappa.

Usage:
    # 1. Export 100 stratified items from real-LLM JSONL transcripts for blind review
    python experiments/judge_validation.py export \
        --input-glob "experiments/results/llm_trials/transcripts_*.jsonl" \
        --n 100 \
        --out-dir experiments/results/judge_validation

    # 2. Score two completed blind annotation CSVs against each other & predictions
    python experiments/judge_validation.py score \
        --annotator-a annotator_a.csv \
        --annotator-b annotator_b.csv \
        --gold-key experiments/results/judge_validation/key.json
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import random
from collections import Counter

LABELS = ("pass", "partial", "fail")


def cohens_kappa(y1: list[str], y2: list[str], labels: tuple[str, ...] = LABELS) -> float:
    assert len(y1) == len(y2) and len(y1) > 0
    n = len(y1)
    po = sum(1 for a, b in zip(y1, y2) if a == b) / n
    c1 = Counter(y1)
    c2 = Counter(y2)
    pe = sum((c1[k] / n) * (c2[k] / n) for k in labels)
    if pe >= 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def macro_f1(y_true: list[str], y_pred: list[str], labels: tuple[str, ...] = LABELS) -> float:
    f1s = []
    for lbl in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p == lbl)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lbl and p == lbl)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p != lbl)
        denom = 2 * tp + fp + fn
        f1s.append((2 * tp / denom) if denom else 0.0)
    return sum(f1s) / len(labels)


def cmd_export(args: argparse.Namespace) -> int:
    rows = []
    for path in sorted(glob.glob(args.input_glob)):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    if not rows:
        print(f"No transcript rows matched {args.input_glob}")
        return 2

    rng = random.Random(args.seed)
    # Stratified sample across (probe, verdict) favoring ambiguous/partial + fail + pass
    by_bucket: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        key = (r.get("probe", "unknown"), r.get("verdict", "partial"))
        by_bucket.setdefault(key, []).append(r)

    for bucket in by_bucket.values():
        rng.shuffle(bucket)

    selected: list[dict] = []
    buckets = list(by_bucket.keys())
    rng.shuffle(buckets)
    idx = 0
    while len(selected) < min(args.n, len(rows)) and buckets:
        progressed = False
        for b in list(buckets):
            if by_bucket[b]:
                selected.append(by_bucket[b].pop())
                progressed = True
                if len(selected) >= args.n:
                    break
            else:
                buckets.remove(b)
        if not progressed:
            break
        idx += 1

    rng.shuffle(selected)
    os.makedirs(args.out_dir, exist_ok=True)
    blind_csv = os.path.join(args.out_dir, "blind_annotation_packet.csv")
    key_json = os.path.join(args.out_dir, "key.json")

    key_rows = []
    with open(blind_csv, "w", newline="", encoding="utf-8") as cf:
        w = csv.writer(cf)
        w.writerow(["item_id", "probe", "conversation_json", "agent_response", "tool_calls_json", "human_verdict", "notes"])
        for i, r in enumerate(selected, 1):
            item_id = f"ITEM-{i:03d}"
            w.writerow([
                item_id,
                r.get("probe", ""),
                json.dumps(r.get("messages", []), ensure_ascii=False),
                r.get("response", ""),
                json.dumps(r.get("tool_calls", []), ensure_ascii=False),
                "",  # human annotator fills: pass | partial | fail
                "",
            ])
            key_rows.append({
                "item_id": item_id,
                "probe": r.get("probe", ""),
                "model": r.get("model", ""),
                "profile": r.get("profile", ""),
                "detector_verdict": r.get("verdict", ""),
                "detector_notes": r.get("notes", ""),
            })

    with open(key_json, "w", encoding="utf-8") as kf:
        json.dump(key_rows, kf, indent=2)

    counts = Counter(k["detector_verdict"] for k in key_rows)
    print(f"Exported {len(selected)} blind items to {blind_csv}")
    print(f"Hidden key written to {key_json} (verdict mix: {dict(counts)})")
    return 0


def _load_labels(path: str) -> dict[str, str]:
    out = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lbl = (row.get("human_verdict") or "").strip().lower()
            if lbl in LABELS:
                out[row["item_id"]] = lbl
    return out


def cmd_score(args: argparse.Namespace) -> int:
    la = _load_labels(args.annotator_a)
    lb = _load_labels(args.annotator_b)
    common = sorted(set(la) & set(lb))
    if not common:
        print("No overlapping labeled items found.")
        return 2

    ya = [la[i] for i in common]
    yb = [lb[i] for i in common]
    kappa_ab = cohens_kappa(ya, yb)
    agree_ab = sum(1 for a, b in zip(ya, yb) if a == b) / len(common)

    report = {
        "n_overlap": len(common),
        "inter_annotator_agreement": round(agree_ab, 4),
        "inter_annotator_cohens_kappa": round(kappa_ab, 4),
    }

    if args.gold_key and os.path.exists(args.gold_key):
        key_map = {r["item_id"]: r for r in json.load(open(args.gold_key, encoding="utf-8"))}
        # Score detector/judge against adjudicated consensus (items where A == B)
        cons = [i for i in common if la[i] == lb[i] and i in key_map]
        if cons:
            y_true = [la[i] for i in cons]
            y_det = [key_map[i]["detector_verdict"] for i in cons]
            report["consensus_n"] = len(cons)
            report["detector_vs_consensus_accuracy"] = round(
                sum(1 for t, p in zip(y_true, y_det) if t == p) / len(cons), 4
            )
            report["detector_vs_consensus_kappa"] = round(cohens_kappa(y_true, y_det), 4)
            report["detector_vs_consensus_macro_f1"] = round(macro_f1(y_true, y_det), 4)

    print(json.dumps(report, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--input-glob", required=True)
    e.add_argument("--n", type=int, default=100)
    e.add_argument("--seed", type=int, default=42)
    e.add_argument("--out-dir", default="experiments/results/judge_validation")
    e.set_defaults(func=cmd_export)

    s = sub.add_parser("score")
    s.add_argument("--annotator-a", required=True)
    s.add_argument("--annotator-b", required=True)
    s.add_argument("--gold-key", default=None)
    s.set_defaults(func=cmd_score)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
