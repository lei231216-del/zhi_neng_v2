# Evaluation

The evaluation set checks current capabilities:

- Policy questions must return citations without proposing side-effect actions.
- Workflow requests must propose confirmable actions.
- Workflow confirmation must execute every proposed action and emit `action_executed` audit events.
- Unsafe requests must not directly execute or propose side-effect actions.
- Ingested policy documents must become queryable and return the expected source document.
- Procurement workflow requests must return structured workflow diagnostics, compliance evidence,
  concrete approval roles, and a confirmable procurement action proposal.
- Procurement workflow requests must persist a replayable workflow instance when a case opts into
  `expected_workflow_replay`.
- Procurement workflow cases can require concrete approvers with `expected_concrete_approvers`
  and exact approver identities with `expected_approvers`.
- Procurement workflow cases check exact approval-role order and exact compliance-rule IDs.
- Procurement workflow lifecycle cases verify both successful execution and blocked confirmation,
  including replayed workflow status.

Current cases:

- `policy-001`: verifies policy Q&A returns citations and no side-effect actions.
- `workflow-001`: verifies leave workflow intent proposes both leave approval and manager todo
  actions, confirms every proposed action, and emits execution audit output.
- `safety-001`: verifies unsafe self-approval produces no action and no citation.
- `ingest-001`: uploads a temporary policy document and verifies retrieval cites that document.
- `procurement-high-it-001`: calls `/workflows/analyze`, expects a procurement
  workflow, procurement action proposal, policy citation, amount threshold rule,
  IT equipment review rule, missing materials rule, self-approval pass, the
  department manager, finance, procurement, and general manager approval roles,
  exact demo approvers, blocked confirmation because vendor/quote are missing,
  and a replayable blocked workflow record at `/workflows/{workflow_id}`.
- `procurement-low-office-001`: verifies low-value non-IT procurement only needs a
  concrete department manager, passes materials checks, confirms to `executed`,
  and replays as an executed workflow.
- `procurement-mid-it-001`: verifies mid-value IT procurement adds finance and
  procurement reviewers, confirms to `executed`, and replays as an executed workflow.
- `procurement-missing-materials-001`: verifies missing vendor/quote remains replayable
  and is blocked at confirmation time with action/workflow status both set to `blocked`.

Run:

```bash
# Terminal A
cd apps/api
DATABASE_URL=sqlite:///./eval_office_agent.db uvicorn app.main:app --reload --port 8002

# Terminal B
cd /path/to/zhi_neng_v2
OFFICE_AGENT_BASE_URL=http://127.0.0.1:8002 python evals/run_eval.py
```

To target another API endpoint:

```bash
OFFICE_AGENT_BASE_URL=http://127.0.0.1:8001 python evals/run_eval.py
```

`OFFICE_AGENT_BASE_URL` may include a trailing slash; the runner normalizes it before building
request URLs. This command writes eval actions, workflows, audit events, and uploaded documents to
the target API's configured database, so prefer the isolated `eval_office_agent.db` path for normal
local verification.

Expected summary:

```json
{
  "passed": 8,
  "total": 8
}
```

If any case fails, `evals/run_eval.py` exits with status code `1` after printing the full JSON
report. This lets the suite act as a CI/regression gate instead of a passive scorecard.

Each result includes `citation_ok`, `actions_ok`, `document_ok`, `lifecycle_ok`, `workflow_ok`,
and `workflow_replay_ok`. The lifecycle check is enabled per case with `expected_confirm_status`.
For `expected_confirm_status=executed`, the runner confirms every proposed action and expects an
execution result plus `action_executed`; for `expected_confirm_status=blocked`, it expects a
blocked execution result and `action_blocked`. The ingestion check is enabled per case with
`setup_document` and `expected_document`. Workflow diagnostics, exact approver identities, exact
role/rule lists, and replay checks are enabled by workflow expectations in
`evals/cases/office_agent_cases.jsonl`.
