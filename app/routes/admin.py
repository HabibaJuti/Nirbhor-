import os

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_from_directory, url_for
from sqlalchemy import func

from ..extensions import db
from ..i18n import tr
from ..models import (AuditLog, Booking, BookingDuration, Complaint, EmergencyReport, Notification, Payment, Review,
                      ServiceCategory, Transaction, User, VerificationRecord, WorkerDocument, WorkerProfile)
from ..security import decrypt_text, login_required, role_required
from ..services.notify import notify

bp = Blueprint("admin", __name__, url_prefix="/admin")


def audit(action, target="", detail=""):
    db.session.add(AuditLog(admin_id=g.user.id, action=action, target=target, detail=detail[:300]))


@bp.route("")
@role_required("admin")
def dashboard():
    by_status = dict(db.session.query(Booking.status, func.count()).group_by(Booking.status).all())
    by_cat = db.session.query(ServiceCategory.name_bn, ServiceCategory.name_en, func.count(Booking.id)).outerjoin(
        Booking, Booking.category_id == ServiceCategory.id).group_by(ServiceCategory.id).all()
    stats = dict(
        workers=WorkerProfile.query.count(), customers=User.query.filter_by(role="customer").count(),
        pending=WorkerProfile.query.filter_by(verification_status="pending").count(),
        bookings=Booking.query.count(), open_sos=EmergencyReport.query.filter(EmergencyReport.status != "resolved").count(),
        open_complaints=Complaint.query.filter_by(status="open").count(),
        volume=db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter_by(status="success").scalar())
    return render_template("admin/dashboard.html", stats=stats, by_status=by_status, by_cat=by_cat)


@bp.route("/workers")
@role_required("admin")
def workers():
    status = request.args.get("status")
    q = WorkerProfile.query
    if status:
        q = q.filter_by(verification_status=status)
    return render_template("admin/workers.html", items=q.order_by(WorkerProfile.created_at.desc()).all(), status=status)


@bp.route("/workers/<int:wid>")
@role_required("admin")
def worker_detail(wid):
    w = db.session.get(WorkerProfile, wid) or abort(404)
    audit("view_worker_documents", f"worker:{w.id}")
    db.session.commit()
    history = VerificationRecord.query.filter_by(worker_id=w.id).order_by(VerificationRecord.created_at.desc()).all()
    return render_template("admin/worker_detail.html", w=w, nid=decrypt_text(w.nid_encrypted), history=history)


@bp.post("/workers/<int:wid>/verify")
@role_required("admin")
def verify(wid):
    w = db.session.get(WorkerProfile, wid) or abort(404)
    decision = request.form.get("decision")
    note = (request.form.get("note") or "").strip()[:300]
    if decision not in ("approved", "rejected") or w.verification_status not in ("pending", "rejected", "approved"):
        abort(400)
    if decision == "rejected" and not note:
        flash(tr("বাতিলের কারণ লিখুন।", "Please give a reason for rejection."), "error")
        return redirect(url_for("admin.worker_detail", wid=wid))
    w.verification_status = decision
    db.session.add(VerificationRecord(worker_id=w.id, admin_id=g.user.id, status=decision, note=note))
    audit(f"worker_{decision}", f"worker:{w.id}", note)
    notify(w.user_id, "আপনার যাচাই " + ("সম্পন্ন হয়েছে।" if decision == "approved" else "গৃহীত হয়নি: " + note),
           "Your verification was " + ("approved." if decision == "approved" else "rejected: " + note), "/worker")
    db.session.commit()
    flash(tr("সংরক্ষিত।", "Saved."), "success")
    return redirect(url_for("admin.workers", status="pending"))


@bp.route("/documents/<int:did>")
@login_required
def document(did):
    """Private files: only the owner or an admin. Never linked publicly, never in /static."""
    d = db.session.get(WorkerDocument, did) or abort(404)
    is_owner = g.user.worker and g.user.worker.id == d.worker_id
    if g.user.role != "admin" and not is_owner:
        abort(403)
    if g.user.role == "admin":
        audit("open_document", f"doc:{d.id}", d.kind)
        db.session.commit()
    folder, name = os.path.split(d.path)
    resp = send_from_directory(os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], folder), name, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _table(title_bn, title_en, cols, rows, actions=None):
    return render_template("admin/table.html", title=tr(title_bn, title_en), cols=cols, rows=rows, actions=actions)


@bp.route("/customers")
@role_required("admin")
def customers():
    users = User.query.filter_by(role="customer").order_by(User.created_at.desc()).all()
    rows = [[u.name or "-", u.phone, "✔" if u.is_active_user else "✖", u.created_at.strftime("%Y-%m-%d"),
             dict(form=url_for("admin.toggle_user", uid=u.id),
                  label=tr("বন্ধ করুন", "Disable") if u.is_active_user else tr("চালু করুন", "Enable"))] for u in users]
    return _table("গ্রাহক", "Customers", [tr("নাম", "Name"), tr("ফোন", "Phone"), tr("সক্রিয়", "Active"), tr("তারিখ", "Joined"), ""], rows)


@bp.post("/users/<int:uid>/toggle")
@role_required("admin")
def toggle_user(uid):
    u = db.session.get(User, uid) or abort(404)
    if u.role == "admin":
        abort(403)
    u.is_active_user = not u.is_active_user
    audit("toggle_user", f"user:{u.id}", "active" if u.is_active_user else "disabled")
    db.session.commit()
    return redirect(request.referrer or url_for("admin.customers"))


@bp.route("/bookings")
@role_required("admin")
def bookings():
    items = Booking.query.order_by(Booking.created_at.desc()).limit(200).all()
    rows = [[f"#{b.id}", b.customer.name or b.customer.phone, b.worker.user.name or "-", b.category.name(g.user.lang),
             b.duration.name(g.user.lang), tr("৳", "৳") + str(b.amount), b.start_at.strftime("%Y-%m-%d %H:%M"), b.status] for b in items]
    return _table("বুকিং", "Bookings", ["ID", tr("গ্রাহক", "Customer"), tr("কর্মী", "Worker"), tr("সেবা", "Service"),
                                        tr("সময়", "Duration"), tr("টাকা", "Amount"), tr("শুরু", "Start"), tr("অবস্থা", "Status")], rows)


@bp.route("/payments")
@role_required("admin")
def payments():
    items = Transaction.query.order_by(Transaction.created_at.desc()).limit(300).all()
    rows = [[t.txn_id, f"#{t.booking_id}", t.user.name if hasattr(t, "user") and t.user else t.user_id, t.direction,
             "৳" + str(t.amount), t.method, ("SANDBOX" if t.is_sandbox else "LIVE"), t.created_at.strftime("%Y-%m-%d %H:%M")] for t in items]
    return _table("লেনদেন", "Transactions", ["Txn", "Booking", "User", "Dir", tr("টাকা", "Amount"), tr("মাধ্যম", "Method"), "Mode", tr("তারিখ", "Date")], rows)


@bp.route("/sos", methods=["GET", "POST"])
@role_required("admin")
def sos():
    if request.method == "POST":
        r = db.session.get(EmergencyReport, request.form.get("id", type=int) or 0) or abort(404)
        st = request.form.get("status")
        if st in ("open", "handling", "resolved"):
            r.status, r.handled_by = st, g.user.id
            audit("sos_update", f"sos:{r.id}", st)
            db.session.commit()
        return redirect(url_for("admin.sos"))
    return render_template("admin/sos.html", items=EmergencyReport.query.order_by(EmergencyReport.created_at.desc()).limit(200).all())


@bp.route("/complaints", methods=["GET", "POST"])
@role_required("admin")
def complaints():
    if request.method == "POST":
        c = db.session.get(Complaint, request.form.get("id", type=int) or 0) or abort(404)
        c.status = "resolved"
        audit("complaint_resolved", f"complaint:{c.id}")
        db.session.commit()
        return redirect(url_for("admin.complaints"))
    items = Complaint.query.order_by(Complaint.created_at.desc()).all()
    rows = [[f"#{c.id}", c.user.name or c.user.phone, c.subject, c.body or "", c.status,
             dict(form=url_for("admin.complaints"), id=c.id, label=tr("সমাধান", "Resolve")) if c.status == "open" else ""] for c in items]
    return _table("অভিযোগ", "Complaints", ["ID", tr("ব্যবহারকারী", "User"), tr("বিষয়", "Subject"), tr("বিবরণ", "Details"), tr("অবস্থা", "Status"), ""], rows)


@bp.route("/reviews")
@role_required("admin")
def reviews():
    items = Review.query.order_by(Review.created_at.desc()).limit(200).all()
    rows = [[f"#{r.id}", r.customer.name or "-", "★" * r.rating, r.text or "", tr("লুকানো", "Hidden") if r.hidden else tr("দৃশ্যমান", "Visible"),
             dict(form=url_for("admin.toggle_review", rid=r.id), label=tr("দেখান", "Show") if r.hidden else tr("লুকান", "Hide"))] for r in items]
    return _table("রিভিউ", "Reviews", ["ID", tr("গ্রাহক", "Customer"), tr("রেটিং", "Rating"), tr("মন্তব্য", "Comment"), "", ""], rows)


@bp.post("/reviews/<int:rid>/toggle")
@role_required("admin")
def toggle_review(rid):
    r = db.session.get(Review, rid) or abort(404)
    r.hidden = not r.hidden
    audit("toggle_review", f"review:{r.id}", "hidden" if r.hidden else "visible")
    db.session.commit()
    return redirect(url_for("admin.reviews"))


@bp.route("/services", methods=["GET", "POST"])
@role_required("admin")
def services():
    if request.method == "POST":
        kind, rid = request.form.get("kind"), request.form.get("id", type=int)
        if kind == "new_category":
            bn, en = (request.form.get("name_bn") or "").strip(), (request.form.get("name_en") or "").strip()
            if bn and en:
                slug = "".join(ch for ch in en.lower() if ch.isalnum())[:30] or f"cat{ServiceCategory.query.count()+1}"
                if not ServiceCategory.query.filter_by(slug=slug).first():
                    db.session.add(ServiceCategory(slug=slug, name_bn=bn, name_en=en))
                    audit("add_category", slug)
        else:
            model = ServiceCategory if kind == "category" else BookingDuration if kind == "duration" else None
            row = db.session.get(model, rid) if model else None
            if row:
                row.active = not row.active
                audit(f"toggle_{kind}", f"{kind}:{row.id}", "on" if row.active else "off")
        db.session.commit()
        return redirect(url_for("admin.services"))
    return render_template("admin/services.html", cats=ServiceCategory.query.all(), durs=BookingDuration.query.all())


@bp.route("/audit")
@role_required("admin")
def audit_log():
    items = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(300).all()
    rows = [[a.created_at.strftime("%Y-%m-%d %H:%M"), a.admin.name if a.admin else "-", a.action, a.target or "", a.detail or ""] for a in items]
    return _table("অডিট লগ", "Audit log", [tr("সময়", "Time"), "Admin", tr("কাজ", "Action"), tr("লক্ষ্য", "Target"), tr("বিবরণ", "Detail")], rows)
