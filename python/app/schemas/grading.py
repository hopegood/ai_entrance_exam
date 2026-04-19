from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _coerce_str_json_list(v: Any, field: str) -> Any:
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        s = v.strip()
        try:
            parsed = json.loads(s)
        except json.JSONDecodeError as e:
            raise ValueError(f"{field} 须为列表或合法 JSON 数组字符串") from e
        if not isinstance(parsed, list):
            raise ValueError(f"{field} 的 JSON 须为数组")
        return parsed
    return v


class KnowledgeMasteryItem(BaseModel):
    name: str = Field(..., description="知识点名称")
    percent: int = Field(..., ge=0, le=100, description="掌握程度 0-100")


class DoubaoQuestion(BaseModel):
    question_no: int = Field(..., ge=1)
    question_type: str = Field(..., description="单选题 或 填空题")
    question_content: str = Field(..., description="题干内容")
    options: list[str] = Field(default_factory=list, description="题目选项")
    student_answer: str | None = Field(default=None, description="学生填涂/作答内容")


class DoubaoRecognitionResult(BaseModel):
    student_name: str | None = Field(default=None, description="从试卷中识别到的学生姓名")
    raw_text: str = Field(default="", description="原始OCR文本或原始识别文本")
    questions: list[DoubaoQuestion] = Field(default_factory=list, description="识别到的题目列表")

    @field_validator("questions", mode="before")
    @classmethod
    def _questions_allow_json_str(cls, v: Any) -> Any:
        return _coerce_str_json_list(v, "questions")


class ValidationResult(BaseModel):
    is_valid: bool = Field(..., description="是否通过校验")
    issues: list[str] = Field(default_factory=list, description="校验问题列表")
    need_regrade: bool = Field(default=False, description="是否需要重新评改一次")

    @field_validator("issues", mode="before")
    @classmethod
    def _issues_allow_json_str(cls, v: Any) -> Any:
        return _coerce_str_json_list(v, "issues")


class GradingPerQuestion(BaseModel):
    question_no: int = Field(..., ge=1)
    question_type: str = Field(..., description="单选题 或 填空题")
    points_earned: float = Field(..., ge=0, le=4, description="本题得分，仅允许 0 或 4")
    standard_answer: str = Field(..., description="标准答案（单选如 A；填空题为参考答案文本）")
    student_answer: str = Field(..., description="从卷面识别到的学生作答")
    is_correct: bool


class GradingLLMOutput(BaseModel):
    """LangChain 结构化输出根模型（视觉阅卷）。"""

    model_config = ConfigDict(populate_by_name=True)

    inferred_student_name: str | None = Field(
        default=None,
        description="若卷面或姓名栏可识别则填写，否则 null",
    )
    question_count: int = Field(..., ge=1, description="试卷中单选题与填空题总题数")
    questions: list[GradingPerQuestion] = Field(
        ...,
        description="每道题的判分结果，题号与卷面一致",
    )
    paper_total_score: float = Field(..., ge=0, description="应等于 4 * question_count")
    student_score: float = Field(..., ge=0, description="学生总得分，应等于各题 points_earned 之和")
    student_true_level: str = Field(..., description="对学生真实水平的简短结论，如：基础薄弱/中等/良好")
    recommended_class: str = Field(..., description="推荐班级层级，如：基础班/提高班/尖子班")
    knowledge_mastery: list[KnowledgeMasteryItem] = Field(
        ...,
        description="各知识点掌握百分比；若教师未提供知识点则从卷面归纳",
    )
    learning_analysis_report: str = Field(..., description="学情分析报告正文，可用 Markdown")
    parent_communication_advice: str = Field(..., description="可直接转发给家长的沟通话术")

    @field_validator("questions", mode="before")
    @classmethod
    def _questions_allow_json_str(cls, v: Any) -> Any:
        """部分多模态模型在 tool/JSON 里把 questions 序列化成字符串，需先解析。"""
        return _coerce_str_json_list(v, "questions")

    @field_validator("knowledge_mastery", mode="before")
    @classmethod
    def _knowledge_mastery_allow_json_str(cls, v: Any) -> Any:
        return _coerce_str_json_list(v, "knowledge_mastery")


class GradingAnalyzeResponse(BaseModel):
    """返回给前端的阅卷分析接口响应模型。"""

    student_name: str | None = None
    grade: str
    subject: str
    difficulty: str
    paper_total_score: float
    student_score: float
    student_true_level: str
    recommended_class: str
    knowledge_mastery: list[KnowledgeMasteryItem]
    parent_communication_advice: str
    learning_analysis_report: str
    model_name: str | None = None
    attempts: int = 1
