from app.services.action_service import confirm_action
from app.services.workflow_instance_service import list_workflows
from app.services.workflow_service import WorkflowAnalysisService


DEMO_SEED_CASES = [
    {
        "session_id": "demo-seed-procurement-missing",
        "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        "confirm": False,
    },
    {
        "session_id": "demo-seed-procurement-ready",
        "message": "我想采购 2 个办公椅，预算 3000 元，供应商 办公家具供应商，报价单 Q-CHAIR-001，给运营组新同事使用。",
        "confirm": True,
    },
]


def seed_demo_workspace() -> dict[str, object]:
    existing_session_ids = {
        str(workflow["session_id"]) for workflow in list_workflows()
    }
    seeded_workflows = []

    for demo_case in DEMO_SEED_CASES:
        session_id = str(demo_case["session_id"])
        if session_id in existing_session_ids:
            continue

        result = WorkflowAnalysisService().analyze(
            session_id=session_id,
            user_id=1,
            message=str(demo_case["message"]),
            workflow_type="procurement_request",
        )
        if demo_case["confirm"]:
            confirm_action(str(result.proposed_actions[0]["action_id"]))
        seeded_workflows.append(result.workflow_id)

    return {
        "seeded_workflows": len(seeded_workflows),
        "workflow_ids": seeded_workflows,
    }
