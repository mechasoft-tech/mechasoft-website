"""Opt-out page for the mailing list: /cikis/ (confirm) and /cikis/liste (list for the sender script)."""
import hmac

from flask import Blueprint, Response, abort, current_app, render_template, request

from . import csrf
from .services import unsubscribe as svc

bp = Blueprint("unsubscribe", __name__, url_prefix="/cikis")


@bp.after_request
def _no_index(resp):
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "no-store"
    return resp


# The link is already signed per address, and mail clients POST without a CSRF token
# (one-click unsubscribe), so these routes are exempt from the form CSRF check.
@bp.route("/", methods=["GET", "POST"])
@csrf.exempt
def confirm():
    email = (request.values.get("e") or "").strip().lower()
    token = request.values.get("t") or ""
    valid = "@" in email and svc.is_valid(email, token)

    # Mail client's one-click request (RFC 8058): handle without showing a page.
    if request.method == "POST" and request.form.get("List-Unsubscribe") == "One-Click":
        if not valid:
            return Response("Hata", status=400, mimetype="text/plain")
        try:
            svc.add(email)
        except Exception:  # noqa: BLE001 - file or Firestore failure
            current_app.logger.exception("Could not store opt-out")
            return Response("Hata", status=500, mimetype="text/plain")
        return Response("Tamam", mimetype="text/plain")

    if not valid:
        return render_template("unsubscribe.html", state="invalid", email=email), 400

    if request.method == "POST" and "confirm" in request.form:
        try:
            svc.add(email)
        except Exception:  # noqa: BLE001 - file or Firestore failure
            current_app.logger.exception("Could not store opt-out")
            return render_template("unsubscribe.html", state="error", email=email), 500
        try:
            svc.notify(email)
        except Exception:  # noqa: BLE001 - the opt-out is saved; the emails are a courtesy
            current_app.logger.exception("Opt-out emails failed")
        return render_template("unsubscribe.html", state="done", email=email, back_link=svc.resubscribe_link(email))

    return render_template("unsubscribe.html", state="ask", email=email, token=token)


@bp.route("/geri", methods=["GET", "POST"])
@csrf.exempt
def resubscribe():
    """Undo an opt-out. Asks first, because mail scanners may open links on their own."""
    email = (request.values.get("e") or "").strip().lower()
    token = request.values.get("t") or ""
    if "@" not in email or not svc.is_valid(email, token, "resub:"):
        return render_template("unsubscribe.html", state="invalid", email=email), 400
    if request.method == "POST" and "confirm" in request.form:
        try:
            svc.remove(email)
        except Exception:  # noqa: BLE001 - file or Firestore failure
            current_app.logger.exception("Could not remove opt-out")
            return render_template("unsubscribe.html", state="error", email=email), 500
        try:
            svc.notify_back(email)
        except Exception:  # noqa: BLE001 - the change is saved; the note is a courtesy
            current_app.logger.exception("Re-subscribe note failed")
        return render_template("unsubscribe.html", state="back_done", email=email)
    return render_template("unsubscribe.html", state="back_ask", email=email, token=token)


@bp.get("/liste")
def listing():
    """Opt-out list as plain text, for send_mails.py. Needs the shared key."""
    key = current_app.config["UNSUB_LIST_KEY"]
    given = request.args.get("key", "")
    if not key or not hmac.compare_digest(key, given):
        abort(404)
    return Response("\n".join(svc.read_list()) + "\n", mimetype="text/plain")
