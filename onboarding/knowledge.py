"""Policy retrieval and grounded checklist and question-answer generation."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
import re


REQUIRED = {
    "Software Engineer": {"engineering-training", "repository"},
    "Finance Analyst": {"finance-training", "finance-access"},
    "Contractor": {"vpn", "sponsor"},
}
COMMON = {"paperwork", "orientation", "identity", "device"}
LABELS = {"sponsor": "Contract sponsor and access expiry", "vpn": "VPN access"}
DIRECTORIES = {"HR": "hr.md", "IT": "it.md"}
POLICIES = Path(__file__).resolve().parents[1] / "policies"


@dataclass(frozen=True)
class Passage:
    citation: str
    document: str
    section: str
    instruction: str
    topic: str
    agent: str
    roles: tuple[str, ...]
    keywords: str
    value: str | None


@lru_cache
def passages() -> tuple[Passage, ...]:
    indexed = []
    for agent, filename in DIRECTORIES.items():
        source = (POLICIES / filename).read_text(encoding="utf-8")
        for section in re.split(r"^## ", source, flags=re.MULTILINE)[1:]:
            heading, metadata, text = section.split("\n", 2)
            citation, title = heading.split(" | ", 1)
            fields = dict(
                part.strip().split("=", 1)
                for part in metadata.removeprefix("<!-- ").removesuffix(" -->").split(";")
            )
            indexed.append(Passage(
                citation, f"policies/{filename}", title, text.strip(), fields["topic"],
                agent, tuple(fields["roles"].split(",")), fields["keywords"], fields.get("value"),
            ))
    return tuple(indexed)


def retrieve(role: str, agent: str | None = None) -> list[dict]:
    return [
        asdict(passage)
        for passage in passages()
        if ("all" in passage.roles or role in passage.roles)
        and (agent is None or passage.agent == agent)
    ]


def reconcile(role: str, evidence: list[dict]) -> tuple[list[dict], list[dict]]:
    checklist = []
    issues = []
    for topic in sorted(COMMON | REQUIRED[role]):
        support = [passage for passage in evidence if passage["topic"] == topic]
        label = LABELS.get(topic, support[0]["section"] if support else topic.replace("-", " ").title())
        if not support:
            issues.append({"topic": topic, "label": label, "type": "missing", "sources": []})
            continue
        values = {passage["value"] for passage in support if passage["value"] is not None}
        if len(values) > 1:
            issues.append({"topic": topic, "label": label, "type": "conflict", "sources": support})
            continue
        checklist.append({
            "topic": topic, "label": label,
            "instruction": "\n".join(dict.fromkeys(passage["instruction"] for passage in support)),
            "sources": support,
        })
    return checklist, issues


STOPWORDS = set("a an are be can do does for from how i in is it me my of on or our should the to what when where who will with you your company northstar need get must which work".split())


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOPWORDS


def answer(role: str, question: str) -> dict:
    evidence = retrieve(role)
    terms = words(question)
    ranked = []
    for passage in evidence:
        heading = words(passage["keywords"] + " " + passage["section"])
        body = words(passage["instruction"])
        score = 3 * len(terms & heading) + len(terms & body)
        if score:
            ranked.append((score, passage))
    if not ranked:
        return {
            "status": "missing",
            "answer": "I could not find an applicable policy for this question. Check with People Operations.",
            "sources": [],
        }

    best = max(score for score, _ in ranked)
    topics = {passage["topic"] for score, passage in ranked if score == best}
    checklist, issues = reconcile(role, evidence)
    conflicts = [issue for issue in issues if issue["topic"] in topics]
    if conflicts:
        return {
            "status": "conflict",
            "answer": "The retrieved policies disagree. Ask HR to resolve the conflict before acting.",
            "sources": [source for issue in conflicts for source in issue["sources"]],
        }
    matches = [item for item in checklist if item["topic"] in topics]
    return {
        "status": "answered",
        "answer": "\n".join(item["instruction"] for item in matches),
        "sources": [source for item in matches for source in item["sources"]],
    }
