from flask import (
    Blueprint, abort, current_app, flash, g, jsonify, redirect,
    render_template, request, url_for,
)

from .content import DEFAULT_LANG, LANGUAGES, get_site, is_supported
from .forms import ContactForm
from .services.contact import handle_contact

bp = Blueprint("main", __name__)


# ---- language handling: URLs look like /en/ and /tr/ ----------------------

@bp.url_value_preprocessor
def pull_lang(endpoint, values):
    g.lang = (values or {}).pop("lang", None)
    if g.lang is not None and not is_supported(g.lang):
        abort(404)


@bp.url_defaults
def add_lang(endpoint, values):
    """Auto-fill `lang` in url_for() for language-scoped endpoints."""
    if "lang" in values or not g.get("lang"):
        return
    if current_app.url_map.is_endpoint_expecting(endpoint, "lang"):
        values["lang"] = g.lang


@bp.app_context_processor
def inject_site():
    lang = g.get("lang") or DEFAULT_LANG
    return {"site": get_site(lang), "lang": lang}


# ---- routes ----------------------------------------------------------------

@bp.get("/")
def root():
    """Send visitors to their browser language (falls back to English)."""
    best = request.accept_languages.best_match(list(LANGUAGES))
    return redirect(url_for("main.index", lang=best or DEFAULT_LANG))


@bp.get("/<lang>/")
def index():
    return render_template("index.html", form=ContactForm())


@bp.post("/<lang>/contact")
def contact():
    ui = get_site(g.lang)["ui"]
    form = ContactForm()
    wants_json = request.accept_mimetypes.best == "application/json"

    if form.validate_on_submit():
        # Honeypot filled in => bot: pretend success, store nothing.
        if not form.website.data:
            handle_contact({
                "lang": g.lang,
                "name": form.name.data.strip(),
                "email": form.email.data.strip(),
                "company": (form.company.data or "").strip(),
                "message": form.message.data.strip(),
            })
        if wants_json:
            return jsonify(ok=True, message=ui["success"])
        flash(ui["success"], "success")
        return redirect(url_for("main.index") + "#contact")

    if wants_json:
        errors = {f: [ui["errors"][f]] for f in form.errors if f in ui["errors"]}
        return jsonify(ok=False, errors=errors), 400
    return render_template("index.html", form=form), 400


@bp.get("/healthz")
def healthz():
    return {"status": "ok"}
