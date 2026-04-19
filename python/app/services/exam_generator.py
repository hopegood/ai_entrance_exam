from __future__ import annotations
"""试卷生成服务，结合大模型和校验逻辑。

本模块负责构建题目生成提示词、调用模型、验证结构化试卷输出，必要时执行专家审查。
"""

from math import log
from typing import Any, Literal, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from numpy import gradient

from app.core.config import Settings, get_settings
from app.schemas.exam import ExamGenerateRequest, ExamOutput, ExamQuestionStructured
import logging
from IPython.display import Image, display

logger = logging.getLogger(__name__)
class ExamGenState(TypedDict, total=False):
    grade: str
    subject: str
    knowledge_points: list[str]
    difficulty: str
    question_type_requirements: dict[str, int] | None
    messages: list[Any]
    structured: ExamOutput | None
    attempts: int
    validation_error: str | None
    expert_review_feedback: str | None
    expert_review_round: int
    expert_review_last_response: str | None
    expert_terminal_error: str | None


_OPTION_KEYS = ("A", "B", "C", "D")


def _build_expert_review_user_prompt(exam_json: str) -> str:
    return f"""你是一位严谨的试卷审核专家，请对以下试卷进行全面校验。

【校验要求】
请逐题检查是否存在以下问题：
1. 答案是否正确
2. 是否存在多个正确答案或无正确答案
3. 选择题：答案是否在选项中，且唯一
4. 填空题：答案是否准确、无歧义
5. 解析是否能够正确推导出答案
6. 题干、选项、答案、解析之间是否存在矛盾
7. 是否存在明显不合理或异常结果（如数值异常、难度不匹配等）

【输出要求】
- 如果全部正确，仅输出：OK
- 如果存在问题，必须按如下格式输出：

第X题错误：
- 错误类型：
- 错误原因：
- 正确应为：

（逐题列出，不要遗漏）

【待校验试卷】
{exam_json}
"""


def _build_repair_user_prompt(error_msg: str, output_json: str) -> str:
    return f"""你是一位严谨的教师，请修复以下试卷中的错误。

【错误信息】
{error_msg}

【原始试卷】
{output_json}

要求：
1. 只修改有问题的题目，其他保持不变；
2. 修复答案错误、选项错误、解析错误；
3. 保证所有题目答案唯一且正确；
4. 输出完整试卷（JSON结构），不要解释说明。
"""


def _expert_response_is_ok(text: str) -> bool:
    return (text or "").strip().upper() == "OK"


def _build_user_prompt(req: ExamGenerateRequest, validation_error: str | None) -> str:
    reqs = req.question_type_requirements or {}
    req_lines = "\n".join(f"- {k}: {v} 道" for k, v in reqs.items()) if reqs else "（未指定则自行合理搭配单选题与填空题，总题量 8~12）"
    kps = "、".join(req.knowledge_points)
    base = f"""请根据以下要求生成一份完整试卷（使用结构化输出格式）。

年级：{req.grade}
科目：{req.subject}
知识点：{kps}
难度：{req.difficulty}

题型与数量要求：
{req_lines}

硬性要求：
1. 按题型分组输出到 question_types 数组；每组包含 question_type 与 questions。
2. 【单选题】每道题必须包含：question_type、question_no、question_text、options（**必须且恰好4个字符串，按 A、B、C、D 顺序**）、answer（用 A/B/C/D 字母表示）、solution。
3. 【填空题】每道题必须包含：question_type、question_no、question_text、answer（填空内容的准确答案）、solution。**填空题不需要 options 字段**。
4. 单选题的选项必须使用 A. xxx / B. xxx / C. xxx / D. xxx 格式，选项内容互不重复。
5. 选择题的question_text 中应包含“(    )”表示选择题的空白位置。
6. 填空题的 question_text 中应包含下划线“______”表示填空位置。
7. 所有题目的 question_no 从1开始全局连续递增。
8. 题干表述清晰，答案必须与选项或填空内容一致。
9. 难度分类：
    - 低难度：基础计算，无综合题
    - 中难度：2个知识点组合
    - 高难度：综合应用 + 多步骤推理
10. 必须进行结果自检：
    - 答案必须正确且唯一；
    - 选择题必须能从选项中唯一确定答案；
    - 填空题答案必须准确且无歧义；
    - 解析必须与答案一致，不得出现矛盾；
11. 禁止出现以下问题：
    - 无正确答案
    - 多个正确答案
    - 答案与解析不一致
    - 解析中出现“可能有误”“需要检查”等不确定表述
12. 在生成最终结果前，请先在内部完成逐题校验，确认无误后再输出。

请严格按照上述区分输出。
"""
    if validation_error:
        base += f"\n上次输出校验失败，请修正：{validation_error}\n请重新输出**整份试卷**的完整结构化结果。"
    return base


def flatten_questions(output: ExamOutput) -> list[ExamQuestionStructured]:
    flat: list[ExamQuestionStructured] = []
    for section in output.question_types:
        for q in section.questions:
            qtype = (q.question_type or section.question_type or "").strip()
            flat.append(q.model_copy(update={"question_type": qtype}))
    flat.sort(key=lambda x: x.question_no)
    return flat


def validate_exam_output(output: ExamOutput | None) -> str | None:
    '''验证模型输出的试卷是否符合要求，返回 validation_error 字段说明错误原因（无误则为 None）。'''
    
    if output is None:
        return "模型未返回有效结构化试卷"
    flat = flatten_questions(output)
    if not flat:
        return "试卷中没有题目"
    nos = [q.question_no for q in flat]
    if len(set(nos)) != len(nos):
        return "题号重复"
    if nos != list(range(1, len(nos) + 1)):
        return f"题号必须从1连续递增到{len(nos)}，当前为 {nos}"
    for q in flat:
        if "单选" in q.question_type or "多选" in q.question_type:
            if q.options is None or len(q.options) != 4:
                return f"第{q.question_no}题选项数量必须为4"
        else:
            if q.options is not None:
                return f"第{q.question_no}题不支持选项"
        if not q.question_text.strip():
            return f"第{q.question_no}题题干为空"
        if not q.answer.strip():
            return f"第{q.question_no}题答案为空"
        if not q.solution.strip():
            return f"第{q.question_no}题解题过程为空"
        if "单选题" in q.question_type:
            ans = q.answer.strip().upper()
            if ans not in _OPTION_KEYS:
                # 允许答案与选项文本直接匹配
                if q.answer.strip() not in q.options:
                    return f"第{q.question_no}题单选题答案必须是 A-D 或与某一选项文本一致"
    return None


def _prepare_messages(state: ExamGenState) -> dict[str, Any]:
    feedback = (state.get("expert_review_feedback") or "").strip()
    structured = state.get("structured")
    if feedback and structured is not None:
        out_json = structured.model_dump_json(ensure_ascii=False)
        user_text = _build_repair_user_prompt(feedback, out_json)
        sys = SystemMessage(
            content=(
                "你是一位经验丰富的教师与命题专家。你必须严格遵守用户的试卷结构与字段要求，"
                "输出符合给定 JSON Schema 的结构化数据，不要输出任何多余说明文字。"
            )
        )
        human = HumanMessage(content=user_text)
        return {
            "messages": [sys, human],
            "expert_review_feedback": None,
            "validation_error": None,
        }

    req = ExamGenerateRequest(
        grade=state["grade"],
        subject=state["subject"],
        knowledge_points=state["knowledge_points"],
        difficulty=state["difficulty"],
        question_type_requirements=state.get("question_type_requirements"),
    )
    user_text = _build_user_prompt(req, state.get("validation_error"))
    sys = SystemMessage(
        content=(
            "你是一位经验丰富的教师与命题专家。你必须严格遵守用户的试卷结构与字段要求，"
            "输出符合给定 JSON Schema 的结构化数据，不要输出任何多余说明文字。"
            "在输出前必须进行严格自检："
            "1. 每一道题必须确保答案正确；"
            "2. 选择题必须保证四个选项中有且仅有一个正确答案；"
            "3. 不允许出现无正确答案或多个正确答案；"
            "4. 解析过程必须能够推导或解释出最终答案；"
            "5. 题目与答案必须符合对应学科与年级的合理难度范围。"
        )
    )
    human = HumanMessage(content=user_text)
    logger.info("生成试卷提示词:%s",[sys,human])
    return {"messages": [sys, human]}


def _make_structured_llm(settings: Settings):
    kwargs: dict[str, Any] = {
        "model": settings.deepseek_model_name,
        "timeout": settings.deepseek_llm_timeout_seconds,
        "max_retries": 0,
    }
    if settings.deepseek_openai_api_key:
        kwargs["api_key"] = settings.deepseek_openai_api_key
    if settings.deepseek_openai_api_base:
        kwargs["base_url"] = settings.deepseek_openai_api_base
    llm = ChatOpenAI(**kwargs)
    # function_calling 对复杂嵌套 schema 兼容性更好
    return llm.with_structured_output(ExamOutput, method="function_calling")


def _make_expert_text_llm(settings: Settings) -> ChatOpenAI:
    kwargs: dict[str, Any] = {
        "model": settings.qwen_model_name,
        "timeout": settings.qwen_llm_timeout_seconds,
        "max_retries": 0,
    }
    key = (settings.qwen_openai_api_key or "").strip()
    if key:
        kwargs["api_key"] = key
    base = settings.qwen_openai_api_base
    if base:
        kwargs["base_url"] = base
    return ChatOpenAI(**kwargs)


def invoke_expert_review(settings: Settings, output: ExamOutput) -> str:
    """Plain-text expert review (Qwen on DashScope). Exposed for tests."""
    exam_json = output.model_dump_json(ensure_ascii=False)
    prompt = _build_expert_review_user_prompt(exam_json)
    llm = _make_expert_text_llm(settings)
    resp = llm.invoke([HumanMessage(content=prompt)])
    if isinstance(resp, AIMessage):
        c = resp.content
        return c if isinstance(c, str) else "".join(str(x) for x in c)
    return str(getattr(resp, "content", "") or "")


def _expert_review_node(state: ExamGenState, *, settings: Settings) -> dict[str, Any]:
    logger.info("开始专家校验，当前状态: %s", state)
    if state.get("expert_terminal_error"):
        return {}
    out = state.get("structured")
    if not isinstance(out, ExamOutput):
        return {"expert_terminal_error": "内部错误：专家校验前无有效试卷"}

    key = (settings.qwen_openai_api_key or "").strip()
    if not key:
        return {
            "expert_terminal_error": "未配置 QWEN_OPENAI_API_KEY，无法进行专家校验",
        }

    text = invoke_expert_review(settings, out).strip()
    logger.info("专家校验结果: %s", text)
    if _expert_response_is_ok(text):
        return {
            "expert_review_feedback": None,
            "expert_review_last_response": text,
        }

    prev = int(state.get("expert_review_round") or 0)
    new_round = prev + 1
    if new_round > settings.qwen_expert_max_rounds:
        snippet = text[:2000] + ("…" if len(text) > 2000 else "")
        return {
            "expert_terminal_error": (
                f"专家校验未通过且已达最大修复次数（{settings.qwen_expert_max_rounds}）。"
                f"最后一次专家意见摘要如下：\n{snippet}"
            ),
            "expert_review_last_response": text,
            "expert_review_round": new_round,
        }

    return {
        "expert_review_feedback": text,
        "expert_review_round": new_round,
        "expert_review_last_response": text,
    }


def _call_llm(state: ExamGenState, *, settings: Settings) -> dict[str, Any]:
    logger.info("开始调用生成试卷模型: %s", ExamGenState)
    structured_llm = _make_structured_llm(settings)
    structured = structured_llm.invoke(state["messages"])
    logger.info("生成试卷模型返回值: %s", structured)
    attempts = state.get("attempts", 0) + 1
    return {"structured": structured, "attempts": attempts}


def _validate(state: ExamGenState) -> dict[str, Any]:
    '''验证模型输出的试卷是否符合要求，返回 validation_error 字段说明错误原因（无误则为 None）。'''
    
    logger.info(f"开始验证生成试卷返回的[structured],%s",state.get("structured"))
    err = validate_exam_output(state.get("structured"))
    logger.info(f"验证结果,%s",err)
    out: dict[str, Any] = {"validation_error": err}
    if err:
        out["expert_review_feedback"] = None
    return out


def _route_after_validate(state: ExamGenState, *, settings: Settings) -> Literal["expert", "retry", "fail"]:
    '''验证后判断路由方向，如果验证通过则进入专家校验；如果验证未通过但未超出重试次数则进入重试；否则判定失败。'''
    
    if state.get("expert_terminal_error"):
        return "fail"
    if not state.get("validation_error"):
        return "expert"
    max_attempts = 1 + settings.max_llm_retries
    if state.get("attempts", 0) < max_attempts:
        return "retry"
    return "fail"


def _route_after_expert(state: ExamGenState, *, settings: Settings) -> Literal["success", "repair", "fail"]:
    if state.get("expert_terminal_error"):
        return "fail"
    last = (state.get("expert_review_last_response") or "").strip()
    if _expert_response_is_ok(last):
        return "success"
    if int(state.get("expert_review_round") or 0) > settings.qwen_expert_max_rounds:
        return "fail"
    return "repair"


def build_exam_graph(settings: Settings | None = None):
    settings = settings or get_settings()

    def call_llm_node(s: ExamGenState) -> dict[str, Any]:
        return _call_llm(s, settings=settings)

    def expert_node(s: ExamGenState) -> dict[str, Any]:
        return _expert_review_node(s, settings=settings)

    def route_validate(s: ExamGenState) -> Literal["expert", "retry", "fail"]:
        return _route_after_validate(s, settings=settings)

    def route_expert(s: ExamGenState) -> Literal["success", "repair", "fail"]:
        return _route_after_expert(s, settings=settings)

    g = StateGraph(ExamGenState)
    g.add_node("prepare", _prepare_messages)
    g.add_node("llm", call_llm_node)
    g.add_node("validate", _validate)
    g.add_node("expert_review", expert_node)
    g.set_entry_point("prepare")
    g.add_edge("prepare", "llm")
    g.add_edge("llm", "validate")
    g.add_conditional_edges(
        "validate",
        route_validate,
        {"expert": "expert_review", "retry": "prepare", "fail": END},
    )
    g.add_conditional_edges(
        "expert_review",
        route_expert,
        {"success": END, "repair": "prepare", "fail": END},
    )
    graph = g.compile()
    #  可启用以下语句调试图形结构：graph.get_graph().draw_png("graph.png")
    return graph

def run_exam_generation(req: ExamGenerateRequest, settings: Settings | None = None) -> tuple[ExamOutput | None, str | None, int]:
    """
    返回 (output, error_message, attempts)。
    attempts 为 DeepSeek 结构化生成调用次数（含修复轮）。
    error_message 包含 Python 校验失败、专家不可用、专家未通过且超限等。
    """
    settings = settings or get_settings()
    graph = build_exam_graph(settings)
    initial: ExamGenState = {
        "grade": req.grade,
        "subject": req.subject,
        "knowledge_points": req.knowledge_points,
        "difficulty": req.difficulty,
        "question_type_requirements": req.question_type_requirements,
        "attempts": 0,
        "expert_review_round": 0,
    }
    final = graph.invoke(initial)
    out = final.get("structured")
    err = final.get("expert_terminal_error") or final.get("validation_error")
    attempts = int(final.get("attempts") or 0)
    if err:
        return None, err, attempts
    return out, None, attempts


def exam_output_to_json_dict(output: ExamOutput) -> dict:
    return output.model_dump(mode="json")

