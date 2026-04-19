from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.schemas.exam import ExamOutput, ExamQuestionStructured, QuestionTypeSection
from app.schemas.grading import GradingAnalyzeResponse, KnowledgeMasteryItem


def _sample_exam_output() -> ExamOutput:
    return ExamOutput(
        title="样卷",
        question_types=[
            QuestionTypeSection(
                question_type="单选题",
                questions=[
                    ExamQuestionStructured(
                        question_type="单选题",
                        question_no=1,
                        question_text="下列正确的是？",
                        options=["A选项", "B选项", "C选项", "D选项"],
                        answer="A",
                        solution="根据题意选A。",
                    ),
                ],
            )
        ],
    )


def test_generate_persist_and_get(client: TestClient) -> None:
    with patch("app.api.exam.run_exam_generation", return_value=(_sample_exam_output(), None, 1)):
        r = client.post(
            "/api/exams/generate",
            json={
                "grade": "七年级",
                "subject": "数学",
                "knowledge_points": ["有理数"],
                "difficulty": "中等",
                "question_type_requirements": {"单选题": 1},
            },
        )
    assert r.status_code == 200, r.text
    body = r.json()
    exam_id = body["exam_id"]
    r2 = client.get(f"/api/exams/{exam_id}")
    assert r2.status_code == 200
    data = r2.json()
    assert data["id"] == exam_id
    assert len(data["questions"]) == 1
    assert data["questions"][0]["options"][0]["option_key"] == "A"


def test_generate_without_api_key(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    from app.core.config import get_settings

    # 空字符串覆盖 .env 中的密钥，避免误连真实/代理地址触发 LLM
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    r = client.post(
        "/api/exams/generate",
        json={
            "grade": "七年级",
            "subject": "数学",
            "knowledge_points": ["有理数"],
            "difficulty": "中等",
        },
    )
    assert r.status_code == 503

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    get_settings.cache_clear()


def test_generate_without_grading_key(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    from app.core.config import get_settings

    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-dummy")
    monkeypatch.setenv("GRADING_OPENAI_API_KEY", "")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "")
    get_settings.cache_clear()

    r = client.post(
        "/api/exams/generate",
        json={
            "grade": "七年级",
            "subject": "数学",
            "knowledge_points": ["有理数"],
            "difficulty": "中等",
        },
    )
    assert r.status_code == 503

    monkeypatch.setenv("GRADING_OPENAI_API_KEY", "sk-test-grading-dummy")
    get_settings.cache_clear()


def _sample_grading_response() -> GradingAnalyzeResponse:
    return GradingAnalyzeResponse(
        student_name="测试学生",
        grade="高一",
        subject="数学",
        difficulty="中",
        paper_total_score=4.0,
        student_score=4.0,
        student_true_level="良好",
        recommended_class="提高班",
        knowledge_mastery=[KnowledgeMasteryItem(name="函数", percent=75)],
        parent_communication_advice="家长您好。",
        learning_analysis_report="本次表现良好。",
        model_name="qwen3-vl-plus",
        attempts=1,
    )


def test_grading_analyze_mocked(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    from app.core.config import get_settings

    monkeypatch.setenv("GRADING_OPENAI_API_KEY", "sk-grading-dummy")
    get_settings.cache_clear()

    with patch(
        "app.api.grading.run_paper_grading",
        return_value=(_sample_grading_response(), None, 1),
    ):
        r = client.post(
            "/api/grading/analyze",
            data={"grade": "高一", "subject": "数学", "difficulty": "中"},
            files=[("files", ("a.jpg", b"\xff\xd8\xff fake jpeg", "image/jpeg"))],
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["student_score"] == 4.0
    assert body["paper_total_score"] == 4.0
    assert body["knowledge_mastery"][0]["name"] == "函数"

    get_settings.cache_clear()


def test_grading_analyze_no_key(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    from app.core.config import get_settings

    # 空字符串覆盖 .env，避免 DASHSCOPE_API_KEY 经 model_validator 合并后仍触发 LLM
    monkeypatch.setenv("GRADING_OPENAI_API_KEY", "")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "")
    get_settings.cache_clear()

    r = client.post(
        "/api/grading/analyze",
        data={"grade": "高一", "subject": "数学", "difficulty": "中"},
        files=[("files", ("a.jpg", b"x", "image/jpeg"))],
    )
    assert r.status_code == 503

    get_settings.cache_clear()


def test_export_pdf_mocked(client: TestClient) -> None:
    with patch("app.api.exam.run_exam_generation", return_value=(_sample_exam_output(), None, 1)):
        r = client.post(
            "/api/exams/generate",
            json={
                "grade": "七年级",
                "subject": "数学",
                "knowledge_points": ["有理数"],
                "difficulty": "中等",
            },
        )
    exam_id = r.json()["exam_id"]

    with patch("app.api.exam.render_exam_pdf", return_value=b"%PDF-1.4 mocked"):
        pr = client.get(f"/api/exams/{exam_id}/pdf?mode=teacher")
    assert pr.status_code == 200
    assert pr.headers["content-type"] == "application/pdf"
    assert pr.content.startswith(b"%PDF")
