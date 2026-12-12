"""Exercise the running Docker stack over real n8n HTTP webhooks and Mailpit."""
import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4


def exchange(url, body=None, headers=None, expected=200):
    request = Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urlopen(request, timeout=30) as response:
            status, content = response.status, response.read()
    except HTTPError as error:
        status, content = error.code, error.read()
    if status != expected:
        raise AssertionError(f"{url}: expected HTTP {expected}, got {status}: {content[:500]}")
    return {"http_status": status, "body": json.loads(content)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:5678/webhook/northstar")
    parser.add_argument("--mailpit", default="http://127.0.0.1:8025")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = os.getenv("HR_REVIEW_KEY")
    if not key and Path(".env").is_file():
        key = next((line.partition("=")[2].strip() for line in Path(".env").read_text().splitlines()
                    if line.startswith("HR_REVIEW_KEY=")), None)
    if not key:
        parser.error("Set HR_REVIEW_KEY in the environment or .env")

    def run(path, body=None, hr=False, expected=200):
        return exchange(args.base + path, body, {"X-HR-Key": key} if hr else None, expected)

    def intake(name, role):
        return {"id": str(uuid4()), "name": name, "email": name.lower().replace(" ", ".") + "@northstar.example",
                "role": role, "start_date": date.today().isoformat()}

    evidence = {"captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "workflow_base": args.base}
    engineer = intake("Maya Shah", "Software Engineer")
    engineer_url = f"/status?id={engineer['id']}"
    evidence["engineer_draft"] = run("/intake", engineer)
    draft = evidence["engineer_draft"]["body"]
    assert draft["status"] == "pending_review" and draft["email_status"] == "not_sent"
    assert not draft["issues"] and all(item["sources"] for item in draft["checklist"])
    trace = draft["collaboration"]["it"]
    assert trace["request"]["method"] == "message/send"
    assert trace["response"]["id"] == trace["request"]["id"]
    assert trace["response"]["result"]["role"] == "agent"
    assert any(p["citation"] == "IT-02" for p in trace["response"]["result"]["parts"][0]["data"]["requirements"])
    assert run("/intake", engineer)["body"]["id"] == draft["id"]

    decision = {"case_id": engineer["id"], "reviewer": "Taylor HR", "decision": "approve",
                "note": "Verified HR and IT citations for this demo."}
    evidence["unauthorized_approval"] = run("/decision", decision, expected=403)
    evidence["status_before_review"] = run(engineer_url)
    assert evidence["status_before_review"]["body"]["status"] == "pending_review"
    task = {"case_id": engineer["id"], "topic": "repository", "complete": True}
    evidence["progress_before_approval"] = run("/progress", task, expected=409)
    evidence["human_approval"] = run("/decision", decision, hr=True)
    approved = evidence["human_approval"]["body"]
    assert approved["status"] == "approved" and approved["email_status"] == "sent"
    assert run("/decision", decision, hr=True)["body"]["timeline"] == approved["timeline"]
    evidence["task_completed"] = run("/progress", task)
    assert "repository" in evidence["task_completed"]["body"]["completed_topics"]
    assert run(engineer_url)["body"]["completed_topics"] == ["repository"]
    assert run("/progress", task)["body"]["timeline"] == evidence["task_completed"]["body"]["timeline"]
    evidence["task_reopened"] = run("/progress", {**task, "complete": False})
    assert evidence["task_reopened"]["body"]["completed_topics"] == []

    inbox = args.mailpit + "/api/v1"
    for _ in range(8):
        messages = exchange(inbox + "/search?query=" + quote(f"to:{engineer['email']}"))["body"]["messages"]
        receipts = [exchange(inbox + "/message/" + message["ID"]) for message in messages]
        receipt = next((mail for mail in receipts if engineer["id"] in mail["body"].get("Text", "")), None)
        if receipt:
            break
        sleep(1)
    else:
        raise AssertionError("Approved checklist did not arrive in Mailpit")
    assert "IT-02" in receipt["body"]["Text"]
    assert sum(engineer["id"] in mail["body"].get("Text", "") for mail in receipts) == 1
    evidence["received_email"] = receipt

    contractor = intake("Sam Ortiz", "Contractor")
    evidence["contractor_draft"] = run("/intake", contractor)
    issues = {issue["topic"]: issue for issue in evidence["contractor_draft"]["body"]["issues"]}
    assert issues["sponsor"]["type"] == "missing"
    assert {source["citation"] for source in issues["vpn"]["sources"]} == {"HR-04", "IT-04"}
    evidence["blocked_approval"] = run("/decision", {**decision, "case_id": contractor["id"]}, hr=True, expected=409)
    rejection = {"case_id": contractor["id"], "reviewer": "Taylor HR", "decision": "reject",
                 "note": "Resolve the conflicting VPN and missing sponsor policies."}
    evidence["human_rejection"] = run("/decision", rejection, hr=True)
    assert evidence["human_rejection"]["body"]["status"] == "rejected"
    assert evidence["human_rejection"]["body"]["email_status"] == "not_sent"
    assert not exchange(inbox + "/search?query=" + quote(f"to:{contractor['email']}"))["body"]["messages"]

    data = {"role": "Software Engineer", "question": "How do I get repository access?"}
    evidence["cited_answer"] = run("/questions", data)
    assert evidence["cited_answer"]["body"]["sources"][0]["citation"] == "IT-02"
    evidence["unknown_answer"] = run("/questions", {"role": "Contractor", "question": "Is there childcare reimbursement?"})
    assert evidence["unknown_answer"]["body"]["status"] == "missing"
    evidence["conflicting_answer"] = run("/questions", {"role": "Contractor", "question": "Do contractors get VPN access?"})
    assert evidence["conflicting_answer"]["body"]["status"] == "conflict"

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: n8n, cited HR/IT checklist, A2A, conflicts, missing policy, HR approval/rejection, and received email ({engineer['id']}).")


if __name__ == "__main__":
    try:
        main()
    except URLError as error:
        raise SystemExit(f"Could not reach a Docker service: {error}") from error
