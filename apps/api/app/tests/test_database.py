from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine, reset_database
from app.domain.agent import AgentAction, AgentActionType


def setup_function() -> None:
    reset_database()


def test_database_persists_json_action_payload():
    create_db_and_tables()

    with Session(engine) as session:
        action = AgentAction(
            action_id="db-action-1",
            session_id="db-session",
            action_type=AgentActionType.CREATE_TODO,
            summary="Create manager todo",
            payload={"title": "Review leave request"},
        )
        session.add(action)
        session.commit()

    with Session(engine) as session:
        stored_action = session.exec(
            select(AgentAction).where(AgentAction.action_id == "db-action-1")
        ).one()

    assert stored_action.payload["title"] == "Review leave request"
