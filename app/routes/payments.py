from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from ..extensions import db
from ..i18n import tr
from ..models import Booking, Payment
from ..security import role_required
from ..services import payments as psvc

bp = Blueprint("payments", __name__, url_prefix="/pay")


def _own_booking(bid):
    b = db.session.get(Booking, bid)
    if not b or b.customer_id != g.user.id:
        abort(404)
    return b


@bp.route("/<int:bid>", methods=["GET", "POST"])
@role_required("customer")
def choose(bid):
    b = _own_booking(bid)
    if b.status not in ("accepted", "in_progress", "completed") or b.paid:
        flash(tr("এই বুকিংয়ের জন্য এখন পেমেন্ট করা যাবে না।", "This booking cannot be paid right now."), "error")
        return redirect(url_for("customer.bookings"))
    if request.method == "POST":
        method = request.form.get("method")
        if method not in psvc.PROVIDERS:
            flash(tr("বিকাশ বা নগদ বেছে নিন।", "Choose bKash or Nagad."), "error")
            return render_template("payments/choose.html", b=b), 400
        p = psvc.start_payment(b, method)
        if p.is_sandbox:
            db.session.commit()
            return redirect(url_for("payments.sandbox", pid=p.id))
        try:
            url = psvc.PROVIDERS[method].create_payment(p, url_for("payments.callback", pid=p.id, _external=True))
        except psvc.NotConfigured as e:
            db.session.rollback()
            flash(str(e), "error")
            return render_template("payments/choose.html", b=b), 503
        db.session.commit()
        return redirect(url)
    return render_template("payments/choose.html", b=b)


@bp.route("/sandbox/<int:pid>")
@role_required("customer")
def sandbox(pid):
    p = db.session.get(Payment, pid)
    if not p or p.booking.customer_id != g.user.id or not p.is_sandbox:
        abort(404)
    return render_template("payments/sandbox.html", p=p)


@bp.post("/sandbox/<int:pid>/<outcome>")
@role_required("customer")
def sandbox_result(pid, outcome):
    p = db.session.get(Payment, pid)
    if not p or p.booking.customer_id != g.user.id or not p.is_sandbox or p.status != "initiated":
        abort(404)
    if outcome == "success":
        psvc.settle_success(p)
        flash(tr("স্যান্ডবক্স পেমেন্ট সফল (আসল টাকা কাটা হয়নি)।", "Sandbox payment succeeded (no real money moved)."), "success")
    else:
        p.status = "failed" if outcome == "fail" else "cancelled"
        flash(tr("পেমেন্ট সম্পন্ন হয়নি।", "Payment was not completed."), "error")
    db.session.commit()
    return redirect(url_for("customer.bookings"))


@bp.route("/callback/<int:pid>")
@role_required("customer")
def callback(pid):
    """Live providers redirect here. Success is decided ONLY by the server-side verify() call."""
    p = db.session.get(Payment, pid)
    if not p or p.booking.customer_id != g.user.id:
        abort(404)
    try:
        ok = psvc.PROVIDERS[p.method].verify(p, request.args)
    except psvc.NotConfigured:
        ok = False
    if ok:
        psvc.settle_success(p)
    else:
        p.status = "failed"
    db.session.commit()
    return redirect(url_for("customer.bookings"))
