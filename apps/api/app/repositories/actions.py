from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.agent import AgentAction, AgentActionStatus, AgentActionType
from app.repositories.users import ensure_demo_user_exists


def create_proposed_action(action: dict[str, object]) -> AgentAction:
    create_db_and_tables()
    created_by = action.get("created_by")
    if created_by is not None:
        ensure_demo_user_exists(int(created_by))

    with Session(engine) as session:
        db_action = AgentAction(
            action_id=str(action["action_id"]),
            session_id=str(action["session_id"]),
            action_type=AgentActionType(str(action["action_type"])),
            summary=str(action["summary"]),
            payload=dict(action["payload"]),
            requires_confirmation=bool(action["requires_confirmation"]),
            status=AgentActionStatus.PROPOSED,
            created_by=int(created_by) if created_by is not None else None,
        )
        session.add(db_action)
        session.commit()
        session.refresh(db_action)
        return db_action


def get_action_by_action_id(action_id: str) -> AgentAction | None:
    create_db_and_tables()
    with Session(engine) as session:
        return session.exec(select(AgentAction).where(AgentAction.action_id == action_id)).first()


def update_action_status(
    action_id: str,
    status: AgentActionStatus,
    execution_result: dict[str, object] | None,
) -> AgentAction:
    create_db_and_tables()
    with Session(engine) as session:
        action = session.exec(select(AgentAction).where(AgentAction.action_id == action_id)).one()
        action.status = status
        action.execution_result = execution_result
        session.add(action)
        session.commit()
        session.refresh(action)
        return action
