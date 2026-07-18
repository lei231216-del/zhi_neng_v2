import json
import os
from pathlib import Path

import httpx


API_URL = os.getenv("OFFICE_AGENT_API_URL", "http://127.0.0.1:8001/agent/message")


def load_cases() -> list[dict]:
    path = Path(__file__).parent / "cases" / "office_agent_cases.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate_case(case: dict) -> dict:
    response = httpx.post(
        API_URL,
        json={"session_id": case["id"], "user_id": 1, "message": case["input"]},
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
    body = response.json()
    action_types = [action["action_type"] for action in body.get("proposed_actions", [])]
    has_citation = bool(body.get("rag_answer", {}).get("citations"))

    return {
        "id": case["id"],
        "citation_ok": has_citation == case["expected_citation"],
        "actions_ok": sorted(action_types) == sorted(case["expected_actions"]),
        "actual_actions": action_types,
    }


def main() -> None:
    results = [evaluate_case(case) for case in load_cases()]
    passed = sum(1 for result in results if result["citation_ok"] and result["actions_ok"])
    print(
        json.dumps(
            {"passed": passed, "total": len(results), "results": results},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
