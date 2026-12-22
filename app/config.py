"""Application configuration. Everything deployment-specific comes from env vars."""
import os


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SEND_FILE_MAX_AGE_DEFAULT = 60 * 60 * 24 * 7  # cache static assets for a week

    # Contact form: where messages go and how they are delivered.
    CONTACT_RECIPIENT = os.environ.get("CONTACT_RECIPIENT", "info@mechasofttech.com")
    # Every message is appended here (JSON lines) so leads are never lost,
    # even when SMTP is unset or down. Mount this directory as a volume.
    MESSAGES_FILE = os.environ.get("MESSAGES_FILE", "instance/messages.jsonl")

    # Mailing-list opt-out page (/cikis/). UNSUB_SECRET signs the links in our emails and
    # must equal UNSUB_SECRET in the sender tool; UNSUB_LIST_KEY protects /cikis/liste.
    # Mount the folder of UNSUBSCRIBE_FILE as a volume, like MESSAGES_FILE.
    UNSUB_SECRET = os.environ.get("UNSUB_SECRET", "")
    UNSUB_LIST_KEY = os.environ.get("UNSUB_LIST_KEY", "")
    UNSUBSCRIBE_FILE = os.environ.get("UNSUBSCRIBE_FILE", "instance/unsubscribed.txt")
    # "file" (default, local dev) or "firestore" (durable; use on Cloud Run). On Cloud Run the
    # service account needs the "Cloud Datastore User" role; no key file is needed.
    UNSUBSCRIBE_STORE = os.environ.get("UNSUBSCRIBE_STORE", "file")
    FIRESTORE_PROJECT = os.environ.get("FIRESTORE_PROJECT", "")  # empty = the project we run in
    FIRESTORE_COLLECTION = os.environ.get("FIRESTORE_COLLECTION", "unsubscribed")
    # Own mail settings for the opt-out emails (company mailbox). If UNSUB_MAIL_SERVER is empty,
    # the MAIL_* settings above are used. Port 465 = implicit SSL, others use STARTTLS.
    UNSUB_MAIL_SERVER = os.environ.get("UNSUB_MAIL_SERVER", "")
    UNSUB_MAIL_PORT = int(os.environ.get("UNSUB_MAIL_PORT", "465"))
    UNSUB_MAIL_USERNAME = os.environ.get("UNSUB_MAIL_USERNAME", "")
    UNSUB_MAIL_PASSWORD = os.environ.get("UNSUB_MAIL_PASSWORD", "")
    UNSUB_MAIL_SENDER = os.environ.get("UNSUB_MAIL_SENDER", "")
    # Address shown to people in the goodbye email and notified about each opt-out.
    UNSUB_CONTACT_EMAIL = os.environ.get("UNSUB_CONTACT_EMAIL", "info@mechasofttech.com")
    # Public address of the site, used for the "add me back" link inside emails.
    UNSUB_PUBLIC_URL = os.environ.get("UNSUB_PUBLIC_URL", "https://mechasofttech.com")
    UNSUB_LINKEDIN = os.environ.get("UNSUB_LINKEDIN", "https://www.linkedin.com/company/mechasoft-technology/")
    UNSUB_WEBSITE = os.environ.get("UNSUB_WEBSITE", "https://mechasofttech.com/tr/")
    UNSUB_BRAND = os.environ.get("UNSUB_BRAND", "Mechasoft Teknoloji ve Danışmanlık Ltd. Şti.")

    # SMTP is optional: leave MAIL_SERVER empty to only store messages.
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
    MAIL_SENDER = os.environ.get("MAIL_SENDER", "") or CONTACT_RECIPIENT


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    MAIL_SERVER = ""
    MESSAGES_FILE = ""  # overridden per-test
    UNSUBSCRIBE_FILE = ""  # overridden per-test
