"""Independently served synchronous A2A 0.3 IT specialist."""
import os
from uuid import uuid4

from fastapi import FastAPI, Request

from .knowledge import REQUIRED, retrieve


app = FastAPI(title="IT Specialist")
CARD_PATH = "/.well-known/agent-card.json"


@app.get(CARD_PATH)
def agent_card(request: Request):
    base_url = os.getenv("IT_PUBLIC_URL") or str(request.base_url).rstrip("/")
    return {
        "name": "IT Specialist",
        "description": "Retrieves role-specific IT setup and access instructions from Northstar guides.",
        "url": f"{base_url}/a2a",
        "preferredTransport": "JSONRPC",
        "protocolVersion": "0.3.0",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [{
            "id": "retrieve-it-requirements", "name": "Retrieve IT requirements",
            "description": "Finds cited IT tasks for a supported role.",
            "tags": ["onboarding", "retrieval"],
        }],
    }


def message(role: str, data: dict) -> dict:
    return {
        "kind": "message", "role": role, "messageId": str(uuid4()),
        "parts": [{"kind": "data", "data": data}],
    }


@app.post("/a2a")
async def dispatch(request: Request):
    try:
        payload = await request.json()
    except ValueError:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}

    request_id = payload.get("id") if isinstance(payload, dict) else None
    response = {"jsonrpc": "2.0", "id": request_id}

    def error(code: int, detail: str):
        return {**response, "error": {"code": code, "message": detail}}

    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or not payload.get("method"):
        return error(-32600, "Invalid request")
    if payload["method"] in {"tasks/get", "tasks/cancel"}:
        return error(-32001, "Task not found")
    if payload["method"] != "message/send":
        return error(-32601, "Method not found")
    try:
        incoming = payload["params"]["message"]
        part = incoming["parts"][0]
        data = part["data"]
        role = data["role"]
        valid = (
            incoming["role"] == "user" and bool(incoming["messageId"])
            and part["kind"] == "data" and role in REQUIRED
            and data["intent"] == "retrieve-it-requirements"
        )
    except (KeyError, IndexError, TypeError):
        valid = False
    if not valid:
        return error(-32602, "Expected a supported onboarding role and retrieval intent")
    return {**response, "result": message("agent", {"requirements": retrieve(role, "IT")})}
