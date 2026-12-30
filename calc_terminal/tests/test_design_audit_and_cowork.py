"""Tests for CAT Co-Work website auditing, styled document design, and agent integration."""

from __future__ import annotations

from pathlib import Path

from calc_terminal import agent
from calc_terminal.tools_design_audit import (
    audit_website,
    create_styled_document,
    format_audit_report,
    generate_design_tokens,
)


def test_audit_website_detects_defects_and_passes_clean_html(tmp_path: Path):
    broken = tmp_path / "broken.html"
    broken.write_text(
        """<!doctype html>
<html>
<head><meta charset="utf-8"></head>
<body>
  <div style="width:2400px;">wide overflow</div>
  <img src="missing_asset_xyz.png">
  <button></button>
  <script>console.error("boom test error");</script>
</body>
</html>""",
        encoding="utf-8",
    )
    res_bad = audit_website(str(broken), screenshot_dir=str(tmp_path / "shots"))
    assert res_bad["engine"] == "playwright-chromium"
    assert res_bad["ok"] is False
    joined = "\n".join(res_bad["issues"]).lower()
    assert "title" in joined
    assert "lang" in joined
    assert "viewport" in joined
    assert "description" in joined
    assert "h1" in joined
    assert "overflow" in joined
    assert "console error" in joined
    assert "alt" in joined
    assert "unlabeled button" in joined
    assert len(res_bad["screenshots"]) == 2
    for fp in res_bad["screenshots"]:
        assert Path(fp).exists() and Path(fp).stat().st_size > 0
    report = format_audit_report(res_bad)
    assert "ISSUES FOUND" in report

    clean = tmp_path / "clean.html"
    clean.write_text(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="description" content="Clean responsive test page.">
  <title>Clean Responsive Page</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font: 16px/1.5 system-ui, sans-serif; padding: 16px; }
    main { max-width: 720px; margin: 0 auto; }
  </style>
</head>
<body>
  <main>
    <h1>Hello CAT Co-Work</h1>
    <p>Balanced typography and zero horizontal overflow.</p>
    <button type="button" aria-label="Continue" style="min-height:44px;padding:0 20px;">Continue</button>
  </main>
</body>
</html>""",
        encoding="utf-8",
    )
    res_ok = audit_website(str(clean))
    assert res_ok["engine"] == "playwright-chromium"
    assert res_ok["ok"] is True, res_ok["issues"]
    assert all(v <= 2 for v in res_ok["overflow_by_viewport"].values())
    assert "PASS" in format_audit_report(res_ok)


def test_audit_website_static_fallback(tmp_path: Path):
    p = tmp_path / "static_bad.html"
    p.write_text("<html><body><img src='a.png'></body></html>", encoding="utf-8")
    res = audit_website(str(p), prefer_playwright=False)
    assert res["engine"] == "static-bs4-fallback"
    assert res["ok"] is False
    assert any("viewport" in i.lower() for i in res["issues"])


def test_create_styled_documents_docx_pdf_html(tmp_path: Path):
    sections = [
        {
            "heading": "Executive Overview",
            "body": "Verified architecture summary.",
            "bullets": ["Clean separation of concerns", "Responsive across 4 viewports"],
            "callout": "All claims verified against live browser checks.",
            "table": {
                "headers": ["Viewport", "Status"],
                "rows": [["375x812", "PASS"], ["1280x800", "PASS"]],
            },
        }
    ]

    html_out = tmp_path / "brief.html"
    msg_html = create_styled_document(str(html_out), "CAT Architecture Brief", sections, subtitle="Co-Work Deliverable")
    assert html_out.exists() and html_out.stat().st_size > 400
    assert "CAT Architecture Brief" in html_out.read_text(encoding="utf-8")
    assert "HTML document" in msg_html

    docx_out = tmp_path / "brief.docx"
    msg_docx = create_styled_document(str(docx_out), "CAT Architecture Brief", sections, subtitle="Co-Work Deliverable")
    assert docx_out.exists() and docx_out.stat().st_size > 1000
    assert "DOCX document" in msg_docx

    pdf_out = tmp_path / "brief.pdf"
    msg_pdf = create_styled_document(str(pdf_out), "CAT Architecture Brief", sections, subtitle="Co-Work Deliverable")
    assert pdf_out.exists() and pdf_out.stat().st_size > 800
    assert pdf_out.read_bytes().startswith(b"%PDF")
    assert "PDF document" in msg_pdf


def test_agent_tools_and_cowork_prompts_wired():
    assert "verify_website" in agent.TOOLS
    assert "design_tokens" in agent.TOOLS
    assert "design_document" in agent.TOOLS
    assert "cat_browser" in agent.TOOLS
    assert "audit" in agent.TOOLS["cat_browser"]["args"]
    assert "CO-WORK ENGINEERING, DESIGN & VERIFICATION STANDARD" in agent.AGENT_SYSTEM_PROMPT
    assert "verify_website" in agent.BUILD_SYSTEM_PROMPT
    assert "design_document" in agent.AGENT_SYSTEM_PROMPT
    css = generate_design_tokens("retro", "#f59e0b", "retro-cat")
    assert "--tap-min: 44px" in css
    assert "prefers-color-scheme: dark" in css
    assert "Verified contrast ratios" in css
