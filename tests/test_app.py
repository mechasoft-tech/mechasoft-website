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
