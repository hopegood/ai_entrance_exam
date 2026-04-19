from __future__ import annotations

from typing import Any

import pytest

from app.core.config import get_settings
from app.schemas.exam import ExamGenerateRequest, ExamOutput, ExamQuestionStructured, QuestionTypeSection
from app.services import exam_generator as eg
from app.services.exam_generator import run_exam_generation

def _valid_exam() -> ExamOutput:
    return ExamOutput(
        title="样卷",
        question_types=[
            QuestionTypeSection(
                question_type="单选题",
                questions=[
                    ExamQuestionStructured(
                        question_type="单选题",
                        question_no=1,
                        question_text="下列正确的是？(    )",
                        options=["A选项", "B选项", "C选项", "D选项"],
                        answer="A",
                        solution="根据题意选A。",
                    ),
                ],
            )
        ],
    )


def test_expert_response_is_ok() -> None:
    assert eg._expert_response_is_ok("OK") is True
    assert eg._expert_response_is_ok("  ok  ") is True
    assert eg._expert_response_is_ok("第1题错误") is False


def test_run_exam_generation_expert_ok_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_llm(state: dict[str, Any], *, settings: Any) -> dict:
        return {"structured": _valid_exam(), "attempts": int(state.get("attempts") or 0) + 1}

    monkeypatch.setattr(eg, "_call_llm", fake_llm)
    monkeypatch.setattr(eg, "invoke_expert_review", lambda s, o: "OK")

    req = ExamGenerateRequest(
        grade="七年级",
        subject="数学",
        knowledge_points=["有理数"],
        difficulty="中等",
        question_type_requirements={"单选题": 1},
    )
    out, err, attempts = run_exam_generation(req)
    assert err is None
    assert out is not None
    assert attempts == 1


def test_run_exam_generation_expert_repair_then_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    expert_calls: list[int] = []

    def expert_side(settings: Any, o: ExamOutput) -> str:
        expert_calls.append(1)
        if len(expert_calls) == 1:
            return (
                "第1题错误：\n"
                "- 错误类型：测试\n"
                "- 错误原因：测试\n"
                "- 正确应为：A\n"
            )
        return "OK"

    def fake_llm(state: dict[str, Any], *, settings: Any) -> dict:
        return {"structured": _valid_exam(), "attempts": int(state.get("attempts") or 0) + 1}

    monkeypatch.setattr(eg, "_call_llm", fake_llm)
    monkeypatch.setattr(eg, "invoke_expert_review", expert_side)

    req = ExamGenerateRequest(
        grade="七年级",
        subject="数学",
        knowledge_points=["有理数"],
        difficulty="中等",
        question_type_requirements={"单选题": 1},
    )
    out, err, attempts = run_exam_generation(req)
    assert err is None
    assert out is not None
    assert len(expert_calls) == 2
    assert attempts == 2


def test_run_exam_generation_expert_exhausted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXAM_EXPERT_MAX_ROUNDS", "1")
    get_settings.cache_clear()

    def fake_llm(state: dict[str, Any], *, settings: Any) -> dict:
        return {"structured": _valid_exam(), "attempts": int(state.get("attempts") or 0) + 1}

    monkeypatch.setattr(eg, "_call_llm", fake_llm)
    monkeypatch.setattr(
        eg,
        "invoke_expert_review",
        lambda s, o: "第1题错误：\n- 错误类型：x\n- 错误原因：y\n- 正确应为：z\n",
    )

    try:
        out, err, _ = run_exam_generation(
            ExamGenerateRequest(
                grade="七年级",
                subject="数学",
                knowledge_points=["有理数"],
                difficulty="中等",
                question_type_requirements={"单选题": 1},
            ),
        )
        assert out is None
        assert err is not None
        assert "专家校验" in err or "最大修复" in err
    finally:
        monkeypatch.delenv("EXAM_EXPERT_MAX_ROUNDS", raising=False)
        get_settings.cache_clear()
