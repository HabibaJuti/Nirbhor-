from flask import Blueprint, g, redirect, render_template, request, send_from_directory, session, url_for, current_app

from ..extensions import db
from ..models import ServiceCategory

bp = Blueprint("main", __name__)


def home_for(user):
    if not user:
        return url_for("main.landing")
    if user.role == "admin":
        return url_for("admin.dashboard")
    if user.role == "worker":
        return url_for("worker.dashboard")
    if user.role == "customer":
        return url_for("customer.search")
    return url_for("auth.onboarding")


@bp.route("/")
def landing():
    if g.user:
        return redirect(home_for(g.user))
    return render_template("landing.html", categories=ServiceCategory.query.filter_by(active=True).all())


@bp.route("/lang/<code>")
def set_lang(code):
    if code in ("bn", "en"):
        session["lang"] = code
        if g.user:
            g.user.lang = code
            db.session.commit()
    nxt = request.referrer or url_for("main.landing")
    return redirect(nxt)


@bp.route("/help")
def help_page():
    return render_template("help.html")


@bp.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(current_app.static_folder, "manifest.webmanifest", mimetype="application/manifest+json")


@bp.route("/sw.js")
def service_worker():
    # served from the root so its scope covers the whole site
    resp = send_from_directory(current_app.static_folder, "sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@bp.route("/notifications")
def notifications():
    from ..models import Notification
    if not g.user:
        return redirect(url_for("auth.login"))
    items = Notification.query.filter_by(user_id=g.user.id).order_by(Notification.created_at.desc()).limit(50).all()
    for n in items:
        n.is_read = True
    db.session.commit()
    return render_template("notifications.html", items=items)


@bp.route("/media/photo/<int:wid>")
def worker_photo(wid):
    """Profile photo (not NID, not face-check selfie). Any logged-in user may view it."""
    import os
    from flask import abort
    from ..models import WorkerDocument, WorkerProfile
    if not g.user:
        abort(403)
    d = WorkerDocument.query.filter_by(worker_id=wid, kind="photo").first()
    w = db.session.get(WorkerProfile, wid)
    if not d or not w or (w.verification_status != "approved" and g.user.role != "admin"
                          and not (g.user.worker and g.user.worker.id == wid)):
        abort(404)
    folder, name = os.path.split(d.path)
    return send_from_directory(os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], folder), name, mimetype="image/jpeg")
