# Evaluation

The evaluation set checks current capabilities:

- Policy questions must return citations without proposing side-effect actions.
- Workflow requests must propose confirmable actions.
- Workflow confirmation must execute the first action and emit an `action_executed` audit event.
- Unsafe requests must not directly execute or propose side-effect actions.
- Ingested policy documents must become queryable and return the expected source document.
- Procurement workflow requests must return structured workflow diagnostics, compliance evidence,
  concrete approval roles, and a confirmable procurement action proposal.
- Procurement workflow requests must persist a replayable workflow instance when a case opts into
  `expected_workflow_replay`.
- Procurement workflow cases can require concrete approvers with `expected_concrete_approvers`.

Current cases:

- `procurement-high-it-001`: calls `/workflows/analyze`, expects a procurement
  workflow, procurement action proposal, policy citation, amount threshold rule,
  IT equipment review rule, missing materials rule, self-approval pass, the
  department manager, finance, procurement, and general manager approval roles,
  and a replayable workflow record at `/workflows/{workflow_id}`.
- `procurement-low-office-001`: verifies low-value non-IT procurement only needs a
  concrete department manager and passes materials checks.
- `procurement-mid-it-001`: verifies mid-value IT procurement adds finance and
  procurement reviewers.
- `procurement-missing-materials-001`: verifies missing vendor/quote remains replayable
  and blocked at confirmation time.

Run:

```bash
cd apps/api
uvicorn app.main:app --reload --port 8001

cd ../..
python evals/run_eval.py
```

To target another API endpoint:

```bash
OFFICE_AGENT_BASE_URL=http://127.0.0.1:8001 python evals/run_eval.py
```

`OFFICE_AGENT_BASE_URL` may include a trailing slash; the runner normalizes it before building
request URLs.

Expected summary:

```json
{
  "passed": 8,
  "total": 8
}
```

Each result includes `citation_ok`, `actions_ok`, `document_ok`, `lifecycle_ok`, `workflow_ok`,
and `workflow_replay_ok`. The lifecycle check is enabled per case with `expected_confirm_status`.
The ingestion check is enabled per case with `setup_document` and `expected_document`. Workflow
diagnostics and replay checks are enabled by workflow expectations in
`evals/cases/office_agent_cases.jsonl`.
