import json

import pytest

from app import create_app
from app.config import TestingConfig

VALID = {
    "name": "Ada Lovelace",
    "email": "ada@example.com",
    "company": "Analytical Engines",
    "message": "We need a custom dashboard for our operations.",
}


@pytest.fixture
def messages_file(tmp_path):
    return tmp_path / "messages.jsonl"


@pytest.fixture
def client(messages_file):
    class Cfg(TestingConfig):
        MESSAGES_FILE = str(messages_file)

    return create_app(Cfg).test_client()


def test_index_renders_all_sections(client):
    res = client.get("/en/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    for anchor in ("top", "services", "approach", "faq", "contact"):
        assert f'id="{anchor}"' in html
    assert "Software built with engineering precision." in html
    assert "info@mechasofttech.com" in html


def test_static_assets_resolve(client):
    for path in ("img/logo.png", "css/sections.css", "js/contact.js"):
        assert client.get(f"/static/{path}").status_code == 200


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_contact_json_success_is_stored(client, messages_file):
    res = client.post("/en/contact", data=VALID, headers={"Accept": "application/json"})
    assert res.status_code == 200 and res.get_json()["ok"] is True
    saved = json.loads(messages_file.read_text(encoding="utf-8").strip())
    assert saved["email"] == "ada@example.com"


def test_contact_json_validation_errors(client, messages_file):
    res = client.post("/en/contact", data={**VALID, "email": "nope", "message": "hi"},
                      headers={"Accept": "application/json"})
    assert res.status_code == 400
    assert set(res.get_json()["errors"]) == {"email", "message"}
    assert not messages_file.exists()


def test_contact_honeypot_is_dropped(client, messages_file):
    res = client.post("/en/contact", data={**VALID, "website": "http://spam"},
                      headers={"Accept": "application/json"})
    assert res.status_code == 200
    assert not messages_file.exists()


def test_contact_form_fallback_redirects(client):
    res = client.post("/en/contact", data=VALID)
    assert res.status_code == 302 and res.headers["Location"].endswith("/#contact")


def test_contact_form_fallback_shows_errors(client):
    res = client.post("/en/contact", data={**VALID, "name": ""})
    assert res.status_code == 400
    assert "Please enter your name." in res.get_data(as_text=True)


def test_root_redirects_by_browser_language(client):
    res = client.get("/", headers={"Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5"})
    assert res.status_code == 302 and res.headers["Location"].endswith("/tr/")
    res = client.get("/", headers={"Accept-Language": "de"})
    assert res.headers["Location"].endswith("/en/")


def test_turkish_page_is_translated(client):
    html = client.get("/tr/").get_data(as_text=True)
    assert '<html lang="tr">' in html
    assert "Mühendislik hassasiyetiyle geliştirilen yazılım." in html
    assert "Software built with" not in html
    assert 'href="/en/"' in html  # switcher links back to English


def test_unknown_language_404(client):
    assert client.get("/de/").status_code == 404


def test_turkish_form_errors_and_success(client, messages_file):
    res = client.post("/tr/contact", data={**VALID, "email": "x"}, headers={"Accept": "application/json"})
    assert res.get_json()["errors"]["email"] == ["Lütfen geçerli bir e-posta adresi girin."]
    res = client.post("/tr/contact", data=VALID, headers={"Accept": "application/json"})
    assert "Teşekkürler" in res.get_json()["message"]
    assert json.loads(messages_file.read_text(encoding="utf-8"))["lang"] == "tr"


# ---- mailing-list opt-out (/cikis/) -----------------------------------------

@pytest.fixture
def unsub_client(tmp_path):
    class Cfg(TestingConfig):
        MESSAGES_FILE = str(tmp_path / "messages.jsonl")
        UNSUBSCRIBE_FILE = str(tmp_path / "unsubscribed.txt")
        UNSUB_SECRET = "test-secret"
        UNSUB_LIST_KEY = "list-key"

    app = create_app(Cfg)
    return app.test_client(), tmp_path / "unsubscribed.txt"


def _token(email):
    import hashlib
    import hmac
    return hmac.new(b"test-secret", email.encode(), hashlib.sha256).hexdigest()


def test_unsubscribe_asks_before_removing(unsub_client):
    client, store = unsub_client
    res = client.get("/cikis/", query_string={"e": "a@example.com", "t": _token("a@example.com")})
    assert res.status_code == 200 and "Listeden çıkmak istiyor musunuz?" in res.get_data(as_text=True)
    assert not store.exists()


def test_unsubscribe_confirm_stores_once(unsub_client):
    client, store = unsub_client
    data = {"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"}
    assert "Talebiniz alındı" in client.post("/cikis/", data=data).get_data(as_text=True)
    client.post("/cikis/", data=data)
    assert store.read_text(encoding="utf-8").split() == ["a@example.com"]


def test_unsubscribe_rejects_bad_signature(unsub_client):
    client, store = unsub_client
    res = client.post("/cikis/", data={"e": "a@example.com", "t": "bad", "confirm": "1"})
    assert res.status_code == 400 and not store.exists()


def test_unsubscribe_one_click_post(unsub_client):
    client, store = unsub_client
    res = client.post("/cikis/?e=a%40example.com&t=" + _token("a@example.com"),
                      data={"List-Unsubscribe": "One-Click"})
    assert res.status_code == 200 and store.read_text(encoding="utf-8").split() == ["a@example.com"]


def test_unsubscribe_list_needs_key(unsub_client):
    client, _ = unsub_client
    client.post("/cikis/", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"})
    assert client.get("/cikis/liste").status_code == 404
    assert client.get("/cikis/liste?key=wrong").status_code == 404
    assert client.get("/cikis/liste?key=list-key").get_data(as_text=True).split() == ["a@example.com"]


def test_unsubscribe_disabled_without_secret(tmp_path):
    class Cfg(TestingConfig):
        UNSUBSCRIBE_FILE = str(tmp_path / "u.txt")

    res = create_app(Cfg).test_client().get("/cikis/", query_string={"e": "a@example.com", "t": ""})
    assert res.status_code == 400


def test_unsubscribe_done_page_has_contact_links(unsub_client):
    client, _ = unsub_client
    html = client.post("/cikis/", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"}).get_data(as_text=True)
    assert "img/logo.png" in html and "linkedin.com/company/mechasoft-technology" in html
    assert "listeye tekrar eklenmek istiyorum" in html


def test_goodbye_email_is_html_with_logo(unsub_client, monkeypatch):
    client, _ = unsub_client
    sent = []

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def starttls(self): pass
        def login(self, *a): pass
        def send_message(self, m): sent.append(m)

    from app.services import unsubscribe as svc
    monkeypatch.setattr(svc.smtplib, "SMTP", FakeSMTP)
    client.application.config["MAIL_SERVER"] = "smtp.test"
    client.application.config["MAIL_SENDER"] = "gmail@example.com"
    client.post("/cikis/", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"})
    user_msg = sent[0]
    assert user_msg["To"] == "a@example.com" and user_msg["Subject"] == "Listemizden çıkarıldınız"
    assert any(p.get_content_type() == "image/png" and p["Content-ID"] == "<logo>" for p in user_msg.walk())
    assert user_msg["From"] == "gmail@example.com"
    assert sent[1]["To"] == "info@mechasofttech.com"


def test_unsubscribe_firestore_store(tmp_path, monkeypatch):
    """What: with UNSUBSCRIBE_STORE=firestore the list is read/written through Firestore, not the file."""
    docs = {}

    class Doc:
        def __init__(self, id): self.id = id
        def create(self, data):
            from google.api_core.exceptions import AlreadyExists
            if self.id in docs:
                raise AlreadyExists("exists")
            docs[self.id] = {"email": data["email"]}

    class Snap:
        def __init__(self, d): self.d = d
        def to_dict(self): return self.d

    class Coll:
        def document(self, id): return Doc(id)
        def stream(self): return [Snap(d) for d in docs.values()]

    from app.services import unsubscribe as svc
    monkeypatch.setattr(svc, "_collection", lambda: Coll())

    class Cfg(TestingConfig):
        UNSUBSCRIBE_FILE = str(tmp_path / "u.txt")
        UNSUBSCRIBE_STORE = "firestore"
        UNSUB_SECRET = "test-secret"
        UNSUB_LIST_KEY = "list-key"

    client = create_app(Cfg).test_client()
    data = {"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"}
    assert client.post("/cikis/", data=data).status_code == 200
    assert client.post("/cikis/", data=data).status_code == 200  # repeat is harmless
    assert len(docs) == 1
    assert client.get("/cikis/liste?key=list-key").get_data(as_text=True).split() == ["a@example.com"]
    assert not (tmp_path / "u.txt").exists()


def test_goodbye_email_prefers_unsub_mail_settings(unsub_client, monkeypatch):
    """What: UNSUB_MAIL_* settings (company mailbox) win over the site's MAIL_* settings."""
    client, _ = unsub_client
    used = []

    class FakeSSL:
        def __init__(self, server, port, timeout=None): used.append((server, port))
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, *a): used.append(("login", a[0]))
        def send_message(self, m): used.append(("from", m["From"]))

    from app.services import unsubscribe as svc
    monkeypatch.setattr(svc.smtplib, "SMTP_SSL", FakeSSL)
    cfg = client.application.config
    cfg.update(MAIL_SERVER="smtp.gmail.com", UNSUB_MAIL_SERVER="mail.test", UNSUB_MAIL_PORT=465,
               UNSUB_MAIL_USERNAME="info@mechasofttech.com", UNSUB_MAIL_PASSWORD="x")
    client.post("/cikis/", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"})
    assert ("mail.test", 465) in used and ("from", "info@mechasofttech.com") in used


def _resub_token(email):
    return _token("resub:" + email)


def _opt_out(client, email="a@example.com"):
    client.post("/cikis/", data={"e": email, "t": _token(email), "confirm": "1"})


def test_resubscribe_asks_first_and_does_not_remove_on_get(unsub_client):
    """What: opening the add-back link only shows a question; nothing is removed yet."""
    client, store = unsub_client
    _opt_out(client)
    res = client.get("/cikis/geri", query_string={"e": "a@example.com", "t": _resub_token("a@example.com")})
    assert "Listeye tekrar katılmak istiyor musunuz?" in res.get_data(as_text=True)
    assert store.read_text(encoding="utf-8").split() == ["a@example.com"]


def test_resubscribe_confirm_removes_address(unsub_client):
    client, store = unsub_client
    _opt_out(client)
    _opt_out(client, "b@example.com")
    res = client.post("/cikis/geri", data={"e": "a@example.com", "t": _resub_token("a@example.com"), "confirm": "1"})
    assert "Tekrar aramıza hoş geldiniz" in res.get_data(as_text=True)
    assert store.read_text(encoding="utf-8").split() == ["b@example.com"]
    assert client.get("/cikis/liste?key=list-key").get_data(as_text=True).split() == ["b@example.com"]


def test_opt_out_link_cannot_be_used_to_resubscribe(unsub_client):
    """What: the signature of the opt-out link is rejected by the add-back page."""
    client, store = unsub_client
    _opt_out(client)
    res = client.post("/cikis/geri", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"})
    assert res.status_code == 400
    assert store.read_text(encoding="utf-8").split() == ["a@example.com"]


def test_goodbye_page_links_to_signed_resubscribe(unsub_client):
    client, _ = unsub_client
    html = client.post("/cikis/", data={"e": "a@example.com", "t": _token("a@example.com"), "confirm": "1"}).get_data(as_text=True)
    assert "/cikis/geri?e=a%40example.com&amp;t=" + _resub_token("a@example.com") in html


def test_resubscribe_firestore_deletes_document(tmp_path, monkeypatch):
    deleted = []

    class Doc:
        def __init__(self, id): self.id = id
        def delete(self): deleted.append(self.id)

    class Coll:
        def document(self, id): return Doc(id)

    from app.services import unsubscribe as svc
    monkeypatch.setattr(svc, "_collection", lambda: Coll())

    class Cfg(TestingConfig):
        UNSUBSCRIBE_STORE = "firestore"
        UNSUB_SECRET = "test-secret"

    client = create_app(Cfg).test_client()
    res = client.post("/cikis/geri", data={"e": "a@example.com", "t": _resub_token("a@example.com"), "confirm": "1"})
    assert res.status_code == 200 and len(deleted) == 1
