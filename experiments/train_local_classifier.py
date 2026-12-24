"""Train and evaluate the local TF-IDF/NB ambiguity classifier on frozen split."""
from __future__ import annotations

import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from experiments.judge_validation import macro_f1
from redline.judge.local_classifier import MODEL_PATH, LocalAmbiguityClassifier


def main() -> int:
    split_path = os.path.join(REPO, "experiments", "benchmarks", "ambiguity_split.json")
    split = json.load(open(split_path, encoding="utf-8"))
    clf = LocalAmbiguityClassifier.fit(split["train"], alpha=0.5)
    clf.save(MODEL_PATH)

    yt = [r["label"] for r in split["test"]]
    yp = [clf.predict(r["text"]) for r in split["test"]]
    acc = sum(1 for a, b in zip(yt, yp) if a == b) / len(yt)
    mf1 = macro_f1(yt, yp)
    print(f"Trained local classifier on {len(split['train'])} items -> saved {MODEL_PATH}")
    print(f"Held-out test ({len(yt)} items): accuracy={acc*100:.1f}%, macro_f1={mf1:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
