from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.db.base import Base

_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def _ensure_engine() -> None:
    """首次使用时创建 SQLAlchemy 引擎和会话工厂。"""
    global _engine, _SessionLocal
    if _engine is None:
        settings = get_settings()
        url = settings.database_url
        print("url", url)
        if url.startswith("sqlite"):
            # :memory: 需要 StaticPool，以便所有线程/连接共享同一个数据库（用于 FastAPI TestClient）。
            _engine = create_engine(
                url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
        else:
            _engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_recycle=3600,
                echo=False,
            )
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


def reset_engine() -> None:
    """释放当前引擎并重置缓存设置。

    当测试中 DATABASE_URL 在不同运行之间变化时，此函数很有用。
    """
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
    get_settings.cache_clear()


def get_engine():
    """返回全局 SQLAlchemy 引擎实例，如有必要则创建它。"""
    _ensure_engine()
    assert _engine is not None
    return _engine


def init_db() -> None:
    """为所有注册的 ORM 模型创建数据库表。"""
    Base.metadata.create_all(bind=get_engine())


def get_db() -> Generator[Session, None, None]:
    """为 FastAPI 依赖注入提供数据库会话。"""
    _ensure_engine()
    assert _SessionLocal is not None
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
