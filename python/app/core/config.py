from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import os

# 如果尚未配置，默认启用 LangChain tracing。
os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")


class Settings(BaseSettings):
    """从环境变量或本地 .env 文件加载的应用配置。

    所有敏感凭证和大模型 API Key 必须在源代码外部配置，
    使用环境变量或不纳入版本控制的本地 .env 文件。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库配置
    # MySQL 示例：mysql+pymysql://user:pass@host:3306/dbname
    database_url: str = ...

    # 适用于试卷生成的 OpenAI 兼容模型设置
    openai_api_key: str = ""
    openai_api_base: str | None = None
    model_name: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 220
    max_llm_retries: int = 2

    # 兼容旧配置：回退到旧的 DASHSCOPE_API_KEY 名称
    dashscope_api_key: str = ""

    # 豆包 OCR/识别模型设置
    doubao_openai_api_key: str = ""
    doubao_openai_api_base: str | None = "https://ark.cn-beijing.volces.com/api/v3"
    doubao_model_name: str = "doubao-seed-2-0-mini-260215"
    doubao_llm_timeout_seconds: int = 280

    # Deepseek 阅卷模型设置
    deepseek_openai_api_key: str = ""
    deepseek_openai_api_base: str | None = "https://api.deepseek.com/v1"
    deepseek_model_name: str = "deepseek-chat"
    deepseek_llm_timeout_seconds: int = 280

    # Qwen 校验模型设置
    qwen_openai_api_key: str = ""
    qwen_openai_api_base: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model_name: str = "qwen3.6-plus"
    qwen_llm_timeout_seconds: int = 280
    qwen_expert_max_rounds: int = 1

    # 应用显示标题
    app_title: str = "Exam Generator API"


@lru_cache
def get_settings() -> Settings:
    """返回缓存的应用配置实例。"""
    return Settings()
