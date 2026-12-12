# Northstar Employee Onboarding Knowledge Assistant

Northstar Studio is a fictional employer. The assistant combines HR and IT policy excerpts into a cited checklist, flags contradictory or missing instructions, and waits for an explicit People Operations decision. Employees can also ask policy questions.

The [`assignment-2` tag](https://github.com/godmoonsnake/northstar-onboarding-assistant/tree/assignment-2) preserves the working Assignment 2 baseline. The [`final-project` tag](https://github.com/godmoonsnake/northstar-onboarding-assistant/tree/final-project) extends that baseline with a browser dashboard, case lookup, an HR review screen, and persistent task completion. Both milestones were built and verified as part of this project.

## Assignment 2 baseline

The Coordinator validates onboarding intake, retrieves HR's administrative requirements, discovers the separately running IT Specialist through its [A2A 0.3 agent card](https://a2a-protocol.org/v0.3.0/specification/), and sends a synchronous JSON-RPC `message/send` request. It records both sides of the exchange with the checklist. HR and IT retrieve applicable Markdown sections by role. The Coordinator assembles the sourced instructions, groups contradictory values by policy topic and checks each role against its expected requirements. Employee Q&A ranks role-filtered sections by keyword overlap and uses the retrieved excerpts to compose answers, with an explicit fallback for undocumented topics. This is extractive retrieval-augmented generation. It runs without an LLM or API key.

n8n handles onboarding intake, status lookup, HR decisions, and policy questions through production webhooks. SQLite persists cases and the decision timeline. The HR review key authorizes explicit approve/reject decisions. Approval is blocked when issues remain. To resolve issues, correct the sample source policies, rebuild the services so the new sources are loaded, and submit a new intake for review. Approval commits before dispatching email to the bundled Mailpit inbox. A failed delivery can be retried by submitting the identical HR decision.

## Run the final project using Docker

Install Docker with Compose. Copy `.env.example` to `.env` and set a local `HR_REVIEW_KEY`. Run:

```sh
docker compose up --build -d
docker compose ps
```

Open the [dashboard](http://127.0.0.1:8080) and use **Fill sample** for the Software Engineer case. After generating its draft, use the HR review key from `.env` to approve and send it. View the message in the [Mailpit inbox](http://127.0.0.1:8025), then check off a task and reload the checklist to see its saved progress. Change the role to Contractor on a new intake to demonstrate the conflict and missing policy.

The [Dockerfile](Dockerfile) builds the dashboard, Coordinator and IT agent image. [Docker Compose](compose.yaml) runs the three entry points, n8n and Mailpit. n8n imports [the workflow](workflow/onboarding.json) and publishes it at startup. Allow up to a minute for the webhooks to register. From an already-running Assignment 2 checkout, run `docker compose restart n8n` after building the final checkout so n8n imports the new progress route. The [n8n editor](http://127.0.0.1:5678) requires a local owner account on first visit. You can run the dashboard without setting up an n8n editor login. Follow the [n8n CLI reference](https://docs.n8n.io/hosting/cli-commands/) for manual workflow import and publishing.

Use fictional identities and email addresses ending in `.example`. The Docker ports are bound to the local machine. Mailpit receives test email through SMTP and stores it in its demo inbox. The HR key is configured locally, and the browser forwards it only with the decision request. For a Windows OneDrive checkout that gives Docker an `invalid file request` error, build from a clone in a regular local directory outside OneDrive.

### Workflow

```mermaid
flowchart TD
    Intake["Dashboard · Intake, review, Q&A, progress"] --> N8N["n8n production webhooks"]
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
    N8N -->|"Approved task updates"| DB
```

Base URL for the workflow is `http://127.0.0.1:5678/webhook/northstar`.

| Method | Path | Request |
| --- | --- | --- |
| POST | `/intake` | JSON fields `id` (UUID), `name`, `email`, `role`, `start_date` (YYYY-MM-DD) |
| GET | `/status?id={id}` | Checklist, sources, issues, decision and timeline |
| POST | `/decision` | JSON `case_id`, `reviewer`, `decision` (`approve` or `reject`), `note` and header `X-HR-Key` |
| POST | `/questions` | JSON `role` and `question` |
| POST | `/progress` | JSON `case_id`, checklist `topic` and Boolean `complete`. Requires an approved case. |

Choose Software Engineer, Finance Analyst, or Contractor. The Contractor example flags a conflict between HR-04 and IT-04 and a missing sponsor rule. The Software Engineer and Finance Analyst drafts can go to HR approval. Dependencies include Python 3.12, FastAPI, Uvicorn and HTTPX, plus n8n and Mailpit in Compose. [Sample HR handbook](policies/hr.md) · [Sample IT guide](policies/it.md).

Use `docker compose down` to stop the stack. Named volumes persist cases, n8n configuration and captured email.

## Demonstration evidence

The [evidence guide](evidence/README.md) links the recorded Assignment 2 and final runs, plus dashboard and inbox screenshots. The evidence uses fictional HR decisions. The captured A2A messages and received email came from the running Docker services.

Run `python scripts/verify_demo.py --output evidence/recheck.json` to reproduce the HTTP and email checks. Use `python scripts/verify_demo.py --base http://127.0.0.1:8080/api` to exercise the same checks through the dashboard's API proxy.
