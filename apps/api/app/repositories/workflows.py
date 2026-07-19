from datetime import datetime, timezone

from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.workflows import WorkflowInstance, WorkflowInstanceStatus


def create_workflow_instance(workflow: dict[str, object]) -> WorkflowInstance:
    create_db_and_tables()
    with Session(engine) as session:
        instance = WorkflowInstance(
            workflow_id=str(workflow["workflow_id"]),
            session_id=str(workflow["session_id"]),
            user_id=int(workflow["user_id"]),
            workflow_type=str(workflow["workflow_type"]),
            status=WorkflowInstanceStatus(str(workflow["status"])),
            title=str(workflow["title"]),
            summary=str(workflow["summary"]),
            draft=dict(workflow["draft"]),
            rag_answer=dict(workflow["rag_answer"]),
            citations=list(workflow["citations"]),
            compliance_results=list(workflow["compliance_results"]),
            approval_chain=list(workflow["approval_chain"]),
            proposed_action_ids=list(workflow["proposed_action_ids"]),
            trace=list(workflow["trace"]),
        )
        session.add(instance)
        session.commit()
        session.refresh(instance)
        return instance


def get_workflow_by_workflow_id(workflow_id: str) -> WorkflowInstance | None:
    create_db_and_tables()
    with Session(engine) as session:
        return session.exec(
            select(WorkflowInstance).where(WorkflowInstance.workflow_id == workflow_id)
        ).first()


def list_workflow_instances(limit: int = 20) -> list[WorkflowInstance]:
    create_db_and_tables()
    with Session(engine) as session:
        return list(
            session.exec(
                select(WorkflowInstance)
                .order_by(WorkflowInstance.created_at.desc())
                .limit(limit)
            )
        )


def update_workflows_for_action_id(
    action_id: str,
    status: WorkflowInstanceStatus,
) -> list[WorkflowInstance]:
    create_db_and_tables()
    updated_instances: list[WorkflowInstance] = []
    with Session(engine) as session:
        instances = session.exec(select(WorkflowInstance)).all()
        for instance in instances:
            if action_id not in instance.proposed_action_ids:
                continue
            instance.status = status
            instance.updated_at = datetime.now(timezone.utc)
            session.add(instance)
            updated_instances.append(instance)
        session.commit()
        for instance in updated_instances:
            session.refresh(instance)
        return updated_instances

