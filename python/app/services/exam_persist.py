from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Exam, Question, QuestionOption, QuestionType
from app.schemas.exam import ExamGenerateRequest, ExamOutput
from app.services.exam_generator import flatten_questions


def get_or_create_question_type(db: Session, name: str) -> QuestionType:
    n = (name or "").strip() or "未分类"
    row = db.execute(select(QuestionType).where(QuestionType.name == n)).scalar_one_or_none()
    if row:
        return row
    row = QuestionType(name=n)
    db.add(row)
    db.flush()
    return row


def persist_generated_exam(
    db: Session,
    req: ExamGenerateRequest,
    output: ExamOutput,
    *,
    model_name: str | None,
    raw_output: dict,
    retry_count: int,
    status: str = "completed",
    error_message: str | None = None,
) -> Exam:
    kps = list(req.knowledge_points)
    exam = Exam(
        grade=req.grade,
        subject=req.subject,
        difficulty=req.difficulty,
        knowledge_points=kps,
        status=status,
        model_name=model_name,
        raw_output_json=raw_output,
        retry_count=retry_count,
        error_message=error_message,
    )
    db.add(exam)
    db.flush()

    for q in flatten_questions(output):
        qt = get_or_create_question_type(db, q.question_type)
        qq = Question(
            exam_id=exam.id,
            question_type_id=qt.id,
            question_no=q.question_no,
            question_text=q.question_text,
            answer=q.answer.strip(),
            solution=q.solution.strip(),
        )
        db.add(qq)
        db.flush()
        if q.options is not None:
            for idx, key in enumerate(("A", "B", "C", "D")):
                db.add(
                    QuestionOption(
                        question_id=qq.id,
                        option_key=key,
                        content=q.options[idx],
                    )
            )

    db.commit()
    db.refresh(exam)
    return exam


def load_exam_detail(db: Session, exam_id: int) -> Exam | None:
    stmt = (
        select(Exam)
        .where(Exam.id == exam_id)
        .options(
            selectinload(Exam.questions).selectinload(Question.options),
            selectinload(Exam.questions).selectinload(Question.question_type_ref),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def exam_to_detail_dict(exam: Exam) -> dict:
    """构造用于 Pydantic ExamDetailResponse 和 PDF 模板的返回结构。"""
    title = None
    raw = exam.raw_output_json
    if isinstance(raw, dict):
        title = raw.get("title")

    kps = exam.knowledge_points
    if isinstance(kps, list):
        kp_list = [str(x) for x in kps]
    elif kps is None:
        kp_list = None
    else:
        kp_list = [str(kps)]

    questions = []
    for q in sorted(exam.questions, key=lambda x: x.question_no):
        opts = sorted(q.options, key=lambda o: o.option_key)
        questions.append(
            {
                "question_type": q.question_type_ref.name,
                "question_no": q.question_no,
                "question_text": q.question_text,
                "options": [{"option_key": o.option_key, "content": o.content} for o in opts],
                "answer": q.answer,
                "solution": q.solution,
            }
        )
    return {
        "id": exam.id,
        "title": title,
        "grade": exam.grade,
        "subject": exam.subject,
        "difficulty": exam.difficulty,
        "knowledge_points": kp_list,
        "status": exam.status,
        "model_name": exam.model_name,
        "retry_count": exam.retry_count,
        "questions": questions,
    }
