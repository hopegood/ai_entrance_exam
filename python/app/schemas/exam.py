from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExamQuestionStructured(BaseModel):
    """LLM 生成的单个题目结构化输出。"""

    question_type: str = Field(..., description="题型，如：单选题、填空题")
    question_no: int = Field(..., ge=1, description="题号，从1开始连续")
    question_text: str = Field(..., description="题干")
    options: list[str] | None = Field(
        None,
        min_length=4,
        max_length=4,
        description="四个选项文本，按 A-D 顺序",
    )
    answer: str = Field(..., description="标准答案，单选题可为 A/B/C/D 或选项内容")
    solution: str = Field(..., description="解题过程与解析")


class QuestionTypeSection(BaseModel):
    """结构：ExamOutput -> question_types[] -> questions[]"""

    question_type: str = Field(..., description="该分组题型名称")
    questions: list[ExamQuestionStructured] = Field(default_factory=list)


class ExamOutput(BaseModel):
    """LangChain 结构化输出的根模型。"""

    model_config = ConfigDict(populate_by_name=True)

    title: str | None = Field(default=None, description="试卷标题（可选）")
    question_types: list[QuestionTypeSection] = Field(
        ...,
        description="按题型分组的题目列表",
    )


# --- API 请求 / 响应 ---


class ExamGenerateRequest(BaseModel):
    grade: str = Field(..., description="年级")
    subject: str = Field(..., description="科目")
    knowledge_points: list[str] = Field(..., min_length=1, description="知识点")
    difficulty: str = Field(..., description="难度")
    question_type_requirements: dict[str, int] | None = Field(
        default=None,
        description='题型与数量，如 {"单选题": 5, "填空题": 3}',
    )


class QuestionOptionResponse(BaseModel):
    option_key: str
    content: str

    model_config = ConfigDict(from_attributes=True)


class QuestionResponse(BaseModel):
    question_type: str
    question_no: int
    question_text: str
    options: list[QuestionOptionResponse]
    answer: str
    solution: str

    model_config = ConfigDict(from_attributes=True)


class ExamDetailResponse(BaseModel):
    id: int
    title: str | None = None
    grade: str
    subject: str
    difficulty: str
    knowledge_points: list[str] | None
    status: str
    model_name: str | None
    retry_count: int
    questions: list[QuestionResponse]

    model_config = ConfigDict(from_attributes=True)


class ExamGenerateResponse(BaseModel):
    exam_id: int
    exam: ExamDetailResponse
