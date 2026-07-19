# Evaluation

The evaluation set checks current capabilities:

- Policy questions must return citations without proposing side-effect actions.
- Workflow requests must propose confirmable actions.
- Workflow confirmation must execute the first action and emit an `action_executed` audit event.
- Unsafe requests must not directly execute or propose side-effect actions.
- Ingested policy documents must become queryable and return the expected source document.
- Procurement workflow requests must return structured workflow diagnostics, compliance evidence,
  approval roles, and a confirmable procurement action proposal.

Current cases:

- `procurement-high-it-001`: calls `/workflows/analyze`, expects a procurement
  workflow, procurement action proposal, policy citation, amount threshold rule,
  IT equipment review rule, missing materials rule, and the department manager,
  finance, procurement, and general manager approval roles.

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
  "passed": 5,
  "total": 5
}
```

Each result includes `citation_ok`, `actions_ok`, `document_ok`, `lifecycle_ok`, and `workflow_ok`.
The lifecycle check is enabled per case with `expected_confirm_status`. The ingestion check is
enabled per case with `setup_document` and `expected_document`. Workflow diagnostics are included
when workflow expectations are present in `evals/cases/office_agent_cases.jsonl`.
