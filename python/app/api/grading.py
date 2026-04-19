from __future__ import annotations
"""阅卷 API 路由，用于试卷识别和 AI 助力阅卷。"""

import base64
import logging
import mimetypes
from typing import Final

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.core.config import get_settings
from app.schemas.grading import GradingAnalyzeResponse
from app.services.paper_grader import parse_knowledge_points_json, run_paper_grading

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/grading", tags=["grading"])

MAX_FILES: Final[int] = 10
MAX_FILE_BYTES: Final[int] = 10 * 1024 * 1024


def _guess_mime(filename: str | None, file: UploadFile) -> str:
    if file.content_type and file.content_type.startswith("image/"):
        return file.content_type.split(";")[0].strip()
    if filename:
        guessed, _ = mimetypes.guess_type(filename)
        if guessed and guessed.startswith("image/"):
            return guessed
    return "image/jpeg"


@router.post("/analyze", response_model=GradingAnalyzeResponse)
async def analyze_papers(
    files: list[UploadFile] = File(..., description="试卷图片，可多张、无序"),
    grade: str = Form(..., description="年级"),
    subject: str = Form(..., description="科目"),
    difficulty: str = Form(..., description="难度"),
    student_name: str | None = Form(None, description="学生姓名（可选）"),
    knowledge_points_json: str | None = Form(
        None,
        description='知识点 JSON 数组字符串，如 ["分数运算","几何"]；可选',
    ),
) -> GradingAnalyzeResponse:
    """分析上传的试卷图片并返回结构化阅卷结果。"""
    settings = get_settings()
    if not (
        (settings.deepseek_openai_api_key or "").strip()
    ):
        raise HTTPException(
            status_code=503,
            detail="未配置阅卷 API 密钥：请设置 DEEPSEEK_OPENAI_API_KEY",
        )

    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一张试卷图片")
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"最多上传 {MAX_FILES} 张图片")

    kps = parse_knowledge_points_json(knowledge_points_json)
    data_urls: list[str] = []

    for uf in files:
        raw = await uf.read()
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"单张图片不能超过 {MAX_FILE_BYTES // (1024 * 1024)}MB：{uf.filename}",
            )
        if not raw:
            raise HTTPException(status_code=400, detail=f"空文件：{uf.filename}")
        mime = _guess_mime(uf.filename, uf)
        b64 = base64.standard_b64encode(raw).decode("ascii")
        data_urls.append(f"data:{mime};base64,{b64}")

    teacher_name = (student_name or "").strip() or None

    try:
        resp, err, attempts = await run_paper_grading(
            grade=grade.strip(),
            subject=subject.strip(),
            difficulty=difficulty.strip(),
            teacher_student_name=teacher_name,
            knowledge_points=kps,
            image_data_urls=data_urls,
            settings=settings,
        )
    except Exception as e:  # pragma: no cover
        logger.exception("Grading LLM call failed")
        raise HTTPException(status_code=502, detail=f"阅卷调用失败：{e!s}") from e

    if not resp or err:
        raise HTTPException(
            status_code=502,
            detail={
                "message": "阅卷失败：输出未通过校验或模型不可用",
                "validation_error": err,
                "attempts": attempts,
            },
        )

    return resp
