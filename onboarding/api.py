from datetime import date
import hmac
import os
import smtplib
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException
import httpx
from pydantic import BaseModel, Field, StringConstraints

from . import coordinator, repository
from .email_delivery import deliver
from .knowledge import answer


app = FastAPI(title="Northstar Onboarding API")
Role = Literal["Software Engineer", "Finance Analyst", "Contractor"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Intake(BaseModel):
    id: UUID
    name: Name
    email: str = Field(pattern=r"^[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9.-]+\.example$", max_length=160)
    role: Role
    start_date: date


class Decision(BaseModel):
    reviewer: Name
    decision: Literal["approve", "reject"]
    note: Name


class Question(BaseModel):
    role: Role
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=400)]


class Progress(BaseModel):
    topic: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    complete: bool


def get_case(connection, case_id: UUID) -> dict:
    record = repository.read(connection, str(case_id))
    if record is None:
        raise HTTPException(404, "Checklist not found.")
    return record


def require_hr(provided: str | None) -> None:
    expected = os.getenv("HR_REVIEW_KEY")
    if not expected:
        raise HTTPException(503, "Set HR_REVIEW_KEY before recording decisions.")
    if not hmac.compare_digest((provided or "").encode(), expected.encode()):
        raise HTTPException(403, "A valid HR review key is required.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/cases")
def initiate(data: Intake):
    incoming = data.model_dump(mode="json")

    def check_replay(existing):
        if any(existing[key] != value for key, value in incoming.items()):
            raise HTTPException(409, "This request ID already belongs to a different intake.")
        return existing

    with repository.database() as connection:
        existing = repository.read(connection, incoming["id"])
    if existing:
        return check_replay(existing)

    try:
        draft = coordinator.draft(data.role)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise HTTPException(502, "The IT Specialist could not return a usable A2A response. Retry intake.") from exc

    record = {
        **incoming, **draft, "status": "pending_review", "timeline": [],
        "decision": None, "email_status": "not_sent",
    }
    repository.log(record, "draft_created")
    if draft["issues"]:
        repository.log(record, "issues_flagged", topics=[issue["topic"] for issue in draft["issues"]])
    with repository.database(write=True) as connection:
        existing = repository.read(connection, incoming["id"])
        if existing:
            return check_replay(existing)
        repository.save(connection, record)
    return record


@app.get("/cases/{case_id}")
def status(case_id: UUID):
    with repository.database() as connection:
        return get_case(connection, case_id)


@app.post("/cases/{case_id}/decision")
def decide(case_id: UUID, data: Decision, x_hr_key: Annotated[str | None, Header()] = None):
    require_hr(x_hr_key)
    with repository.database(write=True) as connection:
        record = get_case(connection, case_id)
        if record["status"] != "pending_review":
            if record["decision"] != data.model_dump():
                raise HTTPException(409, "HR has already decided this checklist.")
        else:
            if data.decision == "approve" and record["issues"]:
                raise HTTPException(409, "Resolve the source policies and create a new draft before approval.")
            record["decision"] = data.model_dump()
            record["status"] = "approved" if data.decision == "approve" else "rejected"
            repository.log(record, f"hr_{record['status']}", reviewer=data.reviewer, note=data.note)
            if record["status"] == "approved":
                record["email_status"] = "pending"
            repository.save(connection, record)

    # The approval commits before we contact the mail server. An identical decision retries pending mail.
    if record["status"] == "approved":
        with repository.database(write=True) as connection:
            record = get_case(connection, case_id)
            if record["email_status"] != "sent":
                try:
                    deliver(record)
                except (OSError, smtplib.SMTPException):
                    record["email_status"] = "failed"
                    repository.log(record, "email_delivery_failed")
                else:
                    record["email_status"] = "sent"
                    repository.log(record, "email_sent")
                repository.save(connection, record)
    return record


@app.post("/questions")
def questions(data: Question):
    return answer(data.role, data.question)


@app.post("/cases/{case_id}/progress")
def update_progress(case_id: UUID, data: Progress):
    with repository.database(write=True) as connection:
        record = get_case(connection, case_id)
        if record["status"] != "approved":
            raise HTTPException(409, "Checklist tasks can be updated after HR approval.")
        topics = {item["topic"] for item in record["checklist"]}
        if data.topic not in topics:
            raise HTTPException(404, "Checklist task not found.")
        completed = set(record.get("completed_topics", []))
        if (data.topic in completed) != data.complete:
            if data.complete:
                completed.add(data.topic)
            else:
                completed.remove(data.topic)
            record["completed_topics"] = sorted(completed)
            action = "item_completed" if data.complete else "item_reopened"
            repository.log(record, action, topic=data.topic)
            repository.save(connection, record)
    return record
