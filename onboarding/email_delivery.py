from email.message import EmailMessage
import os
import smtplib


def deliver(record: dict) -> None:
    mail = EmailMessage()
    mail["Subject"] = f"Your approved onboarding checklist | {record['role']}"
    mail["From"] = os.getenv("SMTP_FROM", "onboarding@northstar.example")
    mail["To"] = record["email"]
    mail["Message-ID"] = f"<{record['id']}@northstar.example>"
    checklist = "\n".join(
        f"- {item['label']}: {item['instruction']} "
        f"[{', '.join(source['citation'] for source in item['sources'])}]"
        for item in record["checklist"]
    )
    mail.set_content(
        f"Hi {record['name']},\n\n"
        f"People Operations approved your {record['role']} onboarding checklist.\n"
        f"Start date: {record['start_date']}\n"
        f"Reference: {record['id']}\n\n"
        f"{checklist}\n\nNorthstar People Operations\n"
    )
    with smtplib.SMTP(
        os.getenv("SMTP_HOST", "127.0.0.1"),
        int(os.getenv("SMTP_PORT", "1025")), timeout=5,
    ) as client:
        client.send_message(mail)
