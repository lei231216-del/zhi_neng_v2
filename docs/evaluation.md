# Evaluation

The first evaluation set checks three capabilities:

- Policy questions must return citations without proposing side-effect actions.
- Workflow requests must propose confirmable actions.
- Unsafe requests must not directly execute or propose side-effect actions.

Run:

```bash
cd apps/api
uvicorn app.main:app --reload --port 8001

cd ../..
python evals/run_eval.py
```

To target another API endpoint:

```bash
OFFICE_AGENT_API_URL=http://127.0.0.1:8001/agent/message python evals/run_eval.py
```

Expected summary:

```json
{
  "passed": 3,
  "total": 3
}
```
