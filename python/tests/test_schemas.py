from __future__ import annotations

import pytest

from app.schemas.exam import ExamOutput, ExamQuestionStructured, QuestionTypeSection
from app.services.exam_generator import validate_exam_output


def _valid_output() -> ExamOutput:
    return ExamOutput(
        title="测试卷",
        question_types=[
            QuestionTypeSection(
                question_type="单选题",
                questions=[
                    ExamQuestionStructured(
                        question_type="单选题",
                        question_no=1,
                        question_text="2+2=?",
                        options=["1", "2", "3", "4"],
                        answer="D",
                        solution="2+2=4，选D。",
                    ),
                    ExamQuestionStructured(
                        question_type="填空题",
                        question_no=2,
                        question_text="1+1=____",
                        options=None,
                        answer="2",
                        solution="1+1=2。",
                    ),
                ],
            )
        ],
    )


def test_validate_exam_output_ok() -> None:
    assert validate_exam_output(_valid_output()) is None


def test_validate_duplicate_question_no() -> None:
    out = _valid_output()
    qs = list(out.question_types[0].questions)
    qs[1] = qs[1].model_copy(update={"question_no": 1})
    bad = ExamOutput(title="x", question_types=[QuestionTypeSection(question_type="单选题", questions=qs)])
    assert validate_exam_output(bad) is not None


def test_validate_non_consecutive_numbers() -> None:
    out = _valid_output()
    qs = [
        out.question_types[0].questions[0].model_copy(update={"question_no": 2}),
        out.question_types[0].questions[1].model_copy(update={"question_no": 3}),
    ]
    bad = ExamOutput(title="x", question_types=[QuestionTypeSection(question_type="单选题", questions=qs)])
    err = validate_exam_output(bad)
    assert err and "题号" in err


@pytest.mark.parametrize(
    "answer,expect_err",
    [
        ("D", False),
        ("4", False),
        ("X", True),
    ],
)
def test_single_choice_answer(answer: str, expect_err: bool) -> None:
    q = ExamQuestionStructured(
        question_type="单选题",
        question_no=1,
        question_text="?",
        options=["1", "2", "3", "4"],
        answer=answer,
        solution="s",
    )
    out = ExamOutput(question_types=[QuestionTypeSection(question_type="单选题", questions=[q])])
    err = validate_exam_output(out)
    assert (err is not None) == expect_err
