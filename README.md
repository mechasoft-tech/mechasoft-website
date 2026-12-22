# Mechasoft website

Single-page marketing site for Mechasoft, built with Flask and Jinja.

## Run

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python wsgi.py                # http://127.0.0.1:5000
```

Production: `gunicorn wsgi:app`. Tests: `pytest`.

## Docker

```bash
cp .env.example .env          # set SECRET_KEY (and optionally SMTP)
docker compose up --build     # http://localhost:8000
```

The image runs gunicorn as a non-root user and exposes a healthcheck on
`/healthz`. Contact messages persist in the `messages` volume.

## Contact form

`POST /contact` validates (Flask-WTF, CSRF, honeypot), appends every message to
`MESSAGES_FILE` (JSON lines), then emails `CONTACT_RECIPIENT` if SMTP is
configured (`MAIL_*` env vars, see `.env.example`). Without SMTP, messages are
only stored, so nothing is lost. `static/js/contact.js` enhances the form with
fetch; it also works without JavaScript.

## Layout

```
app/
  __init__.py      application factory (create_app)
  config.py        config classes (env-driven)
  routes.py        blueprint: / and /healthz
  content/         en.py, tr.py: ALL copy per language  <- edit here
  templates/
    base.html      head, fonts, stylesheets
    index.html     ordered list of section includes
    sections/      one partial per page section
    components/    Jinja macros (buttons, headings, icons, illustrations)
  static/
    css/           tokens -> base -> components -> sections
    img/           logo
```

## Editing

- **Copy:** `app/content/en.py` and `tr.py` (keep keys identical); contact details are in `content/__init__.py`. To add a language, create `<code>.py` and register it in `LANGUAGES`. 
- **Colors:** design tokens in `static/css/tokens.css`.
- **New section:** add `templates/sections/foo.html`, include it in
  `index.html`, add data to `content.py`, styles to `sections.css`.

The original design export lives in `Mechasoft Landing Page-html/` for reference.
