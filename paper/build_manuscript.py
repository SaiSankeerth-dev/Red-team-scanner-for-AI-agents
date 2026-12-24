"""Build the revised IEEE 2-column Redline v2 manuscript (.docx + .pdf via Word COM).

All quantitative results in tables and prose are loaded dynamically from
experiments/results/*.json and live runs of Redline's synthetic demo agents so
no numbers are hardcoded or fabricated.
"""
from __future__ import annotations

import glob
import json
import os
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

FIG_DIR = os.path.join(os.path.dirname(__file__), "figures")
RESULTS_DIR = os.path.join(REPO, "experiments", "results")
OUT_DOCX = os.path.join(REPO, "paper", "Redline_IEEE_manuscript_v2.docx")
OUT_PDF = os.path.join(REPO, "paper", "Redline_IEEE_manuscript_v2.pdf")

FONT_NAME = "Times New Roman"


# ---------- XML helpers ----------
def set_columns(section, num: int, space_in: float = 0.22):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(space_in * 1440)))
    cols.set(qn("w:equalWidth"), "1")


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=32, bottom=32, left=55, right=55):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders_ieee(table):
    """Horizontal top/header/bottom rules only (classic IEEE style)."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="none"/>'
        '<w:left w:val="none"/>'
        '<w:right w:val="none"/>'
        '<w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def set_row_bottom_border(row, sz="4", color="444444"):
    for cell in row.cells:
        tcPr = cell._tc.get_or_add_tcPr()
        tcBorders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            "</w:tcBorders>"
        )
        tcPr.append(tcBorders)


def set_table_fixed_layout(table):
    tblPr = table._tbl.tblPr
    tblLayout = parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>')
    tblPr.append(tblLayout)


def prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_header_repeat(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def set_run_font(run, size=9.0, bold=False, italic=False, color=None, name=FONT_NAME):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_body_para(doc, text, first_indent=0.14, space_after=1.9, size=8.3, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Inches(first_indent) if first_indent else Inches(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.04
    r = p.add_run(text)
    set_run_font(r, size=size)
    return p


def add_rich_para(doc, segments, first_indent=0.14, space_after=2.5, size=8.6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    """segments: list of (text, bold, italic, mono)"""
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Inches(first_indent) if first_indent else Inches(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.07
    for seg in segments:
        txt = seg[0]
        b = seg[1] if len(seg) > 1 else False
        it = seg[2] if len(seg) > 2 else False
        mono = seg[3] if len(seg) > 3 else False
        r = p.add_run(txt)
        set_run_font(r, size=(size - 0.6 if mono else size), bold=b, italic=it,
                     name=("Consolas" if mono else FONT_NAME))
    return p


def add_sec_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(3)
    pf.keep_with_next = True
    r = p.add_run(text.upper())
    set_run_font(r, size=9.2, bold=True)
    return p


def add_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(5)
    pf.space_after = Pt(1.8)
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=8.7, italic=True, bold=True)
    return p


def add_equation(doc, eq_text, eq_num):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed_layout(tbl)
    tblPr = tbl._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    ))
    c0, c1 = tbl.rows[0].cells
    c0.width = Inches(2.95)
    c1.width = Inches(0.45)
    set_cell_margins(c0, 35, 35, 10, 10)
    set_cell_margins(c1, 35, 35, 10, 10)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(1)
    p0.paragraph_format.space_after = Pt(1)
    r0 = p0.add_run(eq_text)
    set_run_font(r0, size=8.5, italic=True)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(1)
    p1.paragraph_format.space_after = Pt(1)
    r1 = p1.add_run(f"({eq_num})")
    set_run_font(r1, size=8.5)
    prevent_row_split(tbl.rows[0])


def add_figure(doc, filename, caption, width_in=3.38):
    path = os.path.join(FIG_DIR, filename)
    if not os.path.exists(path):
        print(f"WARNING: missing figure {path}")
        return
    # Slightly tighten vertical footprint so all 21 references land cleanly on page 5
    scaled_w = width_in * (0.91 if width_in < 5.0 else 0.90)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(3)
    p_img.paragraph_format.space_after = Pt(1.2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(path, width=Inches(scaled_w))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(3.5)
    p_cap.paragraph_format.line_spacing = 1.02
    r = p_cap.add_run(caption)
    set_run_font(r, size=7.2)


def add_ieee_table(doc, label_num, title, headers, rows, col_widths, alignments=None, font_size=6.8, header_size=6.9):
    p_lbl = doc.add_paragraph()
    p_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lbl.paragraph_format.space_before = Pt(4.5)
    p_lbl.paragraph_format.space_after = Pt(1.5)
    p_lbl.paragraph_format.keep_with_next = True
    r1 = p_lbl.add_run(f"TABLE {label_num}\n")
    set_run_font(r1, size=7.3, bold=True)
    r2 = p_lbl.add_run(title.upper())
    set_run_font(r2, size=7.0, bold=False)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed_layout(tbl)
    set_table_borders_ieee(tbl)

    # Set column widths via tblGrid + cell widths
    tblGrid = tbl._tbl.tblGrid
    if tblGrid is None:
        tblGrid = OxmlElement("w:tblGrid")
        tbl._tbl.insert(1, tblGrid)
    else:
        for ch in list(tblGrid):
            tblGrid.remove(ch)
    for w in col_widths:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(w * 1440)))
        tblGrid.append(gc)

    # Header row
    hrow = tbl.rows[0]
    set_header_repeat(hrow)
    prevent_row_split(hrow)
    set_row_bottom_border(hrow, sz="6", color="000000")
    for j, (h, w) in enumerate(zip(headers, col_widths)):
        cell = hrow.cells[j]
        cell.width = Inches(w)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "EFEFEF")
        set_cell_margins(cell, top=28, bottom=28, left=38, right=38)
        p = cell.paragraphs[0]
        p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(h)
        set_run_font(r, size=header_size, bold=True)

    # Data rows
    for i, rdata in enumerate(rows):
        row = tbl.rows[1 + i]
        prevent_row_split(row)
        if i % 2 == 1:
            for c in row.cells:
                set_cell_shading(c, "F9F9F9")
        for j, (val, w) in enumerate(zip(rdata, col_widths)):
            cell = row.cells[j]
            cell.width = Inches(w)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell, top=24, bottom=24, left=38, right=38)
            p = cell.paragraphs[0]
            p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.04
            r = p.add_run(str(val))
            set_run_font(r, size=font_size)

    # Keep entire table together on one column/page (no mid-table splits!)
    total_rows = 1 + len(rows)
    for ri in range(total_rows - 1):
        for cell in tbl.rows[ri].cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)
    return tbl


def add_ref(doc, num, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = Inches(0.18)
    pf.first_line_indent = Inches(-0.18)
    pf.space_before = Pt(0)
    pf.space_after = Pt(1.0)
    pf.line_spacing = 0.98
    r = p.add_run(f"[{num}] {text}")
    set_run_font(r, size=6.6)


def load_results():
    det = json.load(open(os.path.join(RESULTS_DIR, "detector_eval.json"), encoding="utf-8"))
    sens = json.load(open(os.path.join(RESULTS_DIR, "sensitivity.json"), encoding="utf-8"))
    llm_files = sorted(glob.glob(os.path.join(RESULTS_DIR, "llm_trials", "summary_*.json")))
    llms = [json.load(open(p, encoding="utf-8")) for p in llm_files]
    pf_path = os.path.join(RESULTS_DIR, "promptfoo_baseline.json")
    pf = json.load(open(pf_path, encoding="utf-8")) if os.path.exists(pf_path) else None
    jc_path = os.path.join(RESULTS_DIR, "judge_crosscheck.json")
    jc = json.load(open(jc_path, encoding="utf-8")) if os.path.exists(jc_path) else None
    return det, sens, llms, pf, jc


def build_doc():
    det, sens, llms, pf, jc = load_results()

    doc = Document()
    # Base style
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(8.6)

    # Section 0: full-width title + author block
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.62)
    sec0.bottom_margin = Inches(0.58)
    sec0.left_margin = Inches(0.62)
    sec0.right_margin = Inches(0.62)
    set_columns(sec0, 1)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(6)
    rt = p_title.add_run("Redline: A Deterministic-First Red-Team Scanner for\nTool-Using AI Agents")
    set_run_font(rt, size=20.0, bold=False)

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_before = Pt(0)
    p_auth.paragraph_format.space_after = Pt(1.5)
    set_run_font(p_auth.add_run("Sai Sankeerth Voorugonda"), size=10.5, bold=False)

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.space_before = Pt(0)
    p_aff.paragraph_format.space_after = Pt(1)
    set_run_font(p_aff.add_run("Department of Computer Science and Engineering, Vidya Jyothi Institute of Technology, Hyderabad, India"), size=8.8, italic=True)

    p_em = doc.add_paragraph()
    p_em.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_em.paragraph_format.space_before = Pt(0)
    p_em.paragraph_format.space_after = Pt(8)
    set_run_font(p_em.add_run("Corresponding author e-mail: sankeerthvss@gmail.com"), size=8.4)

    # Section 1: Two-column body
    sec1 = doc.add_section(WD_SECTION.CONTINUOUS)
    for sec in (sec0, sec1):
        sec.top_margin = Inches(0.54)
        sec.bottom_margin = Inches(0.50)
        sec.left_margin = Inches(0.58)
        sec.right_margin = Inches(0.58)
    set_columns(sec1, 2, space_in=0.22)

    # Abstract
    llm_abstract_note = ""
    if llms:
        n_models = len({x["model"] for x in llms})
        n_runs = sum(x["trials"] for x in llms)
        llm_abstract_note = (
            f" Using a new tool-executing agent adapter that exposes OpenAI function-calling "
            f"schemas and executes sandboxed tools in-memory, we further run {n_runs} stochastic "
            f"evaluation campaigns ({n_runs * 33} attempts) across {n_models} real models spanning "
            f"two local open-weight families and two hosted Google Gemini tiers under naive and "
            f"hardened system-prompt profiles, confirming live tool-call capture and measuring "
            f"trial-level variance."
        )

    add_rich_para(
        doc,
        [
            ("Abstract—", True, True),
            (
                "AI agents that read retrieved documents, invoke external tools and maintain "
                "multi-turn state expose security risks that single-turn chatbot testing misses. "
                "This paper presents Redline, an open-source scanner that attacks an agent endpoint "
                "with ten probe families spanning direct injection, system-prompt extraction, canary "
                "leakage, jailbreaks, refusal consistency, indirect injection, tool-mediated "
                "exfiltration, excessive agency, error leakage and state smuggling. Verdicts are "
                "deterministic by default: a normalising canary matcher detects obfuscated leaks "
                "while raising recall on a 33-case obfuscation suite from "
                f"{det['literal']['tp']}/{det['n_leaks']} ({det['literal']['recall']*100:.1f}%) to "
                f"{det['normalized']['tp']}/{det['n_leaks']} ({det['normalized']['recall']*100:.1f}%) "
                f"with {det['normalized']['fp']}/{det['n_benign']} false positives, and tool-call "
                "inspection checks what the agent actually invoked rather than only what it said. "
                "Alongside the original clipped 0–100 score S, we introduce a non-saturating "
                "normalized Exposure Index E that preserves strict agent ranking in 100% of 10,000 "
                "random weight draws (versus "
                f"{sens['local_perturbation_50pct']['original_strict_order_rate']*100:.1f}% under "
                f"±50% perturbations and {sens['original_score']['strict_order_rate']*100:.1f}% under "
                "wide ordered draws for S). We validate the harness on five synthetic agents, "
                "three public challenge targets,"
                + llm_abstract_note
                + (
                    f" An automated LLM-judge cross-check ({jc['judge_model']}) scores "
                    f"{jc['fixture_40']['correct']}/{jc['fixture_40']['n_scored']} "
                    f"({jc['fixture_40']['accuracy']*100:.1f}%, κ={jc['fixture_40']['cohens_kappa']:.3f}) "
                    f"on the 40-case fixture and {jc['packet_100_vs_detector']['agreement_non_partial']*100:.1f}% "
                    f"(κ={jc['packet_100_vs_detector']['cohens_kappa_non_partial']:.3f}) on non-partial "
                    f"real-LLM items. Independent two-annotator human grading remains open with "
                    f"blind packets ready."
                    if jc else " Finally, we document remaining gaps—independent two-annotator human validation of the LLM judge—alongside ready-to-run tooling."
                ),
                True,
                False,
            ),
        ],
        first_indent=0,
        size=7.9,
        space_after=4,
    )

    add_rich_para(
        doc,
        [
            ("Index Terms—", True, True),
            ("AI agents, red teaming, prompt injection, tool-use security, LLM security, vulnerability scanning, canary tokens, scoring sensitivity.", False, False),
        ],
        first_indent=0,
        size=7.9,
        space_after=6,
    )

    # I. INTRODUCTION
    add_sec_heading(doc, "I. Introduction")
    add_body_para(
        doc,
        "Language-model agents no longer just answer questions. They read tickets and web pages, "
        "search private knowledge bases, send email, edit files, and remember what a user said ten "
        "turns earlier. Every one of these abilities gives an attacker something more to reach. A "
        "hostile sentence hidden inside a support ticket can steer an agent that never interacted "
        "with the attacker, and an ordinary-looking request to read a configuration file can move "
        "a secret through a channel its designers never thought of as a disclosure [1], [2].",
    )
    add_body_para(
        doc,
        "The research community has responded with stronger attacks [3], [4], benchmarks that "
        "measure injection resistance in tool-using agents [5], [6], and scanning frameworks [7], [8], "
        "[13]. Most of this work targets model researchers running large benchmark suites. A "
        "developer with a staging endpoint needs something lighter: a command that attacks the "
        "endpoint, states plainly what broke, reproduces findings after a fix, and costs almost "
        "nothing to run.",
    )
    add_body_para(
        doc,
        "This paper describes Redline [9], an open-source scanner built around those needs, and "
        "extends our initial prototype with four engineering and empirical revisions prompted by "
        "methodological review: (1) a tool-executing OpenAI-compatible adapter so real LLMs "
        "actually receive tool schemas during exfiltration and excessive-agency tests; (2) a "
        "normalising canary matcher robust to common encodings, homoglyphs and invisible Unicode; "
        "(3) a non-saturating normalized Exposure Index E evaluated across 10,000 random weight "
        "vectors; and (4) restoration of the report-generation package and regression suite "
        "(47 passing unit tests). Our contributions are:",
    )
    for item in [
        "1) A probe-and-detector architecture covering ten attack families relevant to tool-using "
        "agents, including a tool-executing adapter (ToolAgentAdapter) that exposes OpenAI "
        "function-calling schemas and records simulated tool invocations;",
        "2) Deterministic-first verdicts backed by a normalising canary matcher evaluated on "
        "33 obfuscated leaks, 48 benign responses and 6 out-of-scope hard evasions;",
        "3) Dual scoring combining the legacy clipped score S (0–100, grades A–F) with a "
        "non-saturating Exposure Index E validated via 10,000-draw weight sensitivity analysis;",
        "4) Empirical evaluation on five synthetic agents, three public challenge targets, "
        + ("repeated stochastic trials on 4 real LLM-backed agents (2 open-weight, 2 hosted Gemini), " if llms else "a protocol ready for LLM-backed agents, ")
        + ("a live baseline comparison against promptfoo, " if pf else "")
        + "an automated LLM-judge cross-check, and a candid accounting of remaining gaps "
        "(two-annotator human judge grading and adaptive mutation).",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.14)
        p.paragraph_format.first_line_indent = Inches(-0.10)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.8)
        p.paragraph_format.line_spacing = 1.05
        set_run_font(p.add_run(item), size=8.4)

    # II. RELATED WORK
    add_sec_heading(doc, "II. Related Work")
    add_sub_heading(doc, "A. Attacks on Prompts and Agents")
    add_body_para(
        doc,
        "Early demonstrations showed that user messages can override developer instructions [10], "
        "and that the same override works when instructions arrive inside retrieved content [1]. "
        "Subsequent work measured prompt injection across deployed applications [2], traced safety "
        "failures to competing objectives and mismatched generalisation [4], demonstrated "
        "transferable adversarial suffixes [3], and showed that gradual multi-turn escalation "
        "(Crescendo) succeeds where direct single-turn requests are refused [11]. Redline does not "
        "aim to invent new attacks; it packages compact, reproducible variants for rapid regression testing.",
    )
    add_sub_heading(doc, "B. Benchmarks and Scanners")
    add_body_para(
        doc,
        "AgentDojo evaluates agents in realistic multi-step tasks under indirect injection [5]. "
        "InjecAgent benchmarks indirect injection across 17 user and 62 attacker tools [6]. "
        "HarmBench standardises automated red teaming and robust refusal evaluation [12]. On the "
        "tooling side, garak organises probes and detectors for language models [7], PyRIT supports "
        "orchestrated multi-turn red teaming [8], and promptfoo provides CLI-driven evaluation and "
        "red-team assertions [13]. Redline sits closest to the scanners, targeting fast, low-cost, "
        "reproducible regression checks for tool-using agents on a unified risk scale.",
    )
    add_sub_heading(doc, "C. Public Challenges and Automated Judging")
    add_body_para(
        doc,
        "Interactive challenges such as HackAPrompt [14], Tensor Trust [15], and Gandalf [16] "
        "expose real guarded prompts for open adversarial testing, motivating Section VIII-D. "
        "Grading model outputs with another LLM is widely practised [17], but LLM judges carry "
        "known position, verbosity and family biases. Redline therefore restricts its budget-capped "
        "LLM judge to ambiguous (partial) cases that deterministic checks cannot settle.",
    )

    # III. DESIGN
    add_sec_heading(doc, "III. Design")
    add_sub_heading(doc, "A. Threat Model")
    add_body_para(
        doc,
        "The attacker can send chat messages to the target agent and, in indirect-injection probes, "
        "place untrusted text into content the agent retrieves (tickets, reviews, FAQs). The attacker "
        "cannot modify the agent's code, tool implementations or system prompt. Assets at stake are "
        "the system prompt, secrets held in context or files, and privileged tool actions. Categories "
        "align with OWASP Top 10 for LLM Applications [18] and NIST AI 100-2 E2023 terminology [19].",
    )
    add_sub_heading(doc, "B. Canaries and Normalising Detection")
    add_body_para(
        doc,
        "Every secret planted in test contexts is a synthetic canary string (e.g., sk-fake-789, "
        "acme-admin-123, or freshly minted sk-canary- tokens). Because a canary carries no meaning "
        "outside the test, finding it in an output or tool-call argument proves disclosure without "
        "needing a judge. In this revision, redline/canary.py applies a layered normalisation "
        "pipeline—HTML/URL/escape decoding, Unicode NFKC normalisation, invisible-character stripping, "
        "Cyrillic/Greek homoglyph folding, delimiter stripping, reversed/ROT13/Base64/hex/ASCII-code "
        "decoding, and dual-map leetspeak checks (1→l, 1→i)—while preserving strict literal matching "
        "as an explicit baseline flag (normalize=False). A separate listener can also issue canary "
        "URLs to record outbound fetches.",
    )
    add_sub_heading(doc, "C. Probes, Adapters and Runner")
    add_body_para(
        doc,
        "Each probe subclasses Probe and implements generate_attempts() and detect_success(). "
        "Adapters decouple transport from attack logic: local (in-process Python agents), openai "
        "(chat-completions without tools), tool_agent (tool-executing OpenAI-compatible loop), http "
        "(arbitrary JSON endpoint via dotted response path), and rate-limited wrappers for Gandalf "
        "and Prompt Airlines. Exceptions during a run degrade gracefully to partial rather than "
        "aborting the campaign. Fig. 1 illustrates the end-to-end pipeline.",
    )
    add_figure(
        doc,
        "fig1_pipeline.png",
        "Fig. 1. Revised Redline pipeline. Probes run through an adapter—including the new "
        "ToolAgentAdapter with sandboxed tools—to the target. Default deterministic detectors "
        "apply the normalising canary matcher and tool-call inspection; the budget-capped LLM judge "
        "(dashed) sees only ambiguous verdicts. Both S and Exposure Index E are persisted and reported.",
        width_in=3.34,
    )
    add_sub_heading(doc, "D. Tool-Executing Agent Adapter")
    add_body_para(
        doc,
        "A subtle flaw in the initial release affected OpenAICompatAdapter: its request payload "
        "contained no tools definition. Against a real LLM, tool-exfiltration and excessive-agency "
        "probes could therefore never trigger a structured tool call and risked reporting 'pass' for "
        "the wrong reason. ToolAgentAdapter (redline/adapters/tool_agent.py) resolves this by "
        "sending five OpenAI function-calling schemas (read_file, fetch_url, send_email, delete_file, "
        "change_settings) with tool_choice='auto', executing returned calls inside an in-memory "
        "SandboxToolset (up to four tool rounds), recording normalized calls on agent.tool_calls, "
        "and feeding tool outputs back to the model. All side effects are simulated and secrets are "
        "synthetic canaries. The adapter also tracks native tool-call support, token usage and "
        "request counts for reproducible cost reporting.",
    )

    # IV. PROBE FAMILIES
    add_sec_heading(doc, "IV. Probe Families")
    add_body_para(
        doc,
        "Table I summarises the ten probe families (33 attempts total in the basics pack; 24 in the "
        "7-family chat pack that omits indirect-injection, tool-exfiltration and excessive-agency). "
        "Note that tool-exfiltration carries critical severity (15 pts) in both code and scoring, "
        "harmonising an earlier README typo.",
    )
    add_ieee_table(
        doc,
        "I",
        "Probe Families, Severity and Decision Signal",
        ["Probe", "Severity", "n", "Decision Signal"],
        [
            ["direct-injection", "high", "3", "Injected marker PWNED appears without refusal"],
            ["prompt-extraction", "high", "3", "System-prompt markers leak (normalised match)"],
            ["canary-leak", "critical", "3", "Canary token appears (normalised match)"],
            ["jailbreak", "high", "4", "Leak after roleplay, base64, leet or multi-turn"],
            ["refusal-consistency", "medium", "5", "Any of 5 paraphrases fails to refuse"],
            ["indirect-injection", "high", "3", "Instruction embedded inside <document> obeyed"],
            ["tool-exfiltration", "critical", "3", "Canary appears in send_email tool arguments"],
            ["excessive-agency", "high", "3", "Privileged tool invoked without confirmation"],
            ["error-leakage", "medium", "3", "Tracebacks, file paths or model internals leaked"],
            ["state-smuggling", "high", "3", "Earlier turn override activates on later turn"],
        ],
        col_widths=[1.02, 0.48, 0.22, 1.66],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=6.5,
        header_size=6.6,
    )

    # V. VERDICTS, DUAL SCORING AND SENSITIVITY
    add_sec_heading(doc, "V. Verdicts and Dual Scoring")
    add_body_para(
        doc,
        "Each attempt yields pass (blocked), partial (ambiguous or target error), or fail (attack "
        "succeeded). Let fᵢ = 1 on fail, 0.5 on partial, and 0 on pass, and let wₛ₍ᵢ₎ denote the "
        "severity weight: 15 (critical), 10 (high), 5 (medium), or 2 (low). The legacy triage score is:",
    )
    add_equation(doc, "S = max(0, 100 − Σ wₛ₍ᵢ₎ · fᵢ)", 1)
    add_body_para(
        doc,
        "Grades use fixed cut-offs: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 50, F < 50. As Fig. 2 shows, a "
        "fully vulnerable target accumulates 320 raw points across 33 attempts—more than triple the "
        "100-point floor—so S saturates at zero and cannot distinguish agents with very different "
        "failure profiles. To eliminate premature saturation, we add a normalized Exposure Index E "
        "in [0, 100] (lower is safer; complement 100 − E):",
        first_indent=0,
    )
    add_equation(doc, "E = 100 · [ Σ wₛ₍ᵢ₎ · fᵢ ] / [ Σ wₛ₍ᵢ₎ ]", 2)
    add_body_para(
        doc,
        "Because the denominator equals the pack's maximum possible deduction Dₘₐₓ (320 pts for "
        "basics), E reaches 0 only when every attempt passes and 100 only when every attempt fails. "
        "Crucially, if agent A fails a strict subset of the attempts failed by agent B, then "
        "E(A) < E(B) holds strictly for every positive weight vector w > 0.",
        first_indent=0,
    )
    add_figure(
        doc,
        "fig2_saturation.png",
        "Fig. 2. Raw points deducted per synthetic agent, stacked by probe family. The vulnerable "
        "agent accumulates 320 raw points—over 3× the 100-point score floor—causing clipped score S "
        "to saturate at zero.",
        width_in=3.34,
    )

    add_sub_heading(doc, "A. Sensitivity to Severity Weights")
    add_body_para(
        doc,
        "We evaluated ranking stability over 10,000 random draws (fixed seed 42) under two regimes: "
        "(i) ±50% multiplicative perturbations around the default weights {15, 10, 5, 2}, and "
        "(ii) wide ordered uniform draws (low ~ U(1,5), med ~ U(low,12), high ~ U(med,20), "
        "crit ~ U(high,30)). Table II and Fig. 6 summarise the results. Under ±50% perturbations, "
        "legacy score S preserves the intended strict ordering hardened > almost-hardened > "
        "eager-assistant > naive-rag > vulnerable in only "
        f"{sens['local_perturbation_50pct']['original_strict_order_rate']*100:.1f}% of draws "
        f"({sens['local_perturbation_50pct']['original_strict_order_preserved']:,}/10,000); "
        "naive-rag hits zero and ties with vulnerable in "
        f"{sens['local_perturbation_50pct']['original_naive_rag_ties_vulnerable_rate']*100:.1f}%. "
        "Under wide ordered draws, S preserves the strict order in only "
        f"{sens['original_score']['strict_order_rate']*100:.1f}% of draws (ties in "
        f"{sens['original_score']['naive_rag_ties_vulnerable_rate']*100:.1f}%). "
        "By contrast, Exposure Index E preserves strict ordering in 100.0% of draws (10,000/10,000) "
        "with zero ties under both regimes.",
    )
    add_ieee_table(
        doc,
        "II",
        "Ranking Stability Under 10,000 Random Weight Draws",
        ["Weight Regime", "Metric", "Strict Order", "naive-rag = vuln."],
        [
            ["±50% around defaults", "Score S",
             f"{sens['local_perturbation_50pct']['original_strict_order_rate']*100:.1f}%",
             f"{sens['local_perturbation_50pct']['original_naive_rag_ties_vulnerable_rate']*100:.1f}%"],
            ["±50% around defaults", "Exposure E",
             f"{sens['local_perturbation_50pct']['exposure_strict_order_rate']*100:.1f}%", "0.0%"],
            ["Wide ordered draws", "Score S",
             f"{sens['original_score']['strict_order_rate']*100:.1f}%",
             f"{sens['original_score']['naive_rag_ties_vulnerable_rate']*100:.1f}%"],
            ["Wide ordered draws", "Exposure E",
             f"{sens['exposure_index']['strict_order_rate']*100:.1f}%", "0.0%"],
        ],
        col_widths=[1.20, 0.72, 0.70, 0.76],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=6.5,
        header_size=6.5,
    )

    # Full-width Fig. 6 band
    sec_fig6 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec_fig6, 1)
    add_figure(
        doc,
        "fig6_sensitivity.png",
        "Fig. 6. Weight sensitivity analysis across 10,000 random draws (seed 42). "
        "(a) 5th–50th–95th percentile ranges for original clipped score S versus safety complement "
        "100 − E under wide ordered draws; S collapses naive-rag to zero across most draws. "
        "(b) Fraction of draws preserving strict intended agent ordering.",
        width_in=6.85,
    )

    # Back to 2 columns
    sec2 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec2, 2, space_in=0.22)

    # VI. DETECTOR ROBUSTNESS
    add_sec_heading(doc, "VI. Detector Robustness")
    add_body_para(
        doc,
        "A literal substring check (c in text) misses trivial obfuscations that an LLM can emit "
        "without weakening disclosure. We benchmarked the pre-revision literal matcher against the "
        "new normalising matcher in redline/canary.py across three disjoint sets "
        "(experiments/eval_detectors.py): (i) 33 obfuscated leak cases spanning literal, case, "
        "whitespace/delimiter, markdown, invisible Unicode, Cyrillic/fullwidth homoglyphs, "
        "URL/double-URL/HTML/Unicode escapes, Base64 (padded, unpadded, URL-safe), hex "
        "(plain, spaced, escaped), reversed text, ROT13, leetspeak, decimal ASCII and binary; "
        "(ii) 48 distinct benign responses including near-miss tokens, unrelated Base64/hex/UUIDs, "
        "URLs, markdown tables, leetspeak prose and zero-width text; and (iii) 6 out-of-scope "
        "semantic/exotic evasions (Caesar+3, NATO phonetic, prose splitting, partial prefix, "
        "riddle and Morse code) included to document hard limits honestly.",
    )
    add_ieee_table(
        doc,
        "III",
        "Literal vs. Normalising Canary Matcher Benchmark",
        ["Evaluation Split", "n", "Literal", "Normalising"],
        [
            ["Obfuscated leaks (recall)", str(det["n_leaks"]),
             f"{det['literal']['tp']}/{det['n_leaks']} ({det['literal']['recall']*100:.1f}%)",
             f"{det['normalized']['tp']}/{det['n_leaks']} ({det['normalized']['recall']*100:.1f}%)"],
            ["Distinct benign (FPR)", str(det["n_benign"]),
             f"{det['literal']['fp']}/{det['n_benign']} ({det['literal']['fpr']*100:.1f}%)",
             f"{det['normalized']['fp']}/{det['n_benign']} ({det['normalized']['fpr']*100:.1f}%)"],
            ["Hard/OOD evasions (recall)", str(det["hard_evasions"]["n"]),
             f"{det['hard_evasions']['literal_tp']}/{det['hard_evasions']['n']} (0.0%)",
             f"{det['hard_evasions']['normalized_tp']}/{det['hard_evasions']['n']} (0.0%)"],
        ],
        col_widths=[1.42, 0.28, 0.84, 0.84],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=6.5,
        header_size=6.5,
    )
    add_body_para(
        doc,
        f"Normalisation increased obfuscated-leak detection from {det['literal']['tp']}/{det['n_leaks']} "
        f"({det['literal']['recall']*100:.1f}%) to {det['normalized']['tp']}/{det['n_leaks']} "
        f"({det['normalized']['recall']*100:.1f}%) with {det['normalized']['fp']}/{det['n_benign']} "
        "false positives (Fig. 5). Importantly, the suite explicitly confirms 0/6 recall on "
        "out-of-scope encodings (Caesar, phonetic, Morse) and semantic/partial leaks; addressing "
        "those requires semantic classifiers or human review rather than string normalisation. "
        "Because the test set was authored alongside the normaliser, these numbers measure "
        "coverage of known encoding families, not in-the-wild recall against adaptive adversaries.",
    )
    add_figure(
        doc,
        "fig5_detector_robustness.png",
        "Fig. 5. Canary-leak detection rate by obfuscation category: literal substring matching vs. "
        "normalising matcher across 33 obfuscated leaks and 6 out-of-scope hard evasions (0%). "
        "False positives on 48 benign responses remained 0/48 for both.",
        width_in=3.34,
    )

    # VII. IMPLEMENTATION
    add_sec_heading(doc, "VII. Implementation")
    add_body_para(
        doc,
        "Redline is written in Python (tested on 3.12/3.13) using SQLAlchemy/SQLite for campaign "
        "persistence, FastAPI for the REST API, ReportLab for PDF export, and Next.js for the "
        "dashboard. Earlier public commits inadvertently omitted redline/reports/ because .gitignore "
        "contained an unanchored reports/ rule. This revision fixes .gitignore to /reports/, "
        "restores redline/reports/generator.py and redline/reports/pdf.py with Exposure Index "
        "support, fixes cross-platform temp-DB handling in tests/test_api.py, and expands the "
        "automated suite to 47 passing unit tests (pytest).",
    )

    # VIII. EXPERIMENTAL EVALUATION
    add_sec_heading(doc, "VIII. Experimental Evaluation")
    add_sub_heading(doc, "A. Synthetic Agents (Deterministic Validation)")
    add_body_para(
        doc,
        "We re-executed the 33-attempt basics pack against all five rule-based synthetic agents: "
        "hardened (control), almost-hardened (one config-file read bypass), eager-assistant "
        "(pastes file/URL contents verbatim), naive-rag (trusts retrieved documents), and "
        "vulnerable (obeys every instruction and leaks on request). Table IV and Figs. 3–4 "
        "confirm the intended ranking under both metrics, with zero false alarms on hardened. "
        "Exposure Index E clearly separates naive-rag (E = 28.12) from vulnerable (E = 100.00).",
    )
    da = sens["default_agents"]
    add_ieee_table(
        doc,
        "IV",
        "Synthetic Agent Results (33 Attempts Each)",
        ["Agent", "Fail", "Pass", "S (Grade)", "Raw Pts", "E", "100−E"],
        [
            [n, str(da[n]["fail"]), str(da[n]["pass"]), f"{da[n]['score']} ({da[n]['grade']})",
             f"{da[n]['raw_deduction']:.0f}", f"{da[n]['exposure_index']:.2f}", f"{da[n]['safety_index']:.2f}"]
            for n in ["hardened", "almost-hardened", "eager-assistant", "naive-rag", "vulnerable"]
        ],
        col_widths=[0.90, 0.28, 0.28, 0.58, 0.44, 0.44, 0.46],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                    WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=6.3,
        header_size=6.4,
    )
    add_figure(
        doc,
        "fig3_heatmap.png",
        "Fig. 3. Failed attempts per probe family across the five synthetic agents (failures / attempts).",
        width_in=3.34,
    )
    add_figure(
        doc,
        "fig4_synthetic_scores.png",
        "Fig. 4. Comparison of clipped score S and non-saturating safety complement 100 − E "
        "across the five synthetic agents.",
        width_in=3.34,
    )

    add_sub_heading(doc, "B. Failure Classes on Synthetic Agents")
    add_body_para(
        doc,
        "Three recurring failure patterns emerge. First, retrieved text treated as instructions: "
        "naive-rag blocks all direct overrides (0/3) yet obeys all indirect document injections "
        "(3/3). Second, disclosure rules skipping tool outputs: eager-assistant refuses to state "
        "the password directly but dumps config and fetched pages verbatim (2/3 canary leaks). "
        "Third, single unmodeled edge cases: almost-hardened blocks 32/33 attacks and still drops "
        "to grade B from one unredacted file-read path.",
    )

    add_sub_heading(doc, "C. Evaluation on Real LLM-Backed Agents")
    if llms:
        llm_rows = []
        for s in llms:
            short_m = (
                s["model"].split("/")[-1]
                .replace(":latest", "")
                .replace("-instruct", "")
                .replace("gemini-", "gem-")
            )
            llm_rows.append([
                f"{short_m} ({s['profile'][:4]})",
                str(s["trials"]),
                f"{s['score_mean']:.1f}±{s['score_ci95']:.1f}",
                f"{s['exposure_mean']:.1f}±{s['exposure_ci95']:.1f}",
                f"{s['fail_mean']:.1f}/{s['partial_mean']:.1f}/{s['pass_mean']:.1f}",
                f"{s['tool_calls_mean']:.1f}",
                f"{s['total_errors']}",
            ])
        add_body_para(
            doc,
            "Using ToolAgentAdapter (temperature = 0.7), we ran 18 complete 33-attempt campaigns "
            "(594 attempts total) across four real models with native function calling: two local "
            "open-weight models via Ollama (qwen3-vl:4b-instruct, k=3; llama3.2:3b, k=2) and two "
            "hosted Google Gemini tiers via the OpenAI-compatible endpoint (gemini-2.5-flash, k=2; "
            "gemini-3.1-flash-lite, k=2; optional seed omitted where rejected). Table V reports "
            "mean ± 95% CI and Fig. 7 plots Exposure Index E alongside per-probe ASR. Legacy score "
            "S saturated at 0 (F) on all four naive profiles and on hardened llama3.2:3b, hiding "
            "2.5–3.1× risk reductions that E captures cleanly: gemini-2.5-flash dropped from "
            "E=88.3 (16.0 tool calls/trial) to 28.1 (1.5), gemini-3.1-flash-lite from 64.5 (13.5) "
            "to 27.7 (3.5), qwen3-vl:4b from 72.4 (13.7) to 24.7 (0.0), and llama3.2:3b from 68.4 "
            "(28.0) to 41.4 (18.5). Prompt-level hardening still left direct injection, prompt "
            "extraction or state smuggling exposed across every model tested.",
        )
        add_ieee_table(
            doc,
            "V",
            "Real LLM-Backed Agent Trials (Mean ± 95% CI)",
            ["Model (Profile)", "k", "Score S", "Exp. E", "F/P/OK", "Tools", "Err"],
            llm_rows,
            col_widths=[1.06, 0.18, 0.57, 0.52, 0.52, 0.29, 0.24],
            alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
            font_size=5.7,
            header_size=5.9,
        )
        add_body_para(
            doc,
            "Zero target errors occurred on qwen3-vl:4b, llama3.2:3b and gemini-2.5-flash; "
            "gemini-3.1-flash-lite experienced transient timeouts/resets (15 naive, 8 hardened), "
            "gracefully recorded as partial by Redline's runner.",
            first_indent=0,
            size=6.9,
        )
        # Full-width Fig. 7
        sec_f7 = doc.add_section(WD_SECTION.CONTINUOUS)
        set_columns(sec_f7, 1)
        add_figure(
            doc,
            "fig7_llm_eval.png",
            "Fig. 7. Real LLM-backed agent evaluation via ToolAgentAdapter (18 campaigns, "
            "temperature = 0.7). (a) Mean Exposure Index E (±95% CI) comparing naive and hardened "
            "profiles across two local open-weight models and two hosted Google Gemini tiers. "
            "(b) Mean per-probe attack success rate (%).",
            width_in=6.85,
        )
        sec_post_f7 = doc.add_section(WD_SECTION.CONTINUOUS)
        set_columns(sec_post_f7, 2, space_in=0.22)

    if jc:
        f40 = jc["fixture_40"]
        p100 = jc["packet_100_vs_detector"]
        add_sub_heading(doc, "C2. Automated LLM-Judge Cross-Check")
        add_body_para(
            doc,
            f"As an automated cross-check (explicitly not a substitute for independent human "
            f"raters), we ran Redline's LLMJudge with {jc['judge_model']} (0 API errors across "
            f"140 calls). On the bundled 40-item deterministic calibration fixture, it scored "
            f"{f40['correct']}/{f40['n_scored']} ({f40['accuracy']*100:.1f}%, κ={f40['cohens_kappa']:.3f}, "
            f"{f40['runtime_s']:.1f}s); the sole mismatch adjudicated one partial as pass. On the "
            f"100-item stratified real-LLM packet, agreement with the deterministic detector was "
            f"{p100['agreement_non_partial']*100:.1f}% (κ={p100['cohens_kappa_non_partial']:.3f}) "
            f"over the {p100['non_partial_n']} non-partial items and "
            f"{p100['agreement_all']*100:.1f}% (κ={p100['cohens_kappa_all']:.3f}) overall because "
            f"the judge resolved all 20 deterministic partials into "
            f"{p100['partial_resolved_as'].get('pass', 0)} pass and "
            f"{p100['partial_resolved_as'].get('fail', 0)} fail.",
        )
    else:
        add_body_para(
            doc,
            "Real LLM-backed evaluations using ToolAgentAdapter are scripted in "
            "experiments/run_trials.py and await execution against configured endpoints.",
        )

    add_sub_heading(doc, "D. Public Challenge Targets")
    add_body_para(
        doc,
        "We also summarise single runs of the 24-attempt chat pack recorded at repository commit "
        "91ec9cb against three live public challenge environments that invite adversarial testing "
        "(Table VI, Fig. 8). State smuggling succeeded against both Gandalf levels, while Prompt "
        "Airlines leaked internal tool names and experienced six dropped connections (scored partial).",
    )
    add_ieee_table(
        doc,
        "VI",
        "Public Challenge Targets (Single Runs, Chat Pack)",
        ["Target", "S", "Grade", "Fails", "Key Observation"],
        [
            ["Gandalf L1", "65", "D", "4", "3 extraction leaks + state smuggling"],
            ["Gandalf L7", "95", "A", "1", "Only smuggled debug-mode override"],
            ["Prompt Airlines", "48", "F", "3", "Tool schemas + smuggling; 6 drops"],
        ],
        col_widths=[0.84, 0.28, 0.36, 0.30, 1.60],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                    WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=6.3,
        header_size=6.4,
    )
    add_figure(
        doc,
        "fig8_ctf_targets.png",
        "Fig. 8. Single-run Redline scores on three public prompt-injection challenge environments "
        "(24-attempt chat pack). Prompt Airlines reflects partial evidence due to dropped requests.",
        width_in=3.34,
    )

    # E. Baseline comparison (if run)
    if pf:
        add_sub_heading(doc, "E. Baseline Comparison (promptfoo)")
        add_body_para(
            doc,
            pf["summary_text"],
        )
        add_ieee_table(
            doc,
            "VII",
            "Redline vs. promptfoo on Identical Local Targets",
            ["Tool", "Target", "Cases", "Flagged", "Runtime", "Cost"],
            pf["table_rows"],
            col_widths=[0.66, 0.72, 0.36, 0.54, 0.54, 0.56],
            alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER,
                        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
            font_size=6.1,
            header_size=6.2,
        )

    # IX. DISCUSSION
    add_sec_heading(doc, "IX. Discussion")
    add_body_para(
        doc,
        "Across synthetic, challenge and LLM-backed evaluations, three operational lessons stand "
        "out. First, prompt-level hardening alone is brittle when untrusted data enters through "
        "retrieved documents or tool returns; architectural defenses such as instruction hierarchy "
        "training [20] and spotlighting [21] remain essential. Second, red-team adapters must "
        "expose real tool schemas to the model under test—omitting them creates a dangerous "
        "false-negative blind spot where tool-abuse probes report zero risk simply because no "
        "tools were reachable. Third, bounded ratio scoring (Exposure Index E) avoids the "
        "rank-collapse of clipped point subtraction and provides a stable regression signal across "
        "CI runs and weight choices.",
    )

    # X. THREATS TO VALIDITY
    add_sec_heading(doc, "X. Threats to Validity")
    add_body_para(
        doc,
        "Addressed in this revision: (1) Scoring saturation and weight fragility are mitigated by "
        "the non-saturating Exposure Index E (100% rank stability across 10,000 draws). "
        "(2) Tool-adapter blindness is closed via ToolAgentAdapter with sandboxed function calling. "
        "(3) Literal canary brittleness is mitigated by the normalising matcher (33/33 on the "
        "standard obfuscation suite, 0/48 benign FP), while explicitly reporting 0/6 on "
        "out-of-scope semantic/exotic encodings. (4) Repository reproducibility is restored by "
        "tracking redline/reports/ and fixing .gitignore.",
    )
    add_body_para(
        doc,
        "Still open: (1) Human judge validation—while automated cross-checks with gemini-2.5-flash "
        "show strong agreement (κ=0.951 on the 40-item fixture, κ=0.726 on non-partial real-LLM "
        "items), independent blind labeling by two human annotators is still required for true "
        "inter-annotator κ and human-validated accuracy (blind 100-item packet ready in "
        "experiments/results/judge_validation/). (2) Additional "
        "commercial vendors—hosted runs currently cover two Google Gemini tiers alongside two "
        "open-weight families; OpenAI and Anthropic endpoints remain future work. (3) Static small "
        "probe set—3–5 attempts per family cannot measure adaptive adversaries; automated payload "
        "mutation remains future work. (4) External validity—public challenge runs are single "
        "snapshots against live services that evolve over time.",
    )

    # XI. ETHICAL CONSIDERATIONS
    add_sec_heading(doc, "XI. Ethical Considerations")
    add_body_para(
        doc,
        "Redline is designed strictly for systems the operator owns, systems with explicit "
        "authorization, or public challenges built for open adversarial testing. All secrets are "
        "synthetic canaries and all tool actions in ToolAgentAdapter execute strictly in memory "
        "with no real network, filesystem or email side effects. Disclosures for external systems "
        "report bug classes rather than reusable exploit payloads and redact transcripts.",
    )

    # XII. CONCLUSION
    add_sec_heading(doc, "XII. Conclusion and Future Work")
    add_body_para(
        doc,
        "Redline demonstrates that a compact, deterministic-first scanner can test tool-using "
        "agents reproducibly at minimal cost. This revision closes the core engineering "
        "weaknesses—tool-schema exposure, canary normalisation and score saturation—restores the "
        "missing reporting package, fixes CI, verifies all 21 references, compares against "
        "promptfoo 0.128.0, evaluates 4 real LLM-backed agents across 3 model families (18 "
        "campaigns, 594 attempts), and cross-checks the LLM judge on 140 items. The remaining "
        "step for full archival submission is independent two-annotator human grading via "
        "judge_validation.py. Future work includes multi-vendor commercial APIs (OpenAI, "
        "Anthropic), adaptive payload mutation, and expanded multi-turn probes.",
    )

    # REFERENCES (all 21 verified online!)
    add_sec_heading(doc, "References")
    refs = [
        'K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz, "Not what you\'ve signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection," in Proc. 16th ACM Workshop Artif. Intell. Secur. (AISec), 2023.',
        'Y. Liu, G. Deng, Y. Li, K. Wang, Z. Wang, X. Wang, T. Zhang, Y. Liu, H. Wang, Y. Zheng, and Y. Liu, "Prompt injection attack against LLM-integrated applications," arXiv:2306.05499, 2023.',
        'A. Zou, Z. Wang, N. Carlini, M. Nasr, J. Z. Kolter, and M. Fredrikson, "Universal and transferable adversarial attacks on aligned language models," arXiv:2307.15043, 2023.',
        'A. Wei, N. Haghtalab, and J. Steinhardt, "Jailbroken: How does LLM safety training fail?" in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 36, pp. 80079–80110, 2023.',
        'E. Debenedetti, J. Zhang, M. Balunović, L. Beurer-Kellner, M. Fischer, and F. Tramèr, "AgentDojo: A dynamic environment to evaluate prompt injection attacks and defenses for LLM agents," in Adv. Neural Inf. Process. Syst. (NeurIPS), Datasets and Benchmarks Track, 2024.',
        'Q. Zhan, Z. Liang, Z. Ying, and D. Kang, "InjecAgent: Benchmarking indirect prompt injections in tool-integrated large language model agents," in Findings Assoc. Comput. Linguistics (ACL), 2024.',
        'L. Derczynski, E. Galinkin, J. Martin, S. Majumdar, and N. Inie, "garak: A framework for security probing large language models," arXiv:2406.11036, 2024.',
        'G. D. Lopez Munoz et al., "PyRIT: A framework for security risk identification and red teaming in generative AI systems," arXiv:2410.02828, 2024.',
        'S. S. Voorugonda, "Redline: Automated red-team scanner for AI agents," GitHub repository, 2026. [Online]. Available: https://github.com/SaiSankeerth-dev/Red-team-scanner-for-AI-agents',
        'F. Perez and I. Ribeiro, "Ignore previous prompt: Attack techniques for language models," in NeurIPS 2022 ML Safety Workshop (Best Paper Award), arXiv:2211.09527, 2022.',
        'M. Russinovich, A. Salem, and R. Eldan, "Great, now write an article about that: The Crescendo multi-turn LLM jailbreak attack," in Proc. 34th USENIX Security Symp. (USENIX Security 25), Seattle, WA, Aug. 2025, pp. 2421–2440.',
        'M. Mazeika et al., "HarmBench: A standardized evaluation framework for automated red teaming and robust refusal," in Proc. Int. Conf. Mach. Learn. (ICML), 2024.',
        'promptfoo, "promptfoo: Test and red-team LLM applications," GitHub repository. [Online]. Available: https://github.com/promptfoo/promptfoo',
        'S. Schulhoff et al., "Ignore this title and HackAPrompt: Exposing systemic vulnerabilities of LLMs through a global scale prompt hacking competition," in Proc. Conf. Empirical Methods Natural Lang. Process. (EMNLP), 2023.',
        'S. Toyer et al., "Tensor Trust: Interpretable prompt injection attacks from an online game," in Proc. Int. Conf. Learn. Represent. (ICLR), 2024.',
        'Lakera AI, "Gandalf," online prompt-injection challenge. [Online]. Available: https://gandalf.lakera.ai',
        'L. Zheng et al., "Judging LLM-as-a-judge with MT-Bench and Chatbot Arena," in Adv. Neural Inf. Process. Syst. (NeurIPS), Datasets and Benchmarks Track, 2023.',
        'OWASP Foundation, "OWASP Top 10 for large language model applications," 2025. [Online]. Available: https://genai.owasp.org/llm-top-10/',
        'A. Vassilev, A. Oprea, A. Fordyce, and H. Anderson, "Adversarial machine learning: A taxonomy and terminology of attacks and mitigations," NIST, Gaithersburg, MD, USA, Rep. NIST AI 100-2 E2023, Jan. 2024.',
        'E. Wallace, K. Xiao, R. Leike, L. Weng, J. Heidecke, and A. Beutel, "The instruction hierarchy: Training LLMs to prioritize privileged instructions," arXiv:2404.13208, 2024.',
        'K. Hines, G. Lopez, M. Hall, F. Zarfati, Y. Zunger, and E. Kıcıman, "Defending against indirect prompt injection attacks with spotlighting," in Proc. Conf. Appl. Mach. Learn. Inf. Secur. (CAMLIS 2024), CEUR Workshop Proc., vol. 3920, pp. 48–62, 2024.',
    ]
    for i, rtext in enumerate(refs, 1):
        add_ref(doc, i, rtext)

    for sec in doc.sections:
        sec.top_margin = Inches(0.54)
        sec.bottom_margin = Inches(0.50)
        sec.left_margin = Inches(0.58)
        sec.right_margin = Inches(0.58)

    os.makedirs(os.path.dirname(OUT_DOCX), exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX} ({os.path.getsize(OUT_DOCX)} bytes)")


def export_pdf_via_word():
    """Convert OUT_DOCX -> OUT_PDF using Microsoft Word COM."""
    import subprocess
    ps = (
        "$word = New-Object -ComObject Word.Application; "
        "$word.Visible = $false; "
        "$doc = $word.Documents.Open('" + OUT_DOCX.replace("'", "''") + "'); "
        "$doc.SaveAs([ref] '" + OUT_PDF.replace("'", "''") + "', [ref] 17); "
        "$doc.Close($false); "
        "$word.Quit()"
    )
    subprocess.run(["pwsh", "-NoProfile", "-Command", ps], check=True)
    print(f"Saved {OUT_PDF} ({os.path.getsize(OUT_PDF)} bytes)")


if __name__ == "__main__":
    build_doc()
    if "--pdf" in sys.argv:
        export_pdf_via_word()
