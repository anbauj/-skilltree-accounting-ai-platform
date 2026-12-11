import uuid
from datetime import datetime, timezone
from typing import Generator
from sqlalchemy import create_engine, DateTime, String
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session, Mapped, mapped_column
from src.core.config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False
)

SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

Base = declarative_base()


def utcnow_naive() -> datetime:
    """Returns consistent UTC datetime as naive for cross-DB (SQLite/Postgres) safety."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BaseModel(Base):
    __abstract__ = True

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow_naive,
        onupdate=utcnow_naive
    )


def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    import src.models.tenant  # noqa: F401
    import src.models.client  # noqa: F401
    import src.models.document  # noqa: F401
    import src.models.workflow  # noqa: F401
    import src.models.audit  # noqa: F401
    import src.models.agent  # noqa: F401
    import src.models.knowledge  # noqa: F401
    Base.metadata.create_all(bind=engine)
    from src.core.migrations import MigrationAndRLSManager
    MigrationAndRLSManager.run_migrations(engine)
