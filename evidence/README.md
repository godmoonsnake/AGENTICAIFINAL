# Demonstration evidence

The records below were captured from Docker runs using Northstar’s fictional sample data. The reviewer name and decisions are demonstration inputs. The A2A response and SMTP receipt came from separate running services.

| Requirement | What to look for | Evidence |
| --- | --- | --- |
| Role-specific retrieval and citations | The Engineer draft contains six supported instructions with HR and IT policy IDs and excerpts. | [Assignment 2 HTTP run](assignment-2-run.json), `engineer_draft` |
| Live A2A collaboration | The IT Agent Card endpoint, `message/send` request, and IT reply with a matching JSON-RPC ID. | [Assignment 2 HTTP run](assignment-2-run.json), `engineer_draft.body.collaboration` |
| Review gate | A request without the HR key returns 403. The status remains pending, then moves to approved after a review decision. | [Assignment 2 HTTP run](assignment-2-run.json), `unauthorized_approval`, `status_before_review`, `human_approval` |
| Conflict and missing policy | HR-04 denies Contractor VPN access, IT-04 requires it, and neither guide gives a sponsor rule. Approval returns 409, then a rejection is recorded. | [Contractor screenshot](03-conflict-and-rejection.png), [final HTTP run](final-project-run.json), `contractor_draft`, `blocked_approval`, `human_rejection` |
| Email receipt | The approved checklist arrived in Mailpit with the same case reference and included IT-02. The rejected case sent no email. | [Mailpit screenshot](05-mailpit-receipt.png), [final HTTP run](final-project-run.json), `received_email` |
| Grounded policy Q&A | The repository access answer cites IT-02. The tests also cover a missing-policy question and contradictory VPN guidance. | [Q&A screenshot](04-policy-answer.png), [final HTTP run](final-project-run.json), `cited_answer`, `unknown_answer`, `conflicting_answer` |
| Final project extension | The dashboard creates the draft and shows the review timeline. Task completion is blocked before approval, then persists and can be reopened. | [Intake screenshot](01-intake.png), [approved checklist screenshot](02-approved-checklist.png), [final HTTP run](final-project-run.json), `progress_before_approval` through `task_reopened` |

The HTTP script and browser walkthrough create independent cases, so the case IDs differ between the screenshots and the JSON. Run the checks with the commands in the [project README](../README.md).
