import os
from datetime import datetime

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request,
                   send_from_directory, url_for)
from sqlalchemy import func

from ..extensions import db
from ..i18n import tr
from ..models import (Availability, Booking, BookingDuration, EmergencyReport, Location, Notification,
                      ServiceCategory, ServiceRate, Transaction, VerificationRecord, WorkerDocument, WorkerProfile)
from ..security import (decrypt_text, encrypt_text, login_required, role_required, save_private_image, valid_nid)
from ..services import bookings as bsvc
from ..services.notify import notify_admins

bp = Blueprint("worker", __name__, url_prefix="/worker")

STEPS = 6


def _wp():
    return g.user.worker


def _doc(w, kind):
    return next((d for d in w.documents if d.kind == kind), None)


def _loc_ok(div, dis, upa):
    """Server-side check that the chosen dropdown values form a real division > district > upazila chain."""
    d, s, u = (db.session.get(Location, i) if i else None for i in (div, dis, upa))
    return bool(d and s and u and d.kind == "division" and s.kind == "district" and u.kind == "upazila"
                and s.parent_id == d.id and u.parent_id == s.id)


@bp.route("")
@role_required("worker")
def dashboard():
    w = _wp()
    pending = Booking.query.filter_by(worker_id=w.id, status="pending").count()
    upcoming = Booking.query.filter(Booking.worker_id == w.id, Booking.status.in_(["accepted", "in_progress"])).count()
    earned = db.session.query(func.coalesce(func.sum(Transaction.amount), 0)).filter_by(
        user_id=g.user.id, direction="credit", status="success").scalar()
    avg, n = w.avg_rating()
    recent = Booking.query.filter_by(worker_id=w.id, status="pending").order_by(Booking.start_at).limit(5).all()
    return render_template("worker/dashboard.html", w=w, pending=pending, upcoming=upcoming, earned=earned,
                           avg=avg, n_reviews=n, recent=recent)


# ---------------- multi-step registration (resumable) ----------------
@bp.route("/register", methods=["GET", "POST"])
@role_required("worker")
def register():
    w = _wp()
    step = request.values.get("step", type=int) or min(max(w.reg_step or 1, 1), STEPS)
    step = min(max(step, 1), STEPS)
    if request.method == "POST":
        action = request.form.get("action", "next")
        err = _save_step(w, step)
        if err:
            flash(err, "error")
            return _render_step(w, step), 400
        db.session.commit()
        if action == "later":
            flash(tr("আপনার তথ্য সংরক্ষিত হয়েছে। পরে চালিয়ে যেতে পারবেন।", "Saved. You can continue later."), "success")
            return redirect(url_for("worker.dashboard"))
        if step == STEPS:
            return redirect(url_for("worker.dashboard"))
        w.reg_step = max(w.reg_step or 1, step + 1)
        db.session.commit()
        return redirect(url_for("worker.register", step=step + 1))
    return _render_step(w, step)


def _render_step(w, step):
    cats = ServiceCategory.query.filter_by(active=True).all()
    durs = BookingDuration.query.filter_by(active=True).all()
    rates = {(r.category_id, r.duration_id): r.rate for r in w.rates}
    avail = {a.weekday: a for a in w.availability}
    return render_template(f"worker/reg_{step}.html", w=w, step=step, steps=STEPS, cats=cats, durs=durs, rates=rates,
                           avail=avail, nid=decrypt_text(w.nid_encrypted), front=_doc(w, "nid_front"),
                           back=_doc(w, "nid_back"), face=_doc(w, "face"), photo=_doc(w, "photo"))


def _save_step(w, step):
    f = request.form
    if step == 1:
        div, dis, upa = f.get("division_id", type=int), f.get("district_id", type=int), f.get("upazila_id", type=int)
        if not _loc_ok(div, dis, upa):
            return tr("বিভাগ, জেলা ও উপজেলা সঠিকভাবে বেছে নিন।", "Please choose a valid division, district and upazila.")
        area, addr = (f.get("area") or "").strip(), (f.get("address") or "").strip()
        if not area or len(addr) < 5:
            return tr("এলাকা ও বিস্তারিত ঠিকানা দিন।", "Please enter your area and detailed address.")
        w.division_id, w.district_id, w.upazila_id, w.area, w.address = div, dis, upa, area[:120], addr[:300]
        lat, lng = f.get("gps_lat", type=float), f.get("gps_lng", type=float)  # optional, user-permitted
        if lat is not None and lng is not None and -90 <= lat <= 90 and -180 <= lng <= 180:
            w.gps_lat, w.gps_lng = lat, lng
        return None
    if step == 2:
        nid = valid_nid(f.get("nid"))
        if f.get("nid") and not nid:
            return tr("NID নম্বর ১০, ১৩ বা ১৭ সংখ্যার হতে হবে।", "NID must have 10, 13 or 17 digits.")
        if nid:
            w.nid_encrypted = encrypt_text(nid)
        if not w.nid_encrypted:
            return tr("NID নম্বর দিন।", "Please enter your NID number.")
        return _save_docs(w, [("nid_front", "nid_front"), ("nid_back", "nid_back")], required=True)
    if step == 3:
        return _save_docs(w, [("photo", "photo"), ("face", "face")], required=True)
    if step == 4:
        cats = ServiceCategory.query.filter_by(active=True).all()
        durs = BookingDuration.query.filter_by(active=True).all()
        new = {}
        for c in cats:
            for d in durs:
                raw = (f.get(f"rate_{c.id}_{d.id}") or "").strip()
                if raw:
                    if not raw.isdigit() or not (10 <= int(raw) <= 200000):
                        return tr("রেট ১০ থেকে ২,০০,০০০ টাকার মধ্যে হতে হবে।", "Rates must be between ৳10 and ৳200,000.")
                    new[(c.id, d.id)] = int(raw)
        if not new:
            return tr("কমপক্ষে একটি সেবার রেট দিন।", "Set a rate for at least one service.")
        ServiceRate.query.filter_by(worker_id=w.id).delete()
        for (cid, did), r in new.items():
            db.session.add(ServiceRate(worker_id=w.id, category_id=cid, duration_id=did, rate=r))
        w.experience_years = min(max(f.get("experience", type=int) or 0, 0), 60)
        w.bio = (f.get("bio") or "").strip()[:500]
        return None
    if step == 5:
        days = [int(x) for x in f.getlist("days") if x.isdigit() and 0 <= int(x) <= 6]
        if not days:
            return tr("কমপক্ষে একটি দিন বেছে নিন।", "Choose at least one available day.")
        s, e = f.get("start_hour", type=int, default=8), f.get("end_hour", type=int, default=20)
        if not (0 <= s < e <= 24):
            return tr("সময় সঠিক নয়।", "Invalid hours.")
        Availability.query.filter_by(worker_id=w.id).delete()
        for d in days:
            db.session.add(Availability(worker_id=w.id, weekday=d, start_hour=s, end_hour=e))
        w.is_available = True
        return None
    if step == 6:
        missing = []
        if not _loc_ok(w.division_id, w.district_id, w.upazila_id): missing.append(1)
        if not (w.nid_encrypted and _doc(w, "nid_front") and _doc(w, "nid_back")): missing.append(2)
        if not (_doc(w, "photo") and _doc(w, "face")): missing.append(3)
        if not w.rates: missing.append(4)
        if not w.availability: missing.append(5)
        if missing:
            return tr(f"ধাপ {missing} সম্পূর্ণ করুন।", f"Please complete step(s) {missing} first.")
        if w.verification_status in ("incomplete", "rejected"):
            w.verification_status = "pending"
            db.session.add(VerificationRecord(worker_id=w.id, status="submitted"))
            notify_admins("একজন কর্মী যাচাইয়ের জন্য তথ্য জমা দিয়েছেন।", "A worker submitted documents for verification.", "/admin/workers?status=pending")
        return None


def _save_docs(w, pairs, required):
    changed = False
    for field, kind in pairs:
        fs = request.files.get(field)
        existing = _doc(w, kind)
        if not fs or not fs.filename:
            if required and not existing:
                return tr("সব ছবি আপলোড করুন।", "Please upload all the required images.")
            continue
        try:
            rel = save_private_image(fs, f"worker_{w.id}")
        except ValueError:
            return tr("ছবি সঠিক নয়। JPG/PNG/WEBP ফাইল (সর্বোচ্চ ৮ MB) দিন।", "Invalid image. Use a JPG/PNG/WEBP file up to 8 MB.")
        if existing:
            try:
                os.remove(os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], existing.path))
            except OSError:
                pass
            db.session.delete(existing)
        doc = WorkerDocument(worker_id=w.id, kind=kind, path=rel)
        db.session.add(doc)
        changed = True
        if kind.startswith("nid") or kind == "face":
            _try_ocr(doc, rel)
    if changed and w.verification_status == "approved" and any(k in ("nid_front", "nid_back", "face") for _, k in pairs):
        w.verification_status = "pending"  # changed identity images must be re-checked
        db.session.add(VerificationRecord(worker_id=w.id, status="submitted", note="documents replaced"))
    return None


def _try_ocr(doc, rel):
    """Optional OCR/barcode hint for admins. NOT proof of authenticity. Skipped if libs are missing."""
    from ..services.nid import extract_hint
    try:
        doc.ocr_hint = extract_hint(os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], rel), doc.kind)
    except Exception:
        doc.ocr_hint = None


# ---------------- work lists ----------------
@bp.route("/jobs")
@role_required("worker")
def jobs():
    items = Booking.query.filter_by(worker_id=_wp().id, status="pending").order_by(Booking.start_at).all()
    return render_template("worker/jobs.html", items=items)


@bp.route("/my-work")
@role_required("worker")
def my_work():
    w = _wp()
    active = Booking.query.filter(Booking.worker_id == w.id, Booking.status.in_(["accepted", "in_progress"])).order_by(Booking.start_at).all()
    history = Booking.query.filter(Booking.worker_id == w.id, Booking.status.in_(["completed", "rejected", "cancelled"])).order_by(Booking.start_at.desc()).limit(50).all()
    return render_template("worker/my_work.html", active=active, history=history)


@bp.post("/booking/<int:bid>/<action>")
@role_required("worker")
def booking_action(bid, action):
    b = db.session.get(Booking, bid)
    if not b or b.worker_id != _wp().id:
        abort(404)
    target = {"accept": "accepted", "reject": "rejected", "start": "in_progress", "complete": "completed"}.get(action)
    if not target:
        abort(400)
    err = bsvc.change_status(b, target, "worker")
    if not err:
        db.session.commit()
    wants_json = request.is_json or request.headers.get("Accept", "").startswith("application/json")
    msgs = {"bad_transition": tr("এই পরিবর্তন সম্ভব নয়।", "That change is not allowed."),
            "conflict": tr("এই সময়ে আপনার আরেকটি কাজ আছে।", "You already have work at that time.")}
    if wants_json:
        return jsonify({"ok": not err, "status": b.status, "message": msgs.get(err, "")}), (400 if err else 200)
    flash(msgs[err] if err else tr("আপডেট হয়েছে।", "Updated."), "error" if err else "success")
    return redirect(request.referrer or url_for("worker.jobs"))


# ---------------- money ----------------
@bp.route("/earnings")
@role_required("worker")
def earnings():
    uid = g.user.id
    credits = Transaction.query.filter_by(user_id=uid, direction="credit", status="success").order_by(Transaction.created_at.desc()).all()
    total = sum(t.amount for t in credits)
    unpaid = db.session.query(func.coalesce(func.sum(Booking.amount), 0)).filter(
        Booking.worker_id == _wp().id, Booking.status == "completed",
        ~Booking.payments.any(status="success")).scalar()
    done = Booking.query.filter_by(worker_id=_wp().id, status="completed").count()
    return render_template("worker/earnings.html", credits=credits, total=total, unpaid=unpaid, done=done)


# ---------------- SOS ----------------
@bp.route("/sos")
@role_required("worker")
def sos():
    last = EmergencyReport.query.filter_by(worker_id=_wp().id).order_by(EmergencyReport.created_at.desc()).first()
    return render_template("worker/sos.html", last=last, contact=current_app.config["EMERGENCY_CONTACT_PHONE"])


@bp.post("/sos/send")
@role_required("worker")
def sos_send():
    if request.form.get("confirm") != "yes":
        return redirect(url_for("worker.sos"))
    lat, lng = request.form.get("lat", type=float), request.form.get("lng", type=float)
    is_test = current_app.config["DEMO_MODE"] or g.user.is_demo or request.form.get("test") == "1"
    rep = EmergencyReport(worker_id=_wp().id, is_test=is_test, note=(request.form.get("note") or "")[:300])
    if lat is not None and lng is not None and -90 <= lat <= 90 and -180 <= lng <= 180:
        rep.gps_lat, rep.gps_lng = lat, lng
    db.session.add(rep)
    db.session.flush()
    notify_admins(("[পরীক্ষা] " if is_test else "") + f"জরুরি সাহায্যের অনুরোধ: {g.user.name}",
                  ("[TEST] " if is_test else "") + f"SOS request from {g.user.name}", "/admin/sos")
    db.session.commit()
    return redirect(url_for("worker.sos"))
