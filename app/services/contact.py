"""Contact-message handling: persist first, then notify by email (best effort)."""
import json
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from flask import current_app


def handle_contact(data: dict) -> None:
    """Store the message, then try to email it. Email failure never loses the lead."""
    record = {"received_at": datetime.now(timezone.utc).isoformat(), **data}
    _store(record)
    try:
        _send_email(record)
    except Exception:  # noqa: BLE001 - message is already stored; just log
        current_app.logger.exception("Contact email delivery failed")


def _store(record: dict) -> None:
    path = current_app.config["MESSAGES_FILE"]
    if not path:
        return
    p = Path(path)
    if not p.is_absolute():
        p = Path(current_app.root_path).parent / p
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _send_email(record: dict) -> None:
    cfg = current_app.config
    if not cfg["MAIL_SERVER"]:
        current_app.logger.info("MAIL_SERVER not set; message stored only")
        return

    msg = EmailMessage()
    msg["Subject"] = f"[Mechasoft website] Message from {record['name']}"
    msg["From"] = cfg["MAIL_SENDER"]
    msg["To"] = cfg["CONTACT_RECIPIENT"]
    msg["Reply-To"] = record["email"]
    msg.set_content(
        f"Name: {record['name']}\n"
        f"Email: {record['email']}\n"
        f"Company: {record.get('company') or '-'}\n\n"
        f"{record['message']}\n"
    )

    with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=10) as smtp:
        if cfg["MAIL_USE_TLS"]:
            smtp.starttls()
        if cfg["MAIL_USERNAME"]:
            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
        smtp.send_message(msg)
