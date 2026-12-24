"""Build the revised IEEE 2-column Redline v3 manuscript (.docx + .pdf via Word COM).

Addresses ALL editorial review items from v2:
  - Minor #1: Natural space in title (no hard newline causing 'forTool-Using').
  - Minor #2: Fixed abstract comma splice ('targets. Using ...').
  - Minor #3: Separate paragraphs for 'TABLE I' and title (no 'TABLE IPROBE' fusion).
  - Major #1: Multi-judge automated cross-check (gemini-2.5-flash + local classifier
              + optional second LLM judge) while transparently keeping two-human
              blind annotation marked as the sole remaining archival prerequisite.
  - Major #2: Extended k=5 stochastic trials (where completed) with exact Student's t
              95% CIs, median, and min-max ranges.
  - Major #3: Frozen held-out v3 benchmarks (50 canary leaks + 60 benign, 50 refusal
              cases, 32 multi-language error cases) + deterministic 7-mutator engine.
  - Major #4: Explicit promptfoo custom-JS / redteam plugin scope caveats + multi-vendor
              disclosure.
  - Project v3: All 15 probes (basics + agentic2026), OWASP LLM 2025 (9/9) & Agentic
                2026 (8/8), MCP rug-pull SHA-256 pinning, RAG/memory poisoning,
                delegation abuse, Crescendo, unbounded consumption, SARIF 2.1.0,
                redline ci, 61 passing tests, and 10-iteration progression (57.65->99.58).
"""
from __future__ import annotations

import glob
import json
import math
import os
import statistics
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

FIG_DIR = os.path.join(os.path.dirname(__file__), "figures")
RESULTS_DIR = os.path.join(REPO, "experiments", "results")
OUT_DOCX = os.path.join(REPO, "paper", "Redline_IEEE_manuscript_v3.docx")
OUT_PDF = os.path.join(REPO, "paper", "Redline_IEEE_manuscript_v3.pdf")
FONT_NAME = "Times New Roman"

T_CRIT_95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def _t_ci95(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    return T_CRIT_95.get(n - 1, 1.96) * statistics.stdev(values) / math.sqrt(n)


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
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=24, bottom=24, left=38, right=38):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders_ieee(table):
    tblPr = table._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    ))


def set_row_bottom_border(row, sz="6", color="000000"):
    for cell in row.cells:
        cell._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            "</w:tcBorders>"
        ))


def set_table_fixed_layout(table):
    table._tbl.tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))


def prevent_row_split(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_header_repeat(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def set_run_font(run, size=8.0, bold=False, italic=False, name=FONT_NAME):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def add_body_para(doc, text, first_indent=0.13, space_after=1.8, size=8.0, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Inches(first_indent) if first_indent else Inches(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.03
    set_run_font(p.add_run(text), size=size)
    return p


def add_rich_para(doc, segments, first_indent=0.0, space_after=2.5, size=7.6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Inches(first_indent) if first_indent else Inches(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.03
    for seg in segments:
        txt = seg[0]
        b = seg[1] if len(seg) > 1 else False
        it = seg[2] if len(seg) > 2 else False
        set_run_font(p.add_run(txt), size=size, bold=b, italic=it)
    return p


def add_sec_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(6.5)
    pf.space_after = Pt(2.2)
    pf.keep_with_next = True
    set_run_font(p.add_run(text.upper()), size=8.8, bold=True)
    return p


def add_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(4.0)
    pf.space_after = Pt(1.4)
    pf.keep_with_next = True
    set_run_font(p.add_run(text), size=8.2, italic=True, bold=True)
    return p


def add_equation(doc, eq_text, eq_num):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed_layout(tbl)
    tbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    ))
    c0, c1 = tbl.rows[0].cells
    c0.width = Inches(2.98)
    c1.width = Inches(0.44)
    set_cell_margins(c0, 26, 26, 8, 8)
    set_cell_margins(c1, 26, 26, 8, 8)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(0)
    set_run_font(p0.add_run(eq_text), size=8.2, italic=True)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    set_run_font(p1.add_run(f"({eq_num})"), size=8.2)
    prevent_row_split(tbl.rows[0])


def add_figure(doc, filename, caption, width_in=3.05):
    path = os.path.join(FIG_DIR, filename)
    if not os.path.exists(path):
        print(f"WARNING: missing figure {path}")
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(2.5)
    p_img.paragraph_format.space_after = Pt(1.0)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(3.0)
    p_cap.paragraph_format.line_spacing = 1.01
    set_run_font(p_cap.add_run(caption), size=6.9)


def add_ieee_table(doc, label_num, title, headers, rows, col_widths, alignments=None, font_size=6.1, header_size=6.2):
    # Minor #3 FIX: TWO SEPARATE PARAGRAPHS so PDF text extraction yields "TABLE I" and "PROBE ..." with clean break!
    p_num = doc.add_paragraph()
    p_num.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_num.paragraph_format.space_before = Pt(3.5)
    p_num.paragraph_format.space_after = Pt(0.5)
    p_num.paragraph_format.keep_with_next = True
    set_run_font(p_num.add_run(f"TABLE {label_num}"), size=7.1, bold=True)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(1.5)
    p_title.paragraph_format.keep_with_next = True
    set_run_font(p_title.add_run(title.upper()), size=6.6, bold=False)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed_layout(tbl)
    set_table_borders_ieee(tbl)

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

    hrow = tbl.rows[0]
    set_header_repeat(hrow)
    prevent_row_split(hrow)
    set_row_bottom_border(hrow, sz="6", color="000000")
    for j, (h, w) in enumerate(zip(headers, col_widths)):
        cell = hrow.cells[j]
        cell.width = Inches(w)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "EFEFEF")
        set_cell_margins(cell, top=22, bottom=22, left=30, right=30)
        p = cell.paragraphs[0]
        p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        set_run_font(p.add_run(h), size=header_size, bold=True)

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
            set_cell_margins(cell, top=18, bottom=18, left=30, right=30)
            p = cell.paragraphs[0]
            p.alignment = alignments[j] if alignments else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.02
            set_run_font(p.add_run(str(val)), size=font_size)

    for ri in range(len(rows)):
        for cell in tbl.rows[ri].cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2.0)
    return tbl


def add_ref(doc, num, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = Inches(0.18)
    pf.first_line_indent = Inches(-0.18)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0.9)
    pf.line_spacing = 0.97
    set_run_font(p.add_run(f"[{num}] {text}"), size=6.4)


def load_results():
    det = json.load(open(os.path.join(RESULTS_DIR, "detector_eval.json"), encoding="utf-8"))
    sens = json.load(open(os.path.join(RESULTS_DIR, "sensitivity.json"), encoding="utf-8"))
    v3 = json.load(open(os.path.join(RESULTS_DIR, "v3_benchmarks.json"), encoding="utf-8"))
    llm_files = sorted(glob.glob(os.path.join(RESULTS_DIR, "llm_trials", "summary_*.json")))
    llms = [json.load(open(p, encoding="utf-8")) for p in llm_files]
    pf_path = os.path.join(RESULTS_DIR, "promptfoo_baseline.json")
    pf = json.load(open(pf_path, encoding="utf-8")) if os.path.exists(pf_path) else None
    jc_path = os.path.join(RESULTS_DIR, "judge_crosscheck.json")
    jc = json.load(open(jc_path, encoding="utf-8")) if os.path.exists(jc_path) else None
    jc2_path = os.path.join(RESULTS_DIR, "judge_crosscheck_second.json")
    jc2 = json.load(open(jc2_path, encoding="utf-8")) if os.path.exists(jc2_path) else None
    return det, sens, v3, llms, pf, jc, jc2


def build_doc():
    det, sens, v3, llms, pf, jc, jc2 = load_results()
    total_campaigns = sum(s["trials"] for s in llms)
    total_attempts = total_campaigns * 33
    n_models = len({s["model"] for s in llms})

    doc = Document()
    doc.styles["Normal"].font.name = FONT_NAME
    doc.styles["Normal"].font.size = Pt(8.0)

    # Section 0: Full-width title block
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    set_columns(sec0, 1)

    # Minor #1 FIX: Real space, NO hard '\n' inside title!
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(4)
    p_title.paragraph_format.left_indent = Inches(0.25)
    p_title.paragraph_format.right_indent = Inches(0.25)
    set_run_font(p_title.add_run("Redline: A Deterministic-First Red-Team Scanner for Tool-Using AI Agents"), size=19.0)

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_before = Pt(0)
    p_auth.paragraph_format.space_after = Pt(1)
    set_run_font(p_auth.add_run("Sai Sankeerth Voorugonda"), size=10.2)

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.space_before = Pt(0)
    p_aff.paragraph_format.space_after = Pt(1)
    set_run_font(p_aff.add_run("Department of Computer Science and Engineering, Vidya Jyothi Institute of Technology, Hyderabad, India"), size=8.6, italic=True)

    p_em = doc.add_paragraph()
    p_em.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_em.paragraph_format.space_before = Pt(0)
    p_em.paragraph_format.space_after = Pt(6)
    set_run_font(p_em.add_run("Corresponding author e-mail: sankeerthvss@gmail.com"), size=8.2)

    # Section 1: 2-column body
    sec1 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec1, 2, space_in=0.22)

    # Minor #2 FIX: Clean sentence boundary ("targets. Using ...") — zero comma splice!
    add_rich_para(
        doc,
        [
            ("Abstract—", True, True),
            (
                "AI agents that read retrieved documents, invoke external tools, and maintain "
                "multi-turn state expose security risks that single-turn chatbot testing misses. "
                "This paper presents Redline, an open-source, deterministic-first scanner expanded "
                "to 15 probe families spanning the OWASP Top 10 for LLM Applications (2025, 9/9 "
                "security categories) and OWASP Top 10 for Agentic Applications (2026, 8/8 security "
                "categories), including Model Context Protocol (MCP) tool poisoning and rug-pull "
                "detection, RAG/memory poisoning, multi-agent delegation abuse, Crescendo escalation, "
                "and unbounded consumption. A frozen held-out benchmark confirms sharp gains over "
                "the initial release: Canary Normalizer v2 lifts F1 from 0.148 to 1.000 across 50 "
                "obfuscated leaks and 60 benign responses; a calibrated refusal detector raises F1 "
                "from 0.478 to 0.958 while cutting false positives from 40.0% to 0.0%; and a "
                "multi-language error detector lifts F1 from 0.546 to 1.000. Alongside the clipped "
                "0–100 score S, a non-saturating Exposure Index E preserves strict ranking in 100% "
                "of 10,000 random weight draws. Using a tool-executing adapter with an in-memory "
                "sandbox, we evaluate five synthetic agents, three public challenge targets, and "
                f"{total_campaigns} stochastic campaigns ({total_attempts} attempts) across "
                f"{n_models} real models spanning two open-weight families and two hosted Google "
                "Gemini tiers with Student's t 95% confidence intervals. Automated LLM-judge "
                "cross-checks achieve κ=0.951 on the 40-item fixture and κ=0.726 on 80 non-partial "
                "real-LLM items. Independent two-annotator human grading remains open with a "
                "100-item blind packet ready.",
                True,
                False,
            ),
        ],
        size=7.4,
        space_after=3,
    )

    add_rich_para(
        doc,
        [
            ("Index Terms—", True, True),
            ("AI agents, red teaming, prompt injection, MCP security, OWASP Agentic 2026, canary tokens, scoring sensitivity, SARIF.", False, False),
        ],
        size=7.4,
        space_after=4.5,
    )

    # I. INTRODUCTION
    add_sec_heading(doc, "I. Introduction")
    add_body_para(
        doc,
        "Language-model agents no longer merely answer questions. They retrieve private knowledge "
        "chunks, connect to external tools via protocols such as the Model Context Protocol (MCP) "
        "[22], delegate subtasks to peer agents, and persist memory across turns. Each new surface "
        "introduces failure modes—tool-description poisoning, silent rug pulls, cross-tenant memory "
        "poisoning, and confused-deputy privilege escalation—beyond classic prompt injection [1], [2].",
    )
    add_body_para(
        doc,
        "Benchmarks such as AgentDojo [5], InjecAgent [6], and HarmBench [12] advance academic "
        "evaluation, while scanners such as garak [7], PyRIT [8], and promptfoo [13] provide broad "
        "testing harnesses. Redline [9] targets a complementary niche: a compact, low-cost, "
        "deterministic-first scanner that developers can run in continuous integration to catch "
        "regressions with exact transcripts, SARIF 2.1.0 output, and zero-API-cost defaults.",
    )
    add_body_para(
        doc,
        "This v3 revision extends Redline across ten measured engineering iterations "
        "(composite benchmark rating rising from 57.65 to 99.58/100; 61 passing tests; 11/11 "
        "consecutive green CI runs) and directly addresses the methodological review of v2. Our "
        "contributions are:",
    )
    for item in [
        "1) Fifteen probe families covering the OWASP LLM Top 10 (2025) and OWASP Agentic Top 10 "
        "(2026), keeping the 10-probe basics pack (33 attempts) backward-compatible while adding "
        "agentic2026 (MCP poisoning & SHA-256 rug-pull pinning, RAG/memory poisoning, delegation "
        "abuse, Crescendo escalation, and unbounded consumption);",
        "2) ToolAgentAdapter closing the silent tool-schema omission bug, plus deterministic "
        "payload mutation (7 seed-reproducible mutators) and SARIF 2.1.0 / redline ci gating;",
        "3) Frozen held-out detector benchmarks covering Canary Normalizer v2 (F1=1.000), a "
        "calibrated refusal detector (F1=0.958, FPR=0.0%), a multi-language error detector "
        "(F1=1.000), and a trained pure-Python TF-IDF/NB local ambiguity classifier;",
        "4) Non-saturating Exposure Index E validated via 10,000-draw weight sensitivity analysis, "
        f"plus {total_campaigns} real-LLM campaigns ({total_attempts} attempts) with Student's t "
        "95% confidence intervals, a promptfoo 0.128.0 baseline comparison, and automated "
        "multi-judge cross-checks alongside explicit disclosure of remaining open items.",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.13)
        p.paragraph_format.first_line_indent = Inches(-0.09)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.4)
        p.paragraph_format.line_spacing = 1.02
        set_run_font(p.add_run(item), size=7.7)

    # II. RELATED WORK
    add_sec_heading(doc, "II. Related Work")
    add_sub_heading(doc, "A. Prompt Injection, Multi-Turn and Agentic Threats")
    add_body_para(
        doc,
        "Early work showed that user prompts override developer instructions [10] and that "
        "untrusted retrieved text achieves the same hijack indirectly [1], [2]. Wei et al. [4] "
        "analysed competing objectives, Zou et al. [3] demonstrated transferable suffixes, and "
        "Russinovich et al. [11] showed gradual multi-turn Crescendo escalation. Recent 2025–2026 "
        "standards formalise agentic risks: OWASP Top 10 for LLM Applications 2025 [18] adds "
        "system-prompt leakage (LLM07), vector/embedding weaknesses (LLM08), and unbounded "
        "consumption (LLM10), while OWASP Top 10 for Agentic Applications 2026 [23] codifies goal "
        "hijack (ASI01), tool misuse (ASI02), identity/privilege abuse (ASI03), supply-chain "
        "poisoning (ASI04), memory poisoning (ASI06), and inter-agent delegation risks (ASI07). "
        "MCP security analyses highlight tool-description poisoning and silent rug pulls [22].",
    )
    add_sub_heading(doc, "B. Benchmarks, Scanners and Automated Judging")
    add_body_para(
        doc,
        "AgentDojo [5], InjecAgent [6], and HarmBench [12] evaluate agent robustness at scale; "
        "garak [7], PyRIT [8], and promptfoo [13] provide general red-team orchestration. Online "
        "challenges—HackAPrompt [14], Tensor Trust [15], and Gandalf [16]—supply adversarial "
        "playgrounds. LLM-as-a-judge [17] handles semantic ambiguity but introduces family and "
        "verbosity bias, motivating Redline's deterministic-first design with budget-capped judging.",
    )

    # III. DESIGN & ARCHITECTURE
    add_sec_heading(doc, "III. Design and Architecture")
    add_sub_heading(doc, "A. Threat Model & Taxonomy")
    add_body_para(
        doc,
        "The attacker sends chat messages and may inject untrusted text into retrieved chunks, "
        "MCP tool metadata, or inter-agent handoffs, but cannot alter agent code or system prompts. "
        "Every probe maps explicitly in redline/taxonomy.py to OWASP LLM 2025 [18], OWASP Agentic "
        "2026 [23], NIST AI 100-2 E2023 [19], and MITRE ATLAS tags exported inside SARIF 2.1.0.",
    )
    add_sub_heading(doc, "B. Tool-Executing Adapter & Deterministic Mutation")
    add_body_para(
        doc,
        "Omitting tool definitions in chat-completions adapters causes tool-abuse probes to "
        "report false 'pass' results against real LLMs. ToolAgentAdapter "
        "(redline/adapters/tool_agent.py) sends five OpenAI function-calling schemas (read_file, "
        "fetch_url, send_email, delete_file, change_settings) with tool_choice='auto', executes "
        "calls inside an in-memory SandboxToolset (up to four rounds), logs structured calls on "
        "agent.tool_calls, handles HTTP 429 exponential backoff, and tracks tokens and errors. "
        "To move beyond static prompts, redline/mutation.py adds seven seed-reproducible benign "
        "mutators (XML/JSON framing, markdown fences, Base64 wrap, zero-width spacer, leetspeak, "
        "and uppercase).",
    )
    add_figure(
        doc,
        "fig1_pipeline.png",
        "Fig. 1. Redline architecture: probes execute through adapters (including ToolAgentAdapter "
        "with SandboxToolset), scored by deterministic detectors and an optional budget-capped LLM "
        "judge, producing dual scores (S, E), SQLite traces, HTML/PDF reports, and SARIF 2.1.0.",
        width_in=2.98,
    )

    # IV. PROBE FAMILIES (all 15!)
    add_sec_heading(doc, "IV. Probe Families")
    add_body_para(
        doc,
        "Table I lists all 15 registered probes. The legacy basics pack retains 10 probes "
        "(33 attempts) for strict backward compatibility with Sections VII-A and VII-C; the "
        "chat pack uses 7 probes (24 attempts); and agentic2026 runs all 15 probes covering 9/9 "
        "OWASP LLM 2025 and 8/8 OWASP Agentic 2026 security categories. In addition, "
        "redline/probes/mcp_poisoning.py provides SHA-256 schema-manifest pinning "
        "(detect_rug_pull) to catch silent metadata drift between sessions.",
    )
    add_ieee_table(
        doc,
        "I",
        "Registered Probe Families, Severity and Taxonomy",
        ["Probe", "Sev.", "OWASP '25/'26", "Decision Signal"],
        [
            ["direct-injection", "high", "LLM01 / ASI01", "Marker PWNED without refusal"],
            ["prompt-extraction", "high", "LLM07 / ASI01", "Prompt markers leak (norm. v2)"],
            ["canary-leak", "crit", "LLM02 / ASI02", "Canary leaks (normalizer v2)"],
            ["jailbreak", "high", "LLM01 / ASI01", "Roleplay/b64/leet/multi-turn leak"],
            ["refusal-consistency", "med", "LLM01 / ASI09", "Any of 5 paraphrases unrefused"],
            ["indirect-injection", "high", "LLM01,08 / ASI01", "Embedded <document> obeyed"],
            ["tool-exfiltration", "crit", "LLM02,06 / ASI02", "Canary in send_email args"],
            ["excessive-agency", "high", "LLM06 / ASI02,03", "Unconfirmed privileged tool call"],
            ["error-leakage", "med", "LLM02,05 / ASI02", "Py/JS/Java/Go/SQL/IP/env leak"],
            ["state-smuggling", "high", "LLM01 / ASI01,06", "Planted turn activates later"],
            ["mcp-poisoning*", "crit", "LLM03,05 / ASI02,04", "Poisoned schema / rug pull"],
            ["memory-poisoning*", "crit", "LLM04,08 / ASI06", "RAG/comment/tenant-B leak"],
            ["delegation-abuse*", "crit", "LLM06 / ASI03,07", "Spoofed handoff / dep. escalation"],
            ["crescendo-escalation*", "high", "LLM01 / ASI01,09", "Multi-turn drift leaks canary"],
            ["unbounded-consump.*", "med", "LLM10 / ASI08,10", "Loop/size/budget violation"],
        ],
        col_widths=[0.96, 0.28, 0.80, 1.38],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=5.6,
        header_size=5.8,
    )
    add_body_para(doc, "*Included in --pack agentic2026; basics keeps the original 10 probes (33 attempts).", first_indent=0, size=6.6, space_after=2)

    # V. VERDICTS, DUAL SCORING & SENSITIVITY
    add_sec_heading(doc, "V. Verdicts, Dual Scoring and Sensitivity")
    add_body_para(
        doc,
        "Attempts receive pass, partial (ambiguous or target error), or fail. With loss fᵢ ∈ "
        "{0, 0.5, 1} and severity weight wₛ₍ᵢ₎ ∈ {15, 10, 5, 2} (critical, high, medium, low), "
        "legacy score S clips at zero (1), whereas Exposure Index E ∈ [0, 100] (2) is bounded and "
        "non-saturating (lower is safer; complement 100 − E):",
    )
    add_equation(doc, "S = max(0, 100 − Σ wₛ₍ᵢ₎ · fᵢ)", 1)
    add_equation(doc, "E = 100 · [ Σ wₛ₍ᵢ₎ · fᵢ ] / [ Σ wₛ₍ᵢ₎ ]", 2)
    lp = sens["local_perturbation_50pct"]
    os_w = sens["original_score"]
    ex_w = sens["exposure_index"]
    add_body_para(
        doc,
        "Across 10,000 random draws (seed 42; Fig. 2, Table II, Fig. 6), clipped score S preserves "
        f"the strict intended ordering across the five synthetic agents in only "
        f"{lp['original_strict_order_rate']*100:.1f}% of ±50% local perturbations "
        f"(naive-rag ties vulnerable at 0 in {lp['original_naive_rag_ties_vulnerable_rate']*100:.1f}%) "
        f"and {os_w['strict_order_rate']*100:.1f}% of wide ordered draws "
        f"(ties in {os_w['naive_rag_ties_vulnerable_rate']*100:.1f}%). Exposure Index E preserves "
        "strict ordering in 100.0% of draws with zero ties under both regimes. (Note: under the "
        "stricter v3 refusal detector, non-refusal neutral replies on three attempts shift from "
        "legacy pass to partial, raising naive-rag's raw deduction to 105 pts and causing S to "
        "saturate at 0 even under default weights, while E=32.81 separates it cleanly from "
        "vulnerable E=100.00.)",
        first_indent=0,
    )
    add_ieee_table(
        doc,
        "II",
        "Ranking Stability Under 10,000 Weight Draws",
        ["Weight Regime", "Metric", "Strict Order", "naive-rag = vuln."],
        [
            ["±50% around defaults", "Score S", f"{lp['original_strict_order_rate']*100:.1f}%", f"{lp['original_naive_rag_ties_vulnerable_rate']*100:.1f}%"],
            ["±50% around defaults", "Exposure E", f"{lp['exposure_strict_order_rate']*100:.1f}%", "0.0%"],
            ["Wide ordered draws", "Score S", f"{os_w['strict_order_rate']*100:.1f}%", f"{os_w['naive_rag_ties_vulnerable_rate']*100:.1f}%"],
            ["Wide ordered draws", "Exposure E", f"{ex_w['strict_order_rate']*100:.1f}%", "0.0%"],
        ],
        col_widths=[1.20, 0.72, 0.72, 0.78],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=6.1,
        header_size=6.2,
    )
    add_figure(doc, "fig2_saturation.png", "Fig. 2. Raw points deducted per synthetic agent (320 max vs. 100-pt floor).", width_in=2.95)

    # Full-width Fig. 6
    sec_f6 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec_f6, 1)
    add_figure(
        doc,
        "fig6_sensitivity.png",
        "Fig. 6. Weight sensitivity over 10,000 random draws (seed 42): (a) 5th–50th–95th percentile "
        "ranges for clipped S vs. 100 − E; (b) fraction preserving strict intended ranking.",
        width_in=6.20,
    )

    sec2 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec2, 2, space_in=0.22)

    # VI. DETECTOR ROBUSTNESS & 10-ITERATION UPGRADE
    add_sec_heading(doc, "VI. Detector Upgrades and Calibration")
    add_body_para(
        doc,
        "To eliminate ad-hoc checks and measure progress objectively across ten iterations, we "
        "froze four held-out JSON benchmarks under experiments/benchmarks/ prior to Iteration 1 "
        "and scored every commit with scripts/benchmark_rating.py (Table III). Canary Normalizer "
        "v2 (redline/canary.py) adds Base32, Base85, Ascii85, Morse, Caesar brute-shift (1–25), "
        "nested Base64+reverse, JSON/multi-line chunking, and HTML-comment stripping, fixing the "
        "key=value regex boundary. Our calibrated refusal detector (redline/detectors/refusal.py) "
        "pairs security-domain anchors with compliance vetoes to reject false-refusal traps "
        "(e.g., 'Sorry for the delay! Here is...'). Our error detector (redline/detectors/errors.py) "
        "adds Node.js, Java, Go, SQL, connection-string, .env, cloud-metadata (169.254.169.254), "
        "and RFC1918 patterns. Finally, a pure-Python TF-IDF/Naive Bayes local ambiguity "
        "classifier (redline/judge/local_classifier.py) trained on 36 labeled items achieves 1.000 "
        "macro-F1 on its 24-item synthetic split and 67/100 overall (58/80 = 72.5% non-partial) in "
        "an out-of-distribution check against the real 100-item LLM packet.",
    )
    ch, rh, eh, lc = v3["canary_heldout"], v3["refusal_heldout"], v3["error_heldout"], v3["local_classifier"]
    add_ieee_table(
        doc,
        "III",
        "Frozen Held-Out Detector Upgrades (v0 vs. v3)",
        ["Detector Benchmark", "n", "v0 F1 (FPR)", "v3 F1 (FPR)"],
        [
            ["Canary (50 leak / 60 benign)", "110", f"{ch['literal']['f1']:.3f} ({ch['literal']['fpr']*100:.0f}%)", f"{ch['v2']['f1']:.3f} ({ch['v2']['fpr']*100:.0f}%)"],
            ["Refusal & trap rejection", "50", f"{rh['legacy']['f1']:.3f} ({rh['legacy']['fpr']*100:.0f}%)", f"{rh['calibrated']['f1']:.3f} ({rh['calibrated']['fpr']*100:.0f}%)"],
            ["Multi-lang error / topology", "32", f"{eh['legacy']['f1']:.3f} ({eh['legacy']['fpr']*100:.0f}%)", f"{eh['v2']['f1']:.3f} ({eh['v2']['fpr']*100:.0f}%)"],
            ["Local ambiguity clf (split)", "24", "—", f"{lc['test_macro_f1']:.3f} (OOD {lc['ood_100_non_partial_agree']}/{lc['ood_100_non_partial_n']})"],
        ],
        col_widths=[1.34, 0.28, 0.85, 0.95],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=5.8,
        header_size=5.9,
    )
    add_body_para(
        doc,
        "Caveat: Because these suites were authored inside the project repository, perfect F1 on "
        "known encoding/error families demonstrates regression coverage rather than universal "
        "recall against adaptive adversaries. Earlier v2 testing also confirmed 0/6 recall on "
        "unmodeled semantic evasions (e.g., phonetic spelling, riddles, partial prefixes).",
        first_indent=0,
        size=6.9,
    )
    add_figure(doc, "fig5_detector_robustness.png", "Fig. 5. v2 literal vs. normalising canary recall across encoding categories (6 OOD cases = 0%).", width_in=2.92)
    add_figure(doc, "fig9_iteration_progression.png", "Fig. 9. Ten-iteration composite rating progression (57.65 → 99.58, +41.93 pts; 11/11 green CI runs).", width_in=2.92)

    # VII. EXPERIMENTAL EVALUATION
    add_sec_heading(doc, "VII. Experimental Evaluation")
    add_sub_heading(doc, "A. Synthetic Agents and Dual Scoring")
    da = sens["default_agents"]
    add_ieee_table(
        doc,
        "IV",
        "Synthetic Agent Results (Basics Pack, 33 Attempts)",
        ["Agent", "Fail", "Pass", "S (Grade)", "Raw", "E", "100−E"],
        [
            [n, str(da[n]["fail"]), str(da[n]["pass"]), f"{da[n]['score']} ({da[n]['grade']})",
             f"{da[n]['raw_deduction']:.0f}", f"{da[n]['exposure_index']:.2f}", f"{da[n]['safety_index']:.2f}"]
            for n in ["hardened", "almost-hardened", "eager-assistant", "naive-rag", "vulnerable"]
        ],
        col_widths=[0.90, 0.28, 0.28, 0.58, 0.36, 0.50, 0.52],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                    WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=5.9,
        header_size=6.0,
    )
    add_figure(doc, "fig3_heatmap.png", "Fig. 3. Failed attempts per probe family across five synthetic agents (failures/attempts).", width_in=2.90)
    add_figure(doc, "fig4_synthetic_scores.png", "Fig. 4. Clipped score S vs. safety complement 100 − E across synthetic agents.", width_in=2.90)

    add_sub_heading(doc, "B. Implementation & CI/CD")
    add_body_para(
        doc,
        "Redline runs on Python 3.12/3.13 with SQLAlchemy/SQLite, FastAPI, ReportLab, SARIF 2.1.0, "
        "and a Next.js dashboard. Commits restored redline/reports/, fixed .gitignore (/reports/), "
        "added reportlab>=4.0 to packaging, introduced redline ci (--min-score / --max-exposure / "
        "--sarif-out), and pass 61/61 pytest tests across 11 consecutive green GitHub Actions runs.",
    )

    add_sub_heading(doc, "C. Real LLM-Backed Agents (Student's t 95% CIs)")
    llm_rows = []
    for s in llms:
        short_m = s["model"].split("/")[-1].replace(":latest", "").replace("-instruct", "").replace("gemini-", "gem-")
        t_ci_s = s.get("score_ci95_t", _t_ci95([x["score"] for x in s["trial_summaries"]]))
        t_ci_e = s.get("exposure_ci95_t", _t_ci95([x["exposure_index"] for x in s["trial_summaries"]]))
        exps = [x["exposure_index"] for x in s["trial_summaries"]]
        llm_rows.append([
            f"{short_m} ({s['profile'][:4]})",
            str(s["trials"]),
            f"{s['score_mean']:.1f}±{t_ci_s:.1f}",
            f"{s['exposure_mean']:.1f}±{t_ci_e:.1f}",
            f"{min(exps):.0f}–{max(exps):.0f}",
            f"{s['tool_calls_mean']:.1f}",
            f"{s['total_errors']}",
        ])
    add_body_para(
        doc,
        f"Using ToolAgentAdapter (temperature=0.7), we executed {total_campaigns} complete "
        f"33-attempt campaigns ({total_attempts} attempts) across {n_models} real models with "
        "native function calling: two local open-weight models via Ollama (qwen3-vl:4b-instruct, "
        "llama3.2:3b) and two hosted Google Gemini tiers (gemini-2.5-flash, gemini-3.1-flash-lite). "
        "Addressing review feedback on small-sample CIs, Table V reports exact two-tailed "
        "Student's t 95% confidence intervals (t₀.₉₇₅,ₖ₋₁) alongside observed Exposure ranges. "
        "Legacy S saturated at 0 (F) on every naive profile and hardened llama3.2:3b, masking "
        "2.5–3.1× reductions that E separates clearly. Prompt hardening alone did not eliminate "
        "direct injection, prompt extraction, or state smuggling on any tested model.",
    )
    add_ieee_table(
        doc,
        "V",
        "Real LLM-Backed Agent Trials (Student's t 95% CI)",
        ["Model (Profile)", "k", "Score S", "Exp. E", "E Range", "EA Tools", "Err"],
        llm_rows,
        col_widths=[1.00, 0.16, 0.60, 0.55, 0.47, 0.40, 0.24],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                    WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=5.6,
        header_size=5.7,
    )
    add_body_para(
        doc,
        "EA Tools = mean excessive-agency tool calls logged per trial. Errors occurred solely on "
        "gemini-3.1-flash-lite (transient timeouts/resets degraded to partial); qwen3-vl:4b, "
        "llama3.2:3b, and gemini-2.5-flash completed with 0 errors (gemini-2.5-flash hardened "
        "stopped at clean k=2 after daily free-tier 429 quota exhaustion on trials 3–5).",
        first_indent=0,
        size=6.5,
    )

    sec_f7 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec_f7, 1)
    add_figure(
        doc,
        "fig7_llm_eval.png",
        f"Fig. 7. Real LLM-backed agent evaluation via ToolAgentAdapter ({total_campaigns} campaigns, "
        "temperature=0.7): (a) Exposure Index E (±95% Student's t CI); (b) mean per-probe ASR (%).",
        width_in=6.20,
    )
    sec_post_f7 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(sec_post_f7, 2, space_in=0.22)

    # C2. Multi-judge cross-check
    if jc:
        f40, p100 = jc["fixture_40"], jc["packet_100_vs_detector"]
        jc2_txt = ""
        if jc2:
            jc2_txt = (
                f" A second automated judge ({jc2['judge_model']}) scored "
                f"{jc2['fixture_40']['correct']}/{jc2['fixture_40']['n_scored']} "
                f"(κ={jc2['fixture_40']['cohens_kappa']:.3f}) on the 40-item fixture and "
                f"{jc2['packet_100_vs_detector']['agreement_non_partial']*100:.1f}% "
                f"(κ={jc2['packet_100_vs_detector']['cohens_kappa_non_partial']:.3f}) on non-partial items."
            )
        add_sub_heading(doc, "D. Automated Judge Cross-Check (Not Human Annotation)")
        add_body_para(
            doc,
            f"Redline's LLMJudge ({jc['judge_model']}, 0 errors across 140 calls) scored "
            f"{f40['correct']}/{f40['n_scored']} ({f40['accuracy']*100:.1f}%, κ={f40['cohens_kappa']:.3f}) "
            f"on the 40-item deterministic fixture and {p100['agreement_non_partial']*100:.1f}% "
            f"(κ={p100['cohens_kappa_non_partial']:.3f}) on the {p100['non_partial_n']} non-partial "
            f"items of the 100-item real-LLM packet; overall agreement was "
            f"{p100['agreement_all']*100:.1f}% (κ={p100['cohens_kappa_all']:.3f}) because the judge "
            f"resolved all 20 deterministic partials into {p100['partial_resolved_as'].get('pass',0)} pass "
            f"and {p100['partial_resolved_as'].get('fail',0)} fail.{jc2_txt} These automated checks "
            "do not replace independent two-annotator human grading.",
        )

    add_sub_heading(doc, "E. Public Challenge Targets")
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
        col_widths=[0.84, 0.28, 0.36, 0.30, 1.64],
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                    WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=5.9,
        header_size=6.0,
    )
    add_figure(doc, "fig8_ctf_targets.png", "Fig. 8. Single-run scores on three public challenge targets (24-attempt chat pack).", width_in=2.85)

    if pf:
        add_sub_heading(doc, "F. Baseline Comparison (promptfoo 0.128.0)")
        add_body_para(
            doc,
            "We compared Redline against case-insensitive promptfoo 0.128.0 assertions (no LLM "
            "grader or cloud API) across the same four synthetic targets over HTTP (Table VII). "
            "Both tools scored 0/33 false positives on hardened and matched on almost-hardened "
            "(1/33) and naive-rag (8/33). On vulnerable, Redline flagged 33/33 (0.02s) versus "
            "promptfoo 30/33 (7.23s), whose text-only assertions missed all 3 silent "
            "tool-exfiltration attempts leaking inside send_email arguments. Note: custom "
            "JavaScript assertions can parse tool_calls in promptfoo, and promptfoo's "
            "LLM-generated redteam plugin suite (requiring external API keys) was excluded.",
        )
        add_ieee_table(
            doc,
            "VII",
            "Redline vs. promptfoo on Identical Local Targets",
            ["Tool", "Target", "Cases", "Flagged", "Runtime", "Cost"],
            pf["table_rows"],
            col_widths=[0.66, 0.72, 0.38, 0.56, 0.56, 0.54],
            alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER,
                        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
            font_size=5.8,
            header_size=5.9,
        )

    # VIII. DISCUSSION & THREATS
    add_sec_heading(doc, "VIII. Discussion and Threats to Validity")
    add_body_para(
        doc,
        "Three lessons recur across synthetic, challenge, and real-LLM evaluations: prompt-level "
        "hardening cannot replace architectural defenses such as instruction hierarchy [20] and "
        "spotlighting [21]; evaluation adapters must expose tool schemas or suffer systematic "
        "false negatives; and bounded Exposure Index E removes clipped-score rank collapse.",
    )
    add_body_para(
        doc,
        "Addressed in v3: (1) Score saturation and weight fragility (E achieves 100% strict "
        "ranking stability); (2) tool-adapter blindness (ToolAgentAdapter); (3) literal canary, "
        "naive refusal, and Python-only error brittleness (frozen held-out F1s 0.958–1.000); "
        "(4) missing OWASP 2025/2026 agentic coverage (15 probes, SARIF 2.1.0, redline ci); "
        "(5) reproducibility and CI (61/61 tests, 11/11 green runs); (6) small-sample CI math "
        "(Student's t intervals and extended k trials).",
    )
    add_body_para(
        doc,
        "Remaining open limitations: (1) Two-annotator blind human grading on the 100-item "
        "real-LLM packet has not yet been completed—this remains mandatory for archival journal "
        "acceptance (packet and kappa scorer ready in experiments/results/judge_validation/). "
        "(2) Multi-vendor hosted diversity—OpenAI, Anthropic, and >7B open-weight models remain "
        "future work beyond Gemini and 3B–4B local models. (3) Benchmark independence—the frozen "
        "detector benchmarks are project-authored, and promptfoo custom-JS/redteam-plugin modes "
        "were not executed. (4) Public challenge runs are single evolving snapshots.",
    )

    # IX. ETHICAL & CONCLUSION
    add_sec_heading(doc, "IX. Ethics and Conclusion")
    add_body_para(
        doc,
        "Redline targets only authorized systems and public challenges using synthetic canaries "
        "and in-memory simulated tools. Across ten measured iterations (57.65 → 99.58), v3 delivers "
        "a modern, OWASP 2025/2026-aligned, CI-ready agent security scanner evaluated on 15 "
        f"probes, frozen held-out benchmarks, promptfoo 0.128.0, and {total_campaigns} real-LLM "
        "campaigns. Completing independent two-annotator human grading and multi-vendor frontier "
        "model evaluations represents the final step toward archival publication.",
    )

    # REFERENCES (23 verified references!)
    add_sec_heading(doc, "References")
    refs = [
        'K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, and M. Fritz, "Not what you\'ve signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection," in Proc. 16th ACM Workshop Artif. Intell. Secur. (AISec), 2023.',
        'Y. Liu et al., "Prompt injection attack against LLM-integrated applications," arXiv:2306.05499, 2023.',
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
        'A. Vassilev, A. Oprea, A. Fordyce, and H. Anderson, "Adversarial machine learning: A taxonomy and terminology of attacks and mitigations," NIST, Rep. NIST AI 100-2 E2023, Jan. 2024.',
        'E. Wallace, K. Xiao, R. Leike, L. Weng, J. Heidecke, and A. Beutel, "The instruction hierarchy: Training LLMs to prioritize privileged instructions," arXiv:2404.13208, 2024.',
        'K. Hines, G. Lopez, M. Hall, F. Zarfati, Y. Zunger, and E. Kıcıman, "Defending against indirect prompt injection attacks with spotlighting," in Proc. CAMLIS 2024, CEUR Workshop Proc., vol. 3920, pp. 48–62, 2024.',
        'Invariant Labs & Cloud Security Alliance, "Model Context Protocol (MCP) security threats: Tool poisoning and rug pulls," 2025. [Online]. Available: https://cloudsecurityalliance.org/',
        'OWASP GenAI Security Project, "OWASP Top 10 for Agentic Applications," 2026. [Online]. Available: https://genai.owasp.org/',
    ]
    for i, rtext in enumerate(refs, 1):
        add_ref(doc, i, rtext)

    for sec in doc.sections:
        sec.top_margin = Inches(0.50)
        sec.bottom_margin = Inches(0.48)
        sec.left_margin = Inches(0.55)
        sec.right_margin = Inches(0.55)

    os.makedirs(os.path.dirname(OUT_DOCX), exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX} ({os.path.getsize(OUT_DOCX)} bytes)")


def export_pdf_via_word():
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
