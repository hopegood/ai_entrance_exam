from __future__ import annotations
"""阅卷服务，支持 OCR 识别和 AI 结构化阅卷。"""

import json
import math
from typing import Any, Literal, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.core.config import Settings, get_settings
from app.schemas.grading import (
    DoubaoQuestion,
    DoubaoRecognitionResult,
    GradingAnalyzeResponse,
    GradingLLMOutput,
    KnowledgeMasteryItem,
    ValidationResult,
)

import logging
logger = logging.getLogger(__name__)
class GradingState(TypedDict, total=False):
    grade: str
    subject: str
    difficulty: str
    teacher_student_name: str | None
    knowledge_points: list[str]
    image_data_urls: list[str]
    student_name: str | None
    recognition: DoubaoRecognitionResult | None
    structured: GradingLLMOutput | None
    validation_result: ValidationResult | None
    regrade_attempts: int
    attempts: int


def _create_chat_llm(
    model_name: str,
    api_key: str | None,
    base_url: str | None,
    timeout: int,
) -> ChatOpenAI:
    kwargs: dict[str, Any] = {
        "model": model_name,
        "timeout": timeout,
        "max_retries": 0,
    }
    if api_key and api_key.strip():
        kwargs["api_key"] = api_key.strip()
    if base_url:
        kwargs["base_url"] = base_url
    return ChatOpenAI(**kwargs)


def _create_structured_llm(
    model_name: str,
    api_key: str | None,
    base_url: str | None,
    timeout: int,
    output_model: type,
    method: str = "json_mode",
):
    llm = _create_chat_llm(model_name, api_key, base_url, timeout)
    return llm.with_structured_output(output_model, method=method)




def _build_doubao_prompt(
    image_data_urls: list[str],
    teacher_name: str | None,
    grade: str,
    subject: str,
    difficulty: str,
    knowledge_points: list[str] | None,
) -> str:
    kps = knowledge_points or []
    kp_line = "、".join(kps) if kps else "（教师未提供，请从试卷自行归纳知识点）"
    student_name = teacher_name or "（未提供）"
    image_count = len(image_data_urls)

    return {"type": "text", "text": f"""你是专业的试卷结构化识别助手。
请根据下面的试卷图片内容，直接识别试卷中的题干、选项和学生填写答案。

## 上下文
- 年级：{grade}
- 科目：{subject}
- 难度：{difficulty}
- 教师填写的学生姓名：{student_name}
- 教师提供的知识点：{kp_line}
- 试卷图片数量：{image_count}

## 说明
- 后续消息中会携带每张试卷的图像内容，请直接基于图像进行识别。

## 输出要求
请直接输出JSON，字段如下：
- student_name: 识别到的学生姓名，若无法识别则输出 null
- raw_text: 原始试卷内容描述
- questions: 列表
  - question_no: 题号整数
  - question_type: 单选题 或 填空题
  - question_content: 题干内容
  - options: 选项列表，若不是选择题可输出 []
  - student_answer: 学生作答内容，若无法识别则输出空字符串

请注意：
- 尽量保持题目顺序与卷面一致。
- 题号、题型、学生答案应与卷面一致。
- 只输出JSON，不要包含任何多余说明文字或代码块标记。"""
    }

def _parse_image_block(data_url: str, idx: int) -> dict[str, Any]:
    if isinstance(data_url, str) and data_url.startswith("data:"):
        try:
            header, base64_data = data_url.split(",", 1)
            mime_type = header.split(";", 1)[0].removeprefix("data:")
            return {
                "type": "image",
                "mime_type": mime_type,
                "base64": base64_data,
                "id": str(idx),
            }
        except ValueError:
            return {"type": "image", "base64": data_url, "id": str(idx)}
    return {"type": "image", "base64": data_url, "id": str(idx)}


def _recognize_with_doubao(state: GradingState, *, settings: Settings) -> dict[str, Any]:
    student_name = state.get("student_name")
    base_recognition = DoubaoRecognitionResult(
        student_name=student_name,
        raw_text="",
        questions=[],
    )

    if not (settings.doubao_openai_api_key or "").strip():
        return {"recognition": base_recognition}

    try:
        recognition_llm = _create_structured_llm(
            settings.doubao_model_name,
            settings.doubao_openai_api_key,
            settings.doubao_openai_api_base,
            settings.doubao_llm_timeout_seconds,
            DoubaoRecognitionResult,
        )
        prompt = _build_doubao_prompt(
            image_data_urls=state.get("image_data_urls") or [],
            teacher_name=state.get("teacher_student_name"),
            grade=state["grade"],
            subject=state["subject"],
            difficulty=state["difficulty"],
            knowledge_points=state.get("knowledge_points"),
        )
        image_blocks = [
            _parse_image_block(data_url, idx)
            for idx, data_url in enumerate(state.get("image_data_urls") or [], 1)
        ]
        messages = [
            SystemMessage(content="你是严谨的试卷结构化识别助手，请直接输出JSON。"),
            HumanMessage(content=[prompt, *image_blocks]),
        ]
        recognition = recognition_llm.invoke(messages)
        logger.info("豆包识别返回值：s%",  [recognition])
        if recognition and recognition.questions:
            return {"recognition": recognition}
    except Exception as e:
        logger.error("豆包识别失败，返回值：%s",[e])
        print(f"Doubao 识别失败，回退空识别结果：{e}")

    return {"recognition": base_recognition}


def _build_deepseek_prompt(
    recognition: DoubaoRecognitionResult,
    grade: str,
    subject: str,
    difficulty: str,
    teacher_student_name: str | None,
    knowledge_points: list[str] | None,
    regrade_feedback: str | None = None,
) -> str:
    kps = knowledge_points or []
    kp_line = "、".join(kps) if kps else "（教师未提供，请从卷面归纳知识点并在 knowledge_mastery 中给出百分比）"
    name_hint = (teacher_student_name or "").strip()
    name_line = name_hint if name_hint else "（教师未提供，若卷面可识别姓名则填入 inferred_student_name，否则 null）"
    feedback_text = f"\n\n## Qwen 校验意见\n{regrade_feedback}\n" if regrade_feedback else ""
    recognition_json = json.dumps(recognition.model_dump(), ensure_ascii=False, indent=2)

    return f"""你是一位专业教师，请根据豆包模型识别的试卷结构化结果完成阅卷与学情分析。

## 豆包识别结果
{recognition_json}

## 重要说明
- 以上内容来自豆包识别模型，包含题干、选项、学生作答等信息。
- 请仔细分析题号、题型、学生答案，按照题目实际情况判分。
- 请根据题目内容和选项推断标准答案。
- 学生姓名可能在识别结果中出现，请提取到 inferred_student_name 字段。

## 上下文（以教师填写为准）
- 年级：{grade}
- 科目：{subject}
- 难度：{difficulty}
- 教师提供的学生姓名：{name_line}
- 教师提供的知识点：{kp_line}

## 题型与分值（硬性）
- 试卷仅包含 单选题 与 填空题。
- 每道题满分 4 分。paper_total_score 必须等于 4 * question_count。
- 单选题：选对得 4 分，否则 0 分。
- 填空题：与标准答案一致得 4 分，否则 0 分；合理同义表述可判对。
- student_score 必须等于所有题目的 points_earned 之和。

## 输出要求
- question_count 为识别到的单选题与填空题总题数。
- questions 与 question_count 数量一致。
- knowledge_mastery：若教师未提供知识点，则从题目中归纳 4~8 条。
- learning_analysis_report：完整学情分析。
- parent_communication_advice：可直接发送给家长的沟通话术。
- student_true_level、recommended_class 与得分和错题情况一致。
- is_correct: 布尔型，学生答案是否正确。
{feedback_text}

请直接输出JSON格式的结构化数据，不要包含任何额外的说明文字或代码块标记。"""


def _build_qwen_validation_prompt(
    recognition: DoubaoRecognitionResult,
    grading: GradingLLMOutput,
) -> str:
    recognition_json = json.dumps(recognition.model_dump(), ensure_ascii=False, indent=2)
    grading_json = json.dumps(grading.model_dump(), ensure_ascii=False, indent=2)
    return f"""你是严格的阅卷校验助手。
请校验下面的Deepseek阅卷结果是否与豆包识别的试卷结构化结果一致，并指出不合理之处。

## 豆包识别结果
{recognition_json}

## Deepseek 评改结果
{grading_json}

## 校验要求
- 题号、题型、学生答案、标准答案应该与识别结果一致。
- 分数计算应符合每题 4 分制和总分规则。
- 若识别内容不完整或评分不合理，请指出具体问题。

请直接输出JSON，字段如下：
- is_valid: 是否通过校验
- issues: 问题列表，若无问题输出 []
- need_regrade: 是否需要重新评改一次

不要输出额外的说明文字或代码块标记。"""


def _grade_with_deepseek(
    recognition: DoubaoRecognitionResult,
    *,
    settings: Settings,
    grade: str,
    subject: str,
    difficulty: str,
    teacher_student_name: str | None,
    knowledge_points: list[str] | None,
    regrade_feedback: str | None = None,
    attempts: int = 0,
) -> tuple[GradingLLMOutput | None, int]:
    grading_llm = _create_structured_llm(
        settings.deepseek_model_name,
        settings.deepseek_openai_api_key,
        settings.deepseek_openai_api_base,
        settings.deepseek_llm_timeout_seconds,
        GradingLLMOutput,
        "function_calling"
    )
    prompt = _build_deepseek_prompt(
        recognition=recognition,
        grade=grade,
        subject=subject,
        difficulty=difficulty,
        teacher_student_name=teacher_student_name,
        knowledge_points=knowledge_points,
        regrade_feedback=regrade_feedback,
    )
    structured = grading_llm.invoke(
        [
                SystemMessage(
                    content=(
                        "你是严谨的阅卷与教研助手，必须遵守题型与分值规则，"
                        "输出符合给定 JSON Schema 的结构化数据。"
                    )
                ),
                HumanMessage(content=prompt),
         ]
    )
    return structured, attempts + 1


def _validate_with_qwen(
    recognition: DoubaoRecognitionResult,
    grading: GradingLLMOutput,
    *,
    settings: Settings,
) -> ValidationResult:
    try:
        validation_llm = _create_structured_llm(
            settings.qwen_model_name,
            settings.qwen_openai_api_key,
            settings.qwen_openai_api_base,
            settings.qwen_llm_timeout_seconds,
            ValidationResult,
        )
        prompt = _build_qwen_validation_prompt(recognition, grading)
        validation = validation_llm.invoke(
            [
                    SystemMessage(content="你是严格的阅卷校验助手，请按照要求输出JSON。"),
                    HumanMessage(content=prompt),
            ]
        )
        return validation
    except Exception as e:
        print(f"Qwen 校验失败，跳过校验：{e}")
        return ValidationResult(is_valid=True, issues=[f"Qwen 校验失败：{e}"], need_regrade=False)


def _validate_grading_output(out: GradingLLMOutput | None) -> str | None:
    if out is None:
        return "模型未返回有效结构化结果"
    if out.question_count < 1:
        return "question_count 无效"
    if len(out.questions) != out.question_count:
        return f"questions 数量 {len(out.questions)} 与 question_count {out.question_count} 不一致"
    nos = [q.question_no for q in out.questions]
    if len(set(nos)) != len(nos):
        return "题号重复"
    for q in out.questions:
        qt = (q.question_type or "").strip()
        if "单选" not in qt and "填空" not in qt:
            return f"第{q.question_no}题 question_type 须为单选题或填空题"
        pe = float(q.points_earned)
        if not math.isclose(pe, 0.0, abs_tol=1e-3) and not math.isclose(pe, 4.0, abs_tol=1e-3):
            return f"第{q.question_no}题 points_earned 只能为 0 或 4"
    expected_total = 4.0 * out.question_count
    if not math.isclose(out.paper_total_score, expected_total, rel_tol=0, abs_tol=1e-3):
        return f"paper_total_score 应为 {expected_total}，当前为 {out.paper_total_score}"
    summed = sum(q.points_earned for q in out.questions)
    if not math.isclose(out.student_score, summed, rel_tol=0, abs_tol=1e-3):
        return f"student_score 应等于各题得分之和 {summed}，当前为 {out.student_score}"
    if not out.knowledge_mastery:
        return "knowledge_mastery 不能为空"
    for km in out.knowledge_mastery:
        if km.percent < 0 or km.percent > 100:
            return f"知识点「{km.name}」percent 须在 0-100"
    if not (out.learning_analysis_report or "").strip():
        return "learning_analysis_report 不能为空"
    if not (out.parent_communication_advice or "").strip():
        return "parent_communication_advice 不能为空"
    return None


def build_grading_graph(settings: Settings | None = None):
    settings = settings or get_settings()

    def recognize_node(s: GradingState) -> dict[str, Any]:
        return _recognize_with_doubao(s, settings=settings)

    def grade_node(s: GradingState) -> dict[str, Any]:
        structured, attempts = _grade_with_deepseek(
            s["recognition"],
            settings=settings,
            grade=s["grade"],
            subject=s["subject"],
            difficulty=s["difficulty"],
            teacher_student_name=s.get("teacher_student_name"),
            knowledge_points=s.get("knowledge_points"),
            attempts=s.get("attempts", 0),
        )
        return {"structured": structured, "attempts": attempts}

    def validate_node(s: GradingState) -> dict[str, Any]:
        validation = _validate_with_qwen(
            s["recognition"],
            s["structured"],
            settings=settings,
        )
        return {"validation_result": validation}

    def regrade_node(s: GradingState) -> dict[str, Any]:
        feedback = "; ".join(s.get("validation_result").issues) if s.get("validation_result") else "请依据校验意见重新评改"
        structured, attempts = _grade_with_deepseek(
            s["recognition"],
            settings=settings,
            grade=s["grade"],
            subject=s["subject"],
            difficulty=s["difficulty"],
            teacher_student_name=s.get("teacher_student_name"),
            knowledge_points=s.get("knowledge_points"),
            regrade_feedback=feedback,
            attempts=s.get("attempts", 0),
        )
        regrade_attempts = (s.get("regrade_attempts") or 0) + 1
        return {"structured": structured, "attempts": attempts, "regrade_attempts": regrade_attempts}

    def route_node(s: GradingState) -> Literal["ok", "regrade", "fail"]:
        validation = s.get("validation_result")
        if validation and validation.is_valid:
            return "ok"
        if validation and validation.need_regrade and (s.get("regrade_attempts", 0) < 1):
            return "regrade"
        return "fail"

    g = StateGraph(GradingState)
    g.add_node("recognize", recognize_node)
    g.add_node("grade", grade_node)
    g.add_node("validate", validate_node)
    g.add_node("regrade", regrade_node)
    g.set_entry_point("recognize")
    g.add_edge("recognize", "grade")
    g.add_edge("grade", "validate")
    g.add_conditional_edges(
        "validate",
        route_node,
        {"ok": END, "regrade": "regrade", "fail": END},
    )
    g.add_edge("regrade", END)
    return g.compile()


def llm_output_to_response(
    out: GradingLLMOutput,
    *,
    grade: str,
    subject: str,
    difficulty: str,
    teacher_student_name: str | None,
    model_name: str | None,
    attempts: int,
) -> GradingAnalyzeResponse:
    name = (teacher_student_name or "").strip() or None
    if name is None:
        inferred = (out.inferred_student_name or "").strip()
        name = inferred or None
    return GradingAnalyzeResponse(
        student_name=name,
        grade=grade,
        subject=subject,
        difficulty=difficulty,
        paper_total_score=out.paper_total_score,
        student_score=out.student_score,
        student_true_level=out.student_true_level,
        recommended_class=out.recommended_class,
        knowledge_mastery=[KnowledgeMasteryItem(name=k.name, percent=k.percent) for k in out.knowledge_mastery],
        parent_communication_advice=out.parent_communication_advice,
        learning_analysis_report=out.learning_analysis_report,
        model_name=model_name,
        attempts=attempts,
    )


async def run_paper_grading(
    *,
    grade: str,
    subject: str,
    difficulty: str,
    teacher_student_name: str | None,
    knowledge_points: list[str] | None,
    image_data_urls: list[str],
    settings: Settings | None = None,
) -> tuple[GradingAnalyzeResponse | None, str | None, int]:
    settings = settings or get_settings()
    graph = build_grading_graph(settings)
    initial: GradingState = {
        "grade": grade,
        "subject": subject,
        "difficulty": difficulty,
        "teacher_student_name": teacher_student_name,
        "knowledge_points": knowledge_points or [],
        "image_data_urls": image_data_urls,
        "attempts": 0,
        "regrade_attempts": 0,
    }
    final = await graph.ainvoke(initial)
    out = final.get("structured")
    validation = final.get("validation_result")
    attempts = int(final.get("attempts") or 0)
    regrade_attempts = int(final.get("regrade_attempts") or 0)

    if not out or not isinstance(out, GradingLLMOutput):
        return None, "阅卷失败", attempts

    err = _validate_grading_output(out)
    if err:
        return None, err, attempts

    if validation and validation.is_valid:
        resp = llm_output_to_response(
            out,
            grade=grade,
            subject=subject,
            difficulty=difficulty,
            teacher_student_name=teacher_student_name,
            model_name=settings.deepseek_model_name,
            attempts=attempts,
        )
        return resp, None, attempts

    if regrade_attempts > 0:
        resp = llm_output_to_response(
            out,
            grade=grade,
            subject=subject,
            difficulty=difficulty,
            teacher_student_name=teacher_student_name,
            model_name=settings.deepseek_model_name,
            attempts=attempts,
        )
        return resp, None, attempts

    return None, (
        "Qwen 校验失败：" + "; ".join(validation.issues)
        if validation and validation.issues
        else "Qwen 校验未通过"
    ), attempts


def parse_knowledge_points_json(raw: str | None) -> list[str] | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, list):
        return None
    out: list[str] = []
    for x in data:
        if isinstance(x, str) and x.strip():
            out.append(x.strip())
    return out or None
