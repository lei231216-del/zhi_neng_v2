from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.audit import AuditEvent
from app.repositories.users import ensure_demo_user_exists


def create_audit_event(
    session_id: str,
    event_type: str,
    payload: dict[str, object],
    actor_id: int | None = None,
) -> AuditEvent:
    create_db_and_tables()
    if actor_id is not None:
        ensure_demo_user_exists(actor_id)
    with Session(engine) as session:
        event = AuditEvent(
            session_id=session_id,
            event_type=event_type,
            actor_id=actor_id,
            payload=payload,
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


def list_audit_events(session_id: str) -> list[AuditEvent]:
    create_db_and_tables()
    with Session(engine) as session:
        return list(
            session.exec(
                select(AuditEvent)
                .where(AuditEvent.session_id == session_id)
                .order_by(AuditEvent.created_at)
            )
        )
