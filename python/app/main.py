from __future__ import annotations
"""FastAPI 应用入口与日志配置。"""

import logging
import sys

# 更详细的配置
def setup_logging():
    """配置并初始化应用日志。

    日志同时输出到控制台和本地文件，不同处理器使用不同的输出等级。
    """
    formatter = logging.Formatter(
        fmt='%(asctime)s | %(levelname)-8s | %(name)s | %(filename)s:%(lineno)d | %(funcName)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 控制台 Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    
    # 文件 Handler
    file_handler = logging.FileHandler('websocket.log', encoding='utf-8')
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)  # 文件记录更详细的日志
    
    # 配置 root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    
    # 移除已有 Handler，避免重复
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    return root_logger

# 在应用启动时调用
setup_logging()
logger = logging.getLogger(__name__)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.exam import router as exam_router
from app.api.grading import router as grading_router
from app.core.config import get_settings
from app.db.session import init_db
from app import fiddlerConfiger
from app.services.exam_generator import build_exam_graph
from langchain_core.runnables.graph import MermaidDrawMethod

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        logger.info("Database tables ensured.")
    except Exception as e:  # pragma: no cover
        logger.warning("init_db skipped or failed: %s", e)
    yield


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用实例。"""
    settings = get_settings()
    app = FastAPI(title=settings.app_title, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(exam_router)
    app.include_router(grading_router)
    return app


app = create_app()
