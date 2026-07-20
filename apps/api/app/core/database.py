from collections.abc import Generator

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings


def _connect_args(database_url: str) -> dict[str, object]:
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


engine = create_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=not settings.database_url.startswith("sqlite"),
    connect_args=_connect_args(settings.database_url),
)


def _import_domain_models() -> None:
    from app.domain import (  # noqa: F401
        agent,
        approvals,
        audit,
        documents,
        organization,
        procurement,
        todos,
        users,
        workflows,
    )


def create_db_and_tables() -> None:
    _import_domain_models()
    SQLModel.metadata.create_all(engine)


def reset_database() -> None:
    _import_domain_models()
    if settings.database_url.startswith("sqlite"):
        with engine.begin() as connection:
            connection.execute(text("PRAGMA foreign_keys=OFF"))
            for table in reversed(list(SQLModel.metadata.tables.values())):
                table.drop(bind=connection, checkfirst=True)
            connection.execute(text("PRAGMA foreign_keys=ON"))
    else:
        SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    create_db_and_tables()
    with Session(engine) as session:
        yield session
