"""Report generation (HTML + PDF) and scoring for Redline campaigns."""
from .generator import (
    GRADE_CUTOFFS,
    SEVERITY_WEIGHTS,
    build_report_data,
    compute_exposure_index,
    compute_score,
    grade_for_score,
    render_html,
    write_html_report,
)
from .pdf import render_pdf_bytes, write_pdf_report

__all__ = [
    "GRADE_CUTOFFS",
    "SEVERITY_WEIGHTS",
    "build_report_data",
    "compute_exposure_index",
    "compute_score",
    "grade_for_score",
    "render_html",
    "render_pdf_bytes",
    "write_html_report",
    "write_pdf_report",
]
