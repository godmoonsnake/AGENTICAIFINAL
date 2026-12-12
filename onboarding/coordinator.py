import os
from uuid import uuid4

import httpx

from .it_agent import CARD_PATH, message
from .knowledge import reconcile, retrieve


def draft(role: str) -> dict:
    hr = retrieve(role, "HR")
    base = os.getenv("IT_AGENT_URL", "http://127.0.0.1:8001").rstrip("/")
    with httpx.Client(timeout=8) as client:
        discovery = client.get(f"{base}{CARD_PATH}")
        discovery.raise_for_status()
        card = discovery.json()
        request = {
            "jsonrpc": "2.0", "id": str(uuid4()), "method": "message/send",
            "params": {"message": message("user", {"intent": "retrieve-it-requirements", "role": role})},
        }
        reply = client.post(card["url"], json=request)
        reply.raise_for_status()
        response = reply.json()
        if response.get("id") != request["id"]:
            raise ValueError("A2A correlation failed")
        result = response["result"]
        if result["kind"] != "message" or result["role"] != "agent":
            raise ValueError("Unexpected IT Specialist response")
        it = result["parts"][0]["data"]["requirements"]
    checklist, issues = reconcile(role, hr + it)
    return {
        "checklist": checklist,
        "issues": issues,
        "collaboration": {
            "coordinator": "Onboarding Coordinator",
            "hr": {"agent": "HR Specialist", "citations": [p["citation"] for p in hr]},
            "it": {"card": card, "request": request, "response": response},
        },
    }
