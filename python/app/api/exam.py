from __future__ import annotations
"""试卷生成 API 路由。

本模块提供试卷生成、查询试卷详情和导出试卷 PDF 的接口。
"""

import io
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.exam import (
    ExamDetailResponse,
    ExamGenerateRequest,
    ExamGenerateResponse,
)
from app.services.exam_generator import exam_output_to_json_dict, run_exam_generation
from app.services.exam_persist import exam_to_detail_dict, load_exam_detail, persist_generated_exam
from app.services.pdf_export import render_exam_pdf

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/exams", tags=["exams"])


@router.post("/generate", response_model=ExamGenerateResponse)
def generate_exam(body: ExamGenerateRequest, db: Session = Depends(get_db)) -> ExamGenerateResponse:
    """使用大模型生成新试卷并持久化保存。"""
    settings = get_settings()
    if not (settings.openai_api_key or "").strip():
        raise HTTPException(
            status_code=503,
            detail="未配置 OPENAI_API_KEY，无法调用大模型生成试卷",
        )
    if not (settings.deepseek_openai_api_key or "").strip():
        raise HTTPException(
            status_code=503,
            detail="未配置 DEEPSEEK_OPENAI_API_KEY，无法进行试卷专家校验",
        )

    output, err, attempts = run_exam_generation(body, settings)
    if not output or err:
        raise HTTPException(
            status_code=502,
            detail={
                "message": "试卷生成失败：模型输出未通过校验或调用失败",
                "validation_error": err,
                "attempts": attempts,
            },
        )

    raw = exam_output_to_json_dict(output)
    retries_used = max(0, attempts - 1)
    try:
        exam = persist_generated_exam(
            db,
            body,
            output,
            model_name=settings.model_name,
            raw_output=raw,
            retry_count=retries_used,
        )
    except Exception as e:  # pragma: no cover - 数据库错误
        logger.exception("Persist exam failed")
        raise HTTPException(status_code=500, detail=f"保存试卷失败：{e!s}") from e

    detail = ExamDetailResponse.model_validate(exam_to_detail_dict(exam))
    return ExamGenerateResponse(exam_id=exam.id, exam=detail)


@router.get("/{exam_id}", response_model=ExamDetailResponse)
def get_exam(exam_id: int, db: Session = Depends(get_db)) -> ExamDetailResponse:
    exam = load_exam_detail(db, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    return ExamDetailResponse.model_validate(exam_to_detail_dict(exam))


@router.get("/{exam_id}/pdf")
def export_exam_pdf(
    exam_id: int,
    mode: Literal["student", "teacher"] = Query(
        "student",
        description="student=仅题目与选项；teacher=含答案与解析",
    ),
    db: Session = Depends(get_db),
):
    logger.info(f"请求导出试卷PDF，exam_id={exam_id}, mode={mode}")
    exam = load_exam_detail(db, exam_id)
    if exam is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    detail = exam_to_detail_dict(exam)
    try:
        pdf_bytes = render_exam_pdf(detail, mode=mode)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:  # pragma: no cover
        logger.exception("PDF export failed")
        raise HTTPException(status_code=500, detail=f"PDF 生成失败：{e!s}") from e

    filename = f"exam_{exam_id}_{mode}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
