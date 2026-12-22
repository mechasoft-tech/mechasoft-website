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
