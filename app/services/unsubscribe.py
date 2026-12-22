"""Mailing-list opt-out: signed links, a stored opt-out list and confirmation emails."""
import hashlib
import hmac
import smtplib
import threading
from email.message import EmailMessage
from pathlib import Path

from flask import current_app

_lock = threading.Lock()


def sign(email: str) -> str:
    """HMAC of the address, so only links we generated can unsubscribe someone."""
    key = current_app.config["UNSUB_SECRET"].encode()
    return hmac.new(key, email.encode(), hashlib.sha256).hexdigest()


def is_valid(email: str, token: str) -> bool:
    if not email or not token or not current_app.config["UNSUB_SECRET"]:
        return False
    return hmac.compare_digest(sign(email), token)


def _use_firestore() -> bool:
    return current_app.config["UNSUBSCRIBE_STORE"] == "firestore"


def _collection():
    # Imported here so local runs and tests do not need Google libraries or credentials.
    from google.cloud import firestore

    client = firestore.Client(project=current_app.config["FIRESTORE_PROJECT"] or None)
    return client.collection(current_app.config["FIRESTORE_COLLECTION"])


def _path() -> Path:
    p = Path(current_app.config["UNSUBSCRIBE_FILE"])
    if not p.is_absolute():
        p = Path(current_app.root_path).parent / p
    return p


def read_list() -> list[str]:
    if _use_firestore():
        return sorted(doc.to_dict()["email"] for doc in _collection().stream())
    p = _path()
    if not p.exists():
        return []
    return [line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def add(email: str) -> None:
    """Store the address once. Raises if it cannot be stored."""
    if _use_firestore():
        # One document per address (id = hash), so repeats and parallel requests are harmless.
        doc_id = hashlib.sha256(email.encode()).hexdigest()
        from google.api_core.exceptions import AlreadyExists
        from google.cloud import firestore

        try:
            _collection().document(doc_id).create(
                {"email": email, "created_at": firestore.SERVER_TIMESTAMP}
            )
        except AlreadyExists:
            pass
        return
    with _lock:
        if email in read_list():
            return
        p = _path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(email + "\n")


def _goodbye(email: str) -> tuple[str, str]:
    """(plain text, html) of the short goodbye email. The HTML refers to the logo as cid:logo."""
    cfg = current_app.config
    contact, brand = cfg["UNSUB_CONTACT_EMAIL"], cfg["UNSUB_BRAND"]
    back = f"mailto:{contact}?subject=Listeye%20tekrar%20eklenmek%20istiyorum"
    text = (
        "Merhaba,\n\n"
        f"{email} adresini e-posta listemizden çıkardık; bu adrese artık tanıtım e-postası göndermeyeceğiz. "
        "Ayrıldığınız için üzgünüz.\n\n"
        "Bize her zaman ulaşabilirsiniz:\n"
        f"- E-posta: {contact}\n- Web: {cfg['UNSUB_WEBSITE']}\n- LinkedIn: {cfg['UNSUB_LINKEDIN']}\n\n"
        f"Fikrinizi değiştirirseniz bu adrese yazmanız yeterli: {back}\n\n"
        "Bunu siz yapmadıysanız bu e-postayı yanıtlayarak bize bildirin.\n\n"
        f"{brand}\n"
    )
    html = (
        '<div style="font-family:Segoe UI,Arial,sans-serif;color:#1f2937;max-width:520px;font-size:15px;line-height:1.6;">'
        '<img src="cid:logo" alt="Mechasoft" width="160" style="display:block;margin:0 0 20px;">'
        f"<p>Merhaba,</p><p><b>{email}</b> adresini e-posta listemizden çıkardık; bu adrese artık tanıtım "
        "e-postası göndermeyeceğiz. Ayrıldığınız için üzgünüz.</p>"
        f'<p>Bize her zaman ulaşabilirsiniz: <a href="mailto:{contact}">{contact}</a> · '
        f'<a href="{cfg["UNSUB_WEBSITE"]}">web sitemiz</a> · '
        f'<a href="{cfg["UNSUB_LINKEDIN"]}" style="text-decoration:none;"><span style="display:inline-block;background:#0a66c2;'
        'color:#fff;font:bold 12px Arial;padding:2px 5px;border-radius:3px;">in</span> LinkedIn</a></p>'
        f'<p>Fikrinizi değiştirirseniz <a href="{back}">listeye tekrar eklenmek istiyorum</a> yazmanız yeterli.</p>'
        '<p style="color:#6b7280;font-size:12px;">Bunu siz yapmadıysanız bu e-postayı yanıtlayarak bize bildirin.<br>'
        f"{brand}</p></div>"
    )
    return text, html


def _mail_settings() -> dict | None:
    """SMTP settings for the opt-out emails: UNSUB_MAIL_* if set, else the site's MAIL_*."""
    cfg = current_app.config
    if cfg["UNSUB_MAIL_SERVER"]:
        return {
            "server": cfg["UNSUB_MAIL_SERVER"], "port": cfg["UNSUB_MAIL_PORT"],
            "username": cfg["UNSUB_MAIL_USERNAME"], "password": cfg["UNSUB_MAIL_PASSWORD"],
            "sender": cfg["UNSUB_MAIL_SENDER"] or cfg["UNSUB_MAIL_USERNAME"],
            "starttls": cfg["UNSUB_MAIL_PORT"] != 465,
        }
    if cfg["MAIL_SERVER"]:
        return {
            "server": cfg["MAIL_SERVER"], "port": cfg["MAIL_PORT"],
            "username": cfg["MAIL_USERNAME"], "password": cfg["MAIL_PASSWORD"],
            "sender": cfg["MAIL_SENDER"],
            "starttls": cfg["MAIL_PORT"] != 465 and cfg["MAIL_USE_TLS"],
        }
    return None


def notify(email: str) -> None:
    """Goodbye email to the person and a note to us. Best effort: the list is already saved."""
    cfg = current_app.config
    mail = _mail_settings()
    if mail is None:
        return
    text, html = _goodbye(email)
    to_user = EmailMessage()
    to_user["Subject"] = "Listemizden çıkarıldınız"
    to_user["From"] = mail["sender"]
    to_user["To"] = email
    to_user.set_content(text)
    to_user.add_alternative(html, subtype="html")
    logo = Path(current_app.static_folder) / "img" / "logo.png"
    to_user.get_payload()[1].add_related(logo.read_bytes(), "image", "png", cid="<logo>")

    to_us = EmailMessage()
    to_us["Subject"] = f"Listeden çıkış: {email}"
    to_us["From"] = mail["sender"]
    to_us["To"] = cfg["UNSUB_CONTACT_EMAIL"]
    to_us.set_content(f"{email} adresi çıkış listesine eklendi.\n")

    if mail["port"] == 465:
        smtp_cm = smtplib.SMTP_SSL(mail["server"], mail["port"], timeout=10)
    else:
        smtp_cm = smtplib.SMTP(mail["server"], mail["port"], timeout=10)
    with smtp_cm as smtp:
        if mail["starttls"]:
            smtp.starttls()
        if mail["username"]:
            smtp.login(mail["username"], mail["password"])
        smtp.send_message(to_user)
        smtp.send_message(to_us)
