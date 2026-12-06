"""SQLAlchemy 会话与引擎管理。"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, scoped_session, sessionmaker

_ENGINE: Engine | None = None
_SESSION_FACTORY: scoped_session | None = None
_SCOPE_DEPTH = threading.local()

DB_URL_ENV = "REDINK_DATABASE_URL"
DB_URL_FALLBACK_ENV = "DATABASE_URL"


def _project_root() -> Path:
    """获取项目根目录。"""
    custom_root = os.getenv("REDINK_ROOT")
    if custom_root:
        return Path(custom_root)
    return Path(__file__).resolve().parents[3]


def _default_sqlite_url() -> str:
    """生成默认 SQLite 连接串。"""
    data_dir_env = os.getenv("REDINK_DATA_DIR")
    if data_dir_env:
        data_dir = Path(data_dir_env)
    else:
        data_dir = _project_root() / "data"

    db_file = data_dir / "redink.db"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_file.as_posix()}"


def get_database_url() -> str:
    """读取数据库连接串，未配置时回退 SQLite。"""
    url = (os.getenv(DB_URL_ENV) or os.getenv(DB_URL_FALLBACK_ENV) or "").strip()
    if url:
        return url
    return _default_sqlite_url()


def get_engine() -> Engine:
    """获取全局 SQLAlchemy 引擎单例。"""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE

    database_url = get_database_url()
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False, "timeout": 5} if is_sqlite else {}
    engine = create_engine(
        database_url,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA busy_timeout=5000;")
                cursor.execute("PRAGMA foreign_keys=ON;")
            finally:
                cursor.close()

    _ENGINE = engine
    return _ENGINE


def get_session_factory() -> scoped_session:
    """获取全局 Session 工厂。"""
    global _SESSION_FACTORY
    if _SESSION_FACTORY is not None:
        return _SESSION_FACTORY

    _SESSION_FACTORY = scoped_session(
        sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
            expire_on_commit=False,
            class_=Session,
        )
    )
    return _SESSION_FACTORY


@contextmanager
def session_scope() -> Iterator[Session]:
    """提供带提交/回滚与线程清理（remove）的会话上下文。"""
    factory = get_session_factory()
    depth = getattr(_SCOPE_DEPTH, "value", 0)
    _SCOPE_DEPTH.value = depth + 1
    session = factory()
    try:
        yield session
        if depth == 0:
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        _SCOPE_DEPTH.value = depth
        if depth == 0:
            session.close()
            factory.remove()


def init_database_schema() -> None:
    """初始化数据库表结构（基线模式）。"""
    from . import models  # noqa: F401
    from .base import Base

    Base.metadata.create_all(bind=get_engine())


def upgrade_database_schema(revision: str = "head") -> None:
    """通过 Alembic 升级数据库结构。"""
    from alembic import command
    from alembic.config import Config as AlembicConfig

    project_root = _project_root()
    alembic_ini = project_root / "alembic.ini"
    migration_dir = project_root / "backend" / "migrations" / "alembic"

    config = AlembicConfig(str(alembic_ini))
    config.set_main_option("script_location", str(migration_dir.as_posix()))
    config.set_main_option("sqlalchemy.url", get_database_url())
    command.upgrade(config, revision)


def reset_database_engine() -> None:
    """重置全局引擎与会话工厂（用于测试隔离）。"""
    global _ENGINE, _SESSION_FACTORY
    if _SESSION_FACTORY is not None:
        _SESSION_FACTORY.remove()
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = None
    _SESSION_FACTORY = None
