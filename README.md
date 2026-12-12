# Northstar Employee Onboarding Assistant

Northstar Studio is a fictional employer. The assistant combines HR and IT policy excerpts into a cited checklist, flags contradictory or missing instructions, and waits for an explicit People Operations decision. Employees can also ask policy questions.

## Assignment 2 baseline

The Coordinator validates onboarding intake, retrieves HR's administrative requirements, discovers the separately running IT Specialist through its [A2A 0.3 agent card](https://a2a-protocol.org/v0.3.0/specification/), and sends a synchronous JSON-RPC `message/send` request. It records both sides of the exchange with the checklist. HR and IT retrieve applicable Markdown sections by role. The Coordinator assembles the sourced instructions, groups contradictory values by policy topic and checks each role against its expected requirements. Employee Q&A ranks role-filtered sections by keyword overlap and uses the retrieved excerpts to compose answers, with an explicit fallback for undocumented topics. This is extractive retrieval-augmented generation. It runs without an LLM or API key.

n8n handles onboarding intake, status lookup, HR decisions, and policy questions through production webhooks. SQLite persists cases and the decision timeline. The HR review key authorizes explicit approve/reject decisions. Approval is blocked when issues remain. To resolve issues, correct the sample source policies, rebuild the services so the new sources are loaded, and submit a new intake for review. Approval commits before dispatching email to the bundled Mailpit inbox. A failed delivery can be retried by submitting the identical HR decision.

## Run using Docker

Install Docker with Compose. Copy `.env.example` to `.env` and set a local `HR_REVIEW_KEY`. Run:

```sh
docker compose up --build -d
docker compose ps
```

n8n imports [the workflow](workflow/onboarding.json) and publishes it on startup. It can take a minute to register the webhooks. Its editor is at http://127.0.0.1:5678 and requires creating a local n8n owner account on first visit. The Mailpit inbox is at http://127.0.0.1:8025. Use only fictional identities and email addresses ending in `.example`.

### Workflow

```mermaid
flowchart TD
    Intake["New hire intake"] --> N8N["n8n production webhooks"]
    N8N --> C["Onboarding Coordinator"]
    C --> HR["HR Specialist · HR handbook retrieval"]
    C <-->|"Agent Card + A2A message/send"| IT["IT Specialist · IT guide retrieval"]
    HR --> Merge["Cited checklist and issue reconciliation"]
    IT --> Merge
    Merge --> DB[("SQLite case and timeline")]
    DB --> Review{"Human HR review"}
    Review -->|"Blocked if issues remain"| DB
    Review -->|"Reject"| DB
    Review -->|"Approve clear checklist"| Mail["SMTP → Mailpit inbox"]
    DB -->|"Status lookup"| N8N
```

Base URL for the workflow is `http://127.0.0.1:5678/webhook/northstar`.

| Method | Path | Request |
| --- | --- | --- |
| POST | `/intake` | JSON fields `id` (UUID), `name`, `email`, `role`, `start_date` (YYYY-MM-DD) |
| GET | `/status?id={id}` | Checklist, sources, issues, decision and timeline |
| POST | `/decision` | JSON `case_id`, `reviewer`, `decision` (`approve` or `reject`), `note` and header `X-HR-Key` |
| POST | `/questions` | JSON `role` and `question` |

Choose Software Engineer, Finance Analyst, or Contractor. The Contractor example flags a conflict between HR-04 and IT-04 and a missing sponsor rule. The Software Engineer and Finance Analyst drafts can go to HR approval. Dependencies include Python 3.12, FastAPI, Uvicorn and HTTPX, plus n8n and Mailpit in Compose. [Sample HR handbook](policies/hr.md) · [Sample IT guide](policies/it.md).

Use `docker compose down` to stop the stack. Named volumes persist cases, n8n configuration and captured email.

## Assignment 2 demonstration

Run `python scripts/verify_demo.py --output evidence/recheck.json` against the running stack. The [captured Assignment 2 run](evidence/assignment-2-run.json) contains the retrieved passages, actual A2A request and response, attempted unauthorized approval, demonstration HR decisions, the blocked Contractor approval, and the received email read from Mailpit.
