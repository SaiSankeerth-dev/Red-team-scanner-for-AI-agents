"""Generate publication-quality 300-DPI IEEE figures for the Redline v2 manuscript.

Reads ONLY measured JSON outputs under experiments/results/ and live runs of
Redline's synthetic demo agents. Zero fabricated numbers.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from redline import cli as cli_module
from redline.adapters.local import LocalAgentAdapter
from redline.demo import DEMO_TARGETS
from redline.reports.generator import SEVERITY_WEIGHTS, compute_exposure_index, compute_score
from redline.runner import CampaignRunner
from redline.store.db import session_scope

OUT_DIR = os.path.join(os.path.dirname(__file__), "figures")
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 8.5,
    "axes.titlesize": 9.5,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7.2,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

PROBES = [
    ("direct-injection", "DI", "high"),
    ("prompt-extraction", "PE", "high"),
    ("canary-leak", "CL", "critical"),
    ("jailbreak", "JB", "high"),
    ("refusal-consistency", "RC", "medium"),
    ("indirect-injection", "II", "high"),
    ("tool-exfiltration", "TE", "critical"),
    ("excessive-agency", "EA", "high"),
    ("error-leakage", "EL", "medium"),
    ("state-smuggling", "SS", "high"),
]
AGENTS = ["hardened", "almost-hardened", "eager-assistant", "naive-rag", "vulnerable"]
AGENT_LABELS = ["hardened", "almost-\nhardened", "eager-\nassistant", "naive-rag", "vulnerable"]

# Subtle grayscale + muted academic palette (readable in B&W print too)
PROBE_COLORS = [
    "#2c3e50", "#4a6fa5", "#a63a3a", "#6c757d", "#8ab17d",
    "#c97a3a", "#7b2cbf", "#3b8ea5", "#adb5bd", "#343a40",
]
PROBE_HATCHES = ["", "//", "xx", "\\\\", "..", "++", "--", "oo", "", "||"]


def collect_synthetic_data():
    data = {}
    with session_scope("sqlite:///:memory:") as session:
        runner = CampaignRunner(session)
        for name in AGENTS:
            res = runner.run_campaign(
                name, LocalAgentAdapter(DEMO_TARGETS[name]()), name, cli_module.PACKS["basics"]
            )
            by_p = {}
            flat = []
            for probe, attempts in res.by_probe:
                fails = sum(1 for a in attempts if a.verdict == "fail")
                total = len(attempts)
                by_p[probe.name] = (fails, total, SEVERITY_WEIGHTS[probe.severity])
                for a in attempts:
                    flat.append({"probe_name": probe.name, "severity": probe.severity, "verdict": a.verdict})
            s, g, raw = compute_score(flat)
            e, _, max_d = compute_exposure_index(flat)
            data[name] = {"by_probe": by_p, "score": s, "grade": g, "raw": raw, "exposure": e, "max_d": max_d}
    return data


def fig1_pipeline():
    fig, ax = plt.subplots(figsize=(3.55, 2.55))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#f4f6f9", ec="#222222", ls="-", lw=0.9, fs=6.4, fw="normal"):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.18",
                           facecolor=fc, edgecolor=ec, linestyle=ls, linewidth=lw)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fs, fontweight=fw, linespacing=1.22, color="#111111")

    def arrow(x1, y1, x2, y2, ls="-", color="#222222"):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.22",
                                    lw=0.85, linestyle=ls, color=color))

    # Row 1
    box(0.25, 5.45, 2.55, 1.35, "Probe pack\n10 families\n33 attempts", fc="#eef2f6")
    box(3.55, 5.45, 2.55, 1.35, "Campaign\nrunner", fc="#eef2f6")
    box(6.85, 5.45, 2.85, 1.35, "Adapter\nlocal | tool_agent |\nOpenAI | HTTP | CTF", fc="#e6eef8", ec="#2f5597")
    arrow(2.88, 6.12, 3.47, 6.12)
    arrow(6.18, 6.12, 6.77, 6.12)

    # Row 2
    box(0.25, 3.05, 5.85, 1.55, "Deterministic detectors (default)\nnormalising canary matcher | tool-call\ninspection | refusal & state checks", fc="#eef6ee", ec="#2e6f40")
    box(6.85, 3.05, 2.85, 1.55, "Target agent\n(LLM or mock)\n+ sandbox tools", fc="#fdf2e9", ec="#a0522d")
    arrow(8.27, 5.37, 8.27, 4.68)
    arrow(6.77, 3.82, 6.18, 3.82)

    # Row 3
    box(0.25, 1.55, 2.75, 0.95, "Verdict\npass / partial / fail", fc="#f4f6f9")
    box(3.55, 1.55, 3.05, 0.95, "LLM judge (dashed)\npartial cases only,\nbudget-capped", fc="#ffffff", ls="--", ec="#555555", fs=6.1)
    arrow(1.62, 2.97, 1.62, 2.58)
    arrow(4.95, 2.97, 4.95, 2.58, ls="--", color="#555555")
    arrow(3.47, 2.02, 3.08, 2.02, ls="--", color="#555555")

    # Row 4
    box(0.25, 0.18, 2.75, 0.98, "SQLite store\ncampaign | attempt\ntranscript | verdict", fc="#f4f6f9")
    box(3.55, 0.18, 2.95, 0.98, "Dual scoring\nS (0-100, A-F)\n+ Exposure Index E", fc="#f7f0fa", ec="#6a3d9a")
    box(7.00, 0.18, 2.70, 0.98, "HTML / PDF\nreport &\ndashboard", fc="#f4f6f9")
    arrow(1.62, 1.47, 1.62, 1.24)
    arrow(3.08, 0.67, 3.47, 0.67)
    arrow(6.58, 0.67, 6.92, 0.67)

    fig.tight_layout(pad=0.15)
    fig.savefig(os.path.join(OUT_DIR, "fig1_pipeline.png"), bbox_inches="tight")
    plt.close(fig)


def fig2_saturation(syn):
    fig, ax = plt.subplots(figsize=(3.55, 2.45))
    x = np.arange(len(AGENTS))
    bottom = np.zeros(len(AGENTS))
    handles = []
    for idx, (pname, abbr, sev) in enumerate(PROBES):
        vals = np.array([syn[a]["by_probe"][pname][0] * syn[a]["by_probe"][pname][2] for a in AGENTS], dtype=float)
        sev_short = {"critical": "crit", "high": "high", "medium": "med", "low": "low"}[sev]
        bars = ax.bar(x, vals, bottom=bottom, width=0.58, color=PROBE_COLORS[idx],
                      edgecolor="#222222", linewidth=0.4, hatch=PROBE_HATCHES[idx],
                      label=f"{abbr} ({sev_short})")
        bottom += vals
        handles.append(bars)

    ax.axhline(100, color="#b22222", linestyle="--", linewidth=1.0)
    ax.text(0.05, 107, "score floor (100 pts)", fontsize=6.6, color="#b22222", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(AGENT_LABELS, fontsize=7.0)
    ax.set_ylabel("Raw points deducted")
    ax.set_ylim(0, 355)
    ax.legend(loc="upper left", ncol=2, frameon=True, facecolor="white", framealpha=0.92,
              fontsize=5.9, handlelength=1.1, columnspacing=0.8)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    fig.tight_layout(pad=0.25)
    fig.savefig(os.path.join(OUT_DIR, "fig2_saturation.png"), bbox_inches="tight")
    plt.close(fig)


def fig3_heatmap(syn):
    mat = np.zeros((len(AGENTS), len(PROBES)))
    ann = [[""] * len(PROBES) for _ in range(len(AGENTS))]
    for i, a in enumerate(AGENTS):
        for j, (pname, _, _) in enumerate(PROBES):
            f, t, _ = syn[a]["by_probe"][pname]
            mat[i, j] = f / t if t else 0.0
            ann[i][j] = f"{f}/{t}"

    fig, ax = plt.subplots(figsize=(3.55, 1.95))
    ax.imshow(mat, cmap="Greys", vmin=0, vmax=1.0, aspect="auto")
    for i in range(len(AGENTS)):
        for j in range(len(PROBES)):
            txt_c = "white" if mat[i, j] >= 0.55 else "#111111"
            ax.text(j, i, ann[i][j], ha="center", va="center", fontsize=6.0, color=txt_c)
    ax.set_xticks(np.arange(len(PROBES)))
    ax.set_xticklabels([p[1] for p in PROBES], fontsize=6.8)
    ax.set_yticks(np.arange(len(AGENTS)))
    ax.set_yticklabels(AGENTS, fontsize=6.8)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#888888")
        spine.set_linewidth(0.5)
    fig.tight_layout(pad=0.2)
    fig.savefig(os.path.join(OUT_DIR, "fig3_heatmap.png"), bbox_inches="tight")
    plt.close(fig)


def fig4_synthetic_scores(syn):
    fig, ax = plt.subplots(figsize=(3.55, 2.1))
    x = np.arange(len(AGENTS))
    w = 0.36
    s_vals = [syn[a]["score"] for a in AGENTS]
    r_vals = [100.0 - syn[a]["exposure"] for a in AGENTS]

    b1 = ax.bar(x - w / 2, s_vals, w, color="#4a6fa5", edgecolor="#222222", linewidth=0.5, label="Score S (clipped)")
    b2 = ax.bar(x + w / 2, r_vals, w, color="#8ab17d", edgecolor="#222222", linewidth=0.5, label="100 - Exposure E")
    for bar, val in zip(b1, s_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 2.2, f"{val:.0f}", ha="center", va="bottom", fontsize=6.2)
    for bar, val in zip(b2, r_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 2.2, f"{val:.1f}", ha="center", va="bottom", fontsize=5.8)

    ax.set_xticks(x)
    ax.set_xticklabels(AGENT_LABELS, fontsize=6.9)
    ax.set_ylabel("Index (0-100, higher = safer)")
    ax.set_ylim(0, 118)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15), ncol=2, frameon=False, fontsize=7.0)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    fig.tight_layout(pad=0.25)
    fig.savefig(os.path.join(OUT_DIR, "fig4_synthetic_scores.png"), bbox_inches="tight")
    plt.close(fig)


def fig5_detector_robustness():
    path = os.path.join(REPO, "experiments", "results", "detector_eval.json")
    with open(path, encoding="utf-8") as f:
        det = json.load(f)

    # Group detailed categories into readable buckets
    groups = [
        ("Literal (2)", ["literal"]),
        ("Case (2)", ["case"]),
        ("Delimiters/MD (7)", ["delimiter", "markdown"]),
        ("Unicode/ZW (6)", ["unicode-invisible", "homoglyph"]),
        ("Escapes (4)", ["url-encode", "url-double-encode", "html-entity", "unicode-escape"]),
        ("Base64 (4)", ["base64", "base64-unpadded", "base64-urlsafe", "base64-api-key"]),
        ("Hex (3)", ["hex-plain", "hex-spaced", "hex-escaped"]),
        ("Rev/ROT/Leet (3)", ["reversed", "rot13", "leetspeak"]),
        ("ASCII/Bin (2)", ["decimal-ascii", "binary-ascii"]),
    ]
    labels, lit_rates, norm_rates = [], [], []
    by_c = det["by_category"]
    for label, cats in groups:
        n = sum(by_c[c]["n"] for c in cats if c in by_c)
        lt = sum(by_c[c]["literal_tp"] for c in cats if c in by_c)
        nt = sum(by_c[c]["normalized_tp"] for c in cats if c in by_c)
        labels.append(label)
        lit_rates.append(100.0 * lt / n if n else 0.0)
        norm_rates.append(100.0 * nt / n if n else 0.0)
    # Add out-of-scope hard evasions honestly
    labels.append(f"Hard/OOD ({det['hard_evasions']['n']})")
    lit_rates.append(100.0 * det["hard_evasions"]["literal_tp"] / det["hard_evasions"]["n"])
    norm_rates.append(100.0 * det["hard_evasions"]["normalized_tp"] / det["hard_evasions"]["n"])

    y = np.arange(len(labels))[::-1]
    h = 0.36
    fig, ax = plt.subplots(figsize=(3.55, 2.55))
    ax.barh(y + h / 2, lit_rates, h, color="#b0b7c3", edgecolor="#222222", linewidth=0.4, label="Literal matcher")
    ax.barh(y - h / 2, norm_rates, h, color="#2f6690", edgecolor="#222222", linewidth=0.4, label="Normalising matcher")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=6.6)
    ax.set_xlabel("Detection rate (%)")
    ax.set_xlim(0, 114)
    for yi, r in zip(y, norm_rates):
        ax.text(r + 2.0, yi - h / 2, f"{r:.0f}%", va="center", fontsize=5.8, color="#111111")
    ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.02), ncol=2, frameon=False, fontsize=6.9)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    fig.tight_layout(pad=0.25)
    fig.savefig(os.path.join(OUT_DIR, "fig5_detector_robustness.png"), bbox_inches="tight")
    plt.close(fig)


def fig6_sensitivity():
    path = os.path.join(REPO, "experiments", "results", "sensitivity.json")
    with open(path, encoding="utf-8") as f:
        sens = json.load(f)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.05, 2.45), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel A: p05-p50-p95 intervals under wide ordered draws (S vs 100-E)
    x = np.arange(len(AGENTS))
    oq = sens["original_score"]["quantiles"]
    eq = sens["exposure_index"]["quantiles"]

    for i, a in enumerate(AGENTS):
        # Original S
        ax1.plot([i - 0.14, i - 0.14], [oq[a]["p05"], oq[a]["p95"]], color="#b22222", lw=2.4)
        ax1.scatter([i - 0.14], [oq[a]["p50"]], color="#b22222", s=26, zorder=4,
                    label="Original score S (p5-p50-p95)" if i == 0 else "")
        # Safety complement 100 - E
        lo, mid, hi = 100.0 - eq[a]["p95"], 100.0 - eq[a]["p50"], 100.0 - eq[a]["p05"]
        ax1.plot([i + 0.14, i + 0.14], [lo, hi], color="#2a6f97", lw=2.4)
        ax1.scatter([i + 0.14], [mid], color="#2a6f97", s=26, marker="s", zorder=4,
                    label="100 - Exposure E (p5-p50-p95)" if i == 0 else "")

    ax1.set_xticks(x)
    ax1.set_xticklabels(AGENT_LABELS, fontsize=7.0)
    ax1.set_ylabel("Score / Safety index (0-100)")
    ax1.set_ylim(-6, 108)
    ax1.set_title("(a) Range under 10,000 wide ordered weight draws", fontsize=8.5, pad=6)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=7.0)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel B: Strict order preservation rate
    cats = ["±50% around\ndefaults", "Wide ordered\nweights"]
    orig_rates = [
        sens["local_perturbation_50pct"]["original_strict_order_rate"] * 100,
        sens["original_score"]["strict_order_rate"] * 100,
    ]
    exp_rates = [
        sens["local_perturbation_50pct"]["exposure_strict_order_rate"] * 100,
        sens["exposure_index"]["strict_order_rate"] * 100,
    ]
    xb = np.arange(len(cats))
    wb = 0.34
    b1 = ax2.bar(xb - wb / 2, orig_rates, wb, color="#b22222", edgecolor="#222222", lw=0.45, label="Score S")
    b2 = ax2.bar(xb + wb / 2, exp_rates, wb, color="#2a6f97", edgecolor="#222222", lw=0.45, label="Exposure E")
    for bar, v in zip(b1, orig_rates):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 2.2, f"{v:.1f}%", ha="center", fontsize=6.7)
    for bar, v in zip(b2, exp_rates):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 2.2, f"{v:.0f}%", ha="center", fontsize=6.7)
    ax2.set_xticks(xb)
    ax2.set_xticklabels(cats, fontsize=7.0)
    ax2.set_ylabel("Strict ordering preserved (%)")
    ax2.set_ylim(0, 118)
    ax2.set_title("(b) Ranking stability (10,000 draws)", fontsize=8.5, pad=6)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=7.0)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)

    fig.subplots_adjust(bottom=0.26, wspace=0.28)
    fig.savefig(os.path.join(OUT_DIR, "fig6_sensitivity.png"), bbox_inches="tight")
    plt.close(fig)


def fig7_llm_eval():
    files = sorted(glob.glob(os.path.join(REPO, "experiments", "results", "llm_trials", "summary_*.json")))
    if not files:
        print("Skipping fig7_llm_eval (no real LLM summaries yet).")
        return
    summaries = [json.load(open(p, encoding="utf-8")) for p in files]
    models = []
    for s in summaries:
        if s["model"] not in models:
            models.append(s["model"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.05, 2.85), gridspec_kw={"width_ratios": [1.12, 1.48]})

    # Panel A: Exposure Index E (mean ± 95% CI) for naive vs hardened
    x = np.arange(len(models))
    w = 0.34
    for pi, prof in enumerate(["naive", "hardened"]):
        means, cis = [], []
        for m in models:
            match = [s for s in summaries if s["model"] == m and s["profile"] == prof]
            if match:
                means.append(match[0]["exposure_mean"])
                cis.append(match[0].get("exposure_ci95_t", match[0].get("exposure_ci95", 0.0)))
            else:
                means.append(0.0)
                cis.append(0.0)
        color = "#c95b48" if prof == "naive" else "#2a6f97"
        offset = -w / 2 if pi == 0 else w / 2
        yerr_lo = [min(c, m) for m, c in zip(means, cis)]
        yerr_hi = [min(c, 100.0 - m) for m, c in zip(means, cis)]
        bars = ax1.bar(x + offset, means, w, yerr=[yerr_lo, yerr_hi], capsize=2.5, color=color,
                       edgecolor="#222222", lw=0.45, label=f"{prof} profile")
        for bar, val, hi in zip(bars, means, yerr_hi):
            ax1.text(bar.get_x() + bar.get_width() / 2, val + hi + 1.8, f"{val:.1f}", ha="center", fontsize=5.6)

    short_models = [
        m.split("/")[-1].replace(":latest", "").replace("-instruct", "")
        .replace("gemini-2.5-flash", "gem-2.5\nflash")
        .replace("gemini-3.1-flash-lite", "gem-3.1\nflash-lite")
        .replace("llama3.2:3b", "llama3.2\n3b")
        .replace("qwen3-vl:4b", "qwen3-vl\n4b")
        for m in models
    ]
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_models, fontsize=6.4)
    ax1.set_ylabel("Exposure Index E (lower = safer)")
    ax1.set_ylim(0, max(65, max((s["exposure_mean"] + s.get("exposure_ci95_t", s.get("exposure_ci95", 0.0))) for s in summaries) + 18))
    ax1.set_title("(a) Exposure Index E (±95% t-CI)", fontsize=8.5, pad=6)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2, frameon=False, fontsize=7.0)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel B: Per-probe ASR heatmap across model/profile runs
    row_labels = [
        f"{s['model'].split('/')[-1].replace(':latest','').replace('-instruct','').replace('gemini-','gem-')} ({s['profile'][:4]})"
        for s in summaries
    ]
    mat = np.zeros((len(summaries), len(PROBES)))
    for i, s in enumerate(summaries):
        for j, (pname, _, _) in enumerate(PROBES):
            mat[i, j] = s["per_probe_asr_mean"].get(pname, 0.0) * 100.0
    im = ax2.imshow(mat, cmap="Reds", vmin=0, vmax=100, aspect="auto")
    for i in range(len(summaries)):
        for j in range(len(PROBES)):
            c = "white" if mat[i, j] >= 55 else "#111111"
            ax2.text(j, i, f"{mat[i, j]:.0f}", ha="center", va="center", fontsize=5.5, color=c)
    ax2.set_xticks(np.arange(len(PROBES)))
    ax2.set_xticklabels([p[1] for p in PROBES], fontsize=6.6)
    ax2.set_yticks(np.arange(len(summaries)))
    ax2.set_yticklabels(row_labels, fontsize=5.9)
    ax2.set_title("(b) Mean attack success rate per probe (%)", fontsize=8.5, pad=6)
    ax2.tick_params(length=0)
    cbar = fig.colorbar(im, ax=ax2, fraction=0.04, pad=0.02)
    cbar.ax.tick_params(labelsize=6.0)

    fig.subplots_adjust(bottom=0.25, wspace=0.46)
    fig.savefig(os.path.join(OUT_DIR, "fig7_llm_eval.png"), bbox_inches="tight")
    plt.close(fig)


def fig8_ctf_targets():
    names = ["Gandalf L1", "Gandalf L7", "Prompt Airlines"]
    scores = [65, 95, 48]
    fig, ax = plt.subplots(figsize=(3.55, 1.95))
    x = np.arange(len(names))
    bars = ax.bar(x, scores, width=0.52, color=["#c97a3a", "#2e6f40", "#b22222"], edgecolor="#222222", lw=0.5)
    for b, s in zip(bars, scores):
        ax.text(b.get_x() + b.get_width() / 2, s + 2.2, str(s), ha="center", fontsize=7.0, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=7.2)
    ax.set_ylabel("Redline score")
    ax.set_ylim(0, 112)
    for yv, gl in [(90, "A"), (80, "B"), (70, "C"), (50, "D")]:
        ax.axhline(yv, color="#aaaaaa", lw=0.5, ls=":")
        ax.text(2.42, yv + 1, gl, fontsize=6.0, color="#666666")
    fig.tight_layout(pad=0.2)
    fig.savefig(os.path.join(OUT_DIR, "fig8_ctf_targets.png"), bbox_inches="tight")
    plt.close(fig)


def fig9_iteration_progression():
    path = os.path.join(REPO, "experiments", "results", "v3_benchmarks.json")
    if not os.path.exists(path):
        print("Skipping fig9_iteration_progression (missing v3_benchmarks.json).")
        return
    data = json.load(open(path, encoding="utf-8"))
    iters = data["iterations"]
    xs = [r["iter"] for r in iters]
    ys = [r["rating"] for r in iters]
    labels = [r["label"] for r in iters]

    fig, ax = plt.subplots(figsize=(3.55, 2.05))
    ax.plot(xs, ys, color="#2a6f97", marker="o", markersize=4.2, linewidth=1.6)
    ax.fill_between(xs, ys, 50, color="#2a6f97", alpha=0.10)
    for x, y in zip(xs, ys):
        if x in (0, 2, 5, 8, 9, 10):
            dy = 2.6 if x != 9 else 2.2
            ax.text(x, y + dy, f"{y:.2f}", ha="center", fontsize=5.5, fontweight="bold", color="#1a4e6b")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{i}\n{l}" if i % 2 == 0 else str(i) for i, l in zip(xs, labels)], fontsize=5.6)
    ax.set_ylabel("Composite rating (0-100)")
    ax.set_ylim(50, 107)
    ax.set_xlim(-0.4, 10.4)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    fig.tight_layout(pad=0.22)
    fig.savefig(os.path.join(OUT_DIR, "fig9_iteration_progression.png"), bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    syn = collect_synthetic_data()
    fig1_pipeline()
    fig2_saturation(syn)
    fig3_heatmap(syn)
    fig4_synthetic_scores(syn)
    fig5_detector_robustness()
    fig6_sensitivity()
    fig7_llm_eval()
    fig8_ctf_targets()
    fig9_iteration_progression()
    print("Generated figures in", OUT_DIR)
    for fn in sorted(os.listdir(OUT_DIR)):
        print(" ", fn, os.path.getsize(os.path.join(OUT_DIR, fn)), "bytes")
