from __future__ import annotations

from app.schemas.grading import GradingLLMOutput, GradingPerQuestion, KnowledgeMasteryItem
from app.services.paper_grader import parse_knowledge_points_json, validate_grading_output


def test_grading_llm_output_questions_as_json_string() -> None:
    """DashScope 等模型有时把 questions 以 JSON 字符串返回，须能解析。"""
    raw = {
        "question_count": 1,
        "questions": (
            '[{"question_no":1,"question_type":"单选题","points_earned":4,'
            '"standard_answer":"A","student_answer":"A","is_correct":true}]'
        ),
        "paper_total_score": 4.0,
        "student_score": 4.0,
        "student_true_level": "良好",
        "recommended_class": "提高班",
        "knowledge_mastery": [{"name": "有理数", "percent": 80}],
        "learning_analysis_report": "r",
        "parent_communication_advice": "p",
    }
    out = GradingLLMOutput.model_validate(raw)
    assert len(out.questions) == 1
    assert out.questions[0].question_no == 1


def test_parse_knowledge_points_json() -> None:
    assert parse_knowledge_points_json(None) is None
    assert parse_knowledge_points_json("") is None
    assert parse_knowledge_points_json("[]") is None
    assert parse_knowledge_points_json('["a", "b"]') == ["a", "b"]
    assert parse_knowledge_points_json('not json') is None
    assert parse_knowledge_points_json('{}') is None


def test_validate_grading_output_ok() -> None:
    out = GradingLLMOutput(
        question_count=2,
        questions=[
            GradingPerQuestion(
                question_no=1,
                question_type="单选题",
                points_earned=4,
                standard_answer="A",
                student_answer="A",
                is_correct=True,
            ),
            GradingPerQuestion(
                question_no=2,
                question_type="填空题",
                points_earned=0,
                standard_answer="2",
                student_answer="3",
                is_correct=False,
            ),
        ],
        paper_total_score=8.0,
        student_score=4.0,
        student_true_level="中等",
        recommended_class="提高班",
        knowledge_mastery=[KnowledgeMasteryItem(name="有理数", percent=70)],
        learning_analysis_report="## 总体\n表现稳定。",
        parent_communication_advice="家长您好，建议巩固错题。",
    )
    assert validate_grading_output(out) is None


def test_validate_grading_output_bad_total() -> None:
    out = GradingLLMOutput(
        question_count=1,
        questions=[
            GradingPerQuestion(
                question_no=1,
                question_type="单选题",
                points_earned=4,
                standard_answer="A",
                student_answer="A",
                is_correct=True,
            ),
        ],
        paper_total_score=99.0,
        student_score=4.0,
        student_true_level="良好",
        recommended_class="尖子班",
        knowledge_mastery=[KnowledgeMasteryItem(name="测试", percent=80)],
        learning_analysis_report="x",
        parent_communication_advice="y",
    )
    err = validate_grading_output(out)
    assert err and "paper_total_score" in err


def test_llm_output_to_response_prefers_teacher_name() -> None:
    from app.services.paper_grader import llm_output_to_response

    out = GradingLLMOutput(
        question_count=1,
        questions=[
            GradingPerQuestion(
                question_no=1,
                question_type="单选题",
                points_earned=4,
                standard_answer="A",
                student_answer="A",
                is_correct=True,
            ),
        ],
        paper_total_score=4.0,
        student_score=4.0,
        student_true_level="良好",
        recommended_class="尖子班",
        knowledge_mastery=[KnowledgeMasteryItem(name="测试", percent=90)],
        learning_analysis_report="r",
        parent_communication_advice="p",
        inferred_student_name="卷面名",
    )
    r = llm_output_to_response(
        out,
        grade="高一",
        subject="数学",
        difficulty="中",
        teacher_student_name="老师填的",
        model_name="qwen3-vl-plus",
        attempts=1,
    )
    assert r.student_name == "老师填的"
