from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas.exam import ExamDetailResponse
from playwright.sync_api import sync_playwright
_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )

import re
def render_pdf_with_browser(html: str, output_path: str):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()

        page.set_content(html, wait_until="networkidle")

        # 等 MathJax 渲染完成
        page.wait_for_timeout(1000)

        page.pdf(path=output_path, format="A4")
        browser.close()

def render_exam_html(exam: ExamDetailResponse | dict[str, Any], mode: Literal["student", "teacher"]) -> str:
    tpl_name = "exam_student.html" if mode == "student" else "exam_teacher.html"
    data = exam if isinstance(exam, dict) else exam.model_dump()
    tpl = _env().get_template(tpl_name)
    return tpl.render(exam=data)

'''
def render_exam_pdf(exam: ExamDetailResponse | dict[str, Any], mode: Literal["student", "teacher"]) -> bytes:
    html = render_exam_html(exam, mode=mode)
    try:
        import weasyprint
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "WeasyPrint 未安装或系统缺少依赖，无法导出 PDF。请参考 README 安装说明。"
        ) from e
    return weasyprint.HTML(string=html, base_url=str(_TEMPLATES_DIR)).write_pdf()
'''        

def render_exam_pdf(exam, mode):
    html = render_exam_html(exam, mode=mode)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()

        page.set_content(html, wait_until="networkidle")

        page.wait_for_function("window.MathJax !== undefined")
        page.evaluate("MathJax.typesetPromise()")

        pdf_bytes = page.pdf(
            format="A4",
            margin={
                "top": "18mm",
                "bottom": "18mm",
                "left": "18mm",
                "right": "18mm",
            },
            print_background=True
        )

        browser.close()


    return pdf_bytes