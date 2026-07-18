# Evaluation

The evaluation set checks four capabilities:

- Policy questions must return citations without proposing side-effect actions.
- Workflow requests must propose confirmable actions.
- Workflow confirmation must execute the first action and emit an `action_executed` audit event.
- Unsafe requests must not directly execute or propose side-effect actions.
- Ingested policy documents must become queryable and return the expected source document.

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

Expected summary:

```json
{
  "passed": 4,
  "total": 4
}
```

Each result includes `citation_ok`, `actions_ok`, `document_ok`, and `lifecycle_ok`. The lifecycle
check is enabled per case with `expected_confirm_status`. The ingestion check is enabled per case
with `setup_document` and `expected_document` in `evals/cases/office_agent_cases.jsonl`.
