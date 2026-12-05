from datetime import datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import func

from ..extensions import db
from ..i18n import tr
from ..models import (Booking, BookingDuration, Complaint, CustomerProfile, Location, Review, ServiceCategory,
                      ServiceRate, Transaction, User, WorkerProfile)
from ..security import role_required
from ..services import bookings as bsvc
from .worker import _loc_ok

bp = Blueprint("customer", __name__)


@bp.route("/customer/profile", methods=["GET", "POST"])
@role_required("customer")
def profile():
    c = g.user.customer
    if request.method == "POST":
        f = request.form
        div, dis, upa = f.get("division_id", type=int), f.get("district_id", type=int), f.get("upazila_id", type=int)
        if not _loc_ok(div, dis, upa) or not (f.get("area") or "").strip() or len((f.get("address") or "").strip()) < 5:
            flash(tr("সম্পূর্ণ ঠিকানা দিন।", "Please enter your complete address."), "error")
            return render_template("customer/profile.html", c=c), 400
        c.division_id, c.district_id, c.upazila_id = div, dis, upa
        c.area, c.address = f["area"].strip()[:120], f["address"].strip()[:300]
        name = (f.get("name") or "").strip()
        if len(name) >= 2:
            g.user.name = name[:80]
        db.session.commit()
        flash(tr("প্রোফাইল সংরক্ষিত হয়েছে।", "Profile saved."), "success")
        return redirect(url_for("customer.search"))
    return render_template("customer/profile.html", c=c)


@bp.route("/customer")
@role_required("customer")
def search():
    if not g.user.customer.district_id:
        return redirect(url_for("customer.profile"))
    a = request.args
    q = WorkerProfile.query.join(User, User.id == WorkerProfile.user_id).filter(
        WorkerProfile.verification_status == "approved", WorkerProfile.is_available.is_(True),
        User.is_active_user.is_(True))
    for key, col in (("division_id", WorkerProfile.division_id), ("district_id", WorkerProfile.district_id),
                     ("upazila_id", WorkerProfile.upazila_id)):
        v = a.get(key, type=int)
        if v:
            q = q.filter(col == v)
    if a.get("area", "").strip():
        q = q.filter(WorkerProfile.area.ilike(f"%{a['area'].strip()}%"))
    cat, dur = a.get("category_id", type=int), a.get("duration_id", type=int)
    if cat or dur:
        rq = db.session.query(ServiceRate.worker_id)
        if cat: rq = rq.filter(ServiceRate.category_id == cat)
        if dur: rq = rq.filter(ServiceRate.duration_id == dur)
        q = q.filter(WorkerProfile.id.in_(rq))
    else:
        q = q.filter(WorkerProfile.id.in_(db.session.query(ServiceRate.worker_id)))
    workers = q.limit(60).all()
    cards = []
    for w in workers:
        avg, n = w.avg_rating()
        shown = [r for r in w.rates if (not cat or r.category_id == cat) and (not dur or r.duration_id == dur)]
        cards.append(dict(w=w, avg=avg, n=n, rates=sorted(shown, key=lambda r: r.rate)[:3]))
    cards.sort(key=lambda c: -(c["avg"] or 0))
    return render_template("customer/search.html", cards=cards, cats=ServiceCategory.query.filter_by(active=True).all(),
                           durs=BookingDuration.query.filter_by(active=True).all(), f=a)


@bp.route("/workers/<int:wid>")
@role_required("customer")
def worker_public(wid):
    w = db.session.get(WorkerProfile, wid)
    if not w or w.verification_status != "approved":
        abort(404)
    avg, n = w.avg_rating()
    reviews = Review.query.filter_by(worker_id=w.id, hidden=False).order_by(Review.created_at.desc()).limit(10).all()
    from ..i18n import current_lang
    lang = current_lang()
    return render_template("customer/worker.html", w=w, avg=avg, n=n, reviews=reviews, c=g.user.customer,
                           units={d.id: d.unit(lang) for d in BookingDuration.query.all()},
                           rates=[dict(cat=r.category_id, dur=r.duration_id, rate=r.rate, code=r.duration.code) for r in w.rates],
                           durs={d.id: d for d in BookingDuration.query.all()},
                           cats={c.id: c for c in ServiceCategory.query.all()})


@bp.post("/workers/<int:wid>/book")
@role_required("customer")
def book(wid):
    w = db.session.get(WorkerProfile, wid)
    if not w:
        abort(404)
    f = request.form
    cat = db.session.get(ServiceCategory, f.get("category_id", type=int) or 0)
    dur = db.session.get(BookingDuration, f.get("duration_id", type=int) or 0)
    try:
        start = datetime.strptime(f.get("date", "") + " " + f.get("time", ""), "%Y-%m-%d %H:%M")
    except ValueError:
        start = None
    div, dis, upa = f.get("division_id", type=int), f.get("district_id", type=int), f.get("upazila_id", type=int)
    msgs = {"bad_quantity": tr("পরিমাণ সঠিক নয়।", "Invalid quantity."),
            "past_date": tr("ভবিষ্যতের তারিখ দিন।", "Choose a future date and time."),
            "worker_unavailable": tr("এই কর্মী এখন পাওয়া যাচ্ছে না।", "This worker is not available."),
            "no_rate": tr("এই সেবা/সময়ের রেট নেই।", "The worker has no rate for that combination."),
            "conflict": tr("এই সময়ে কর্মী অন্য কাজে ব্যস্ত।", "The worker is already booked at that time.")}
    err = None
    if not (cat and dur and start):
        err = tr("সেবা, সময়ের ধরন ও তারিখ দিন।", "Choose service, duration, date and time.")
    elif not _loc_ok(div, dis, upa) or not (f.get("area") or "").strip() or len((f.get("address") or "").strip()) < 5:
        err = tr("কাজের সম্পূর্ণ ঠিকানা দিন।", "Enter the full address for the job.")
    if not err:
        b, e = bsvc.create_booking(g.user, w, cat, dur, f.get("quantity", type=int) or 1, start,
                                   dict(division_id=div, district_id=dis, upazila_id=upa, area=f["area"].strip()[:120],
                                        address=f["address"].strip()[:300]), f.get("notes", ""))
        err = msgs.get(e) if e else None
    if err:
        flash(err, "error")
        return redirect(url_for("customer.worker_public", wid=wid))
    db.session.commit()
    flash(tr("বুকিং অনুরোধ পাঠানো হয়েছে। কর্মীর উত্তরের অপেক্ষা করুন।", "Booking request sent. Wait for the worker to respond."), "success")
    return redirect(url_for("customer.bookings"))


@bp.route("/customer/bookings")
@role_required("customer")
def bookings():
    items = Booking.query.filter_by(customer_id=g.user.id).order_by(Booking.created_at.desc()).all()
    return render_template("customer/bookings.html", items=items)


@bp.post("/customer/booking/<int:bid>/cancel")
@role_required("customer")
def cancel(bid):
    b = db.session.get(Booking, bid)
    if not b or b.customer_id != g.user.id:
        abort(404)
    err = bsvc.change_status(b, "cancelled", "customer")
    if not err:
        db.session.commit()
    flash(tr("বুকিং বাতিল হয়েছে।", "Booking cancelled.") if not err else tr("বাতিল করা যাচ্ছে না।", "Cannot cancel this booking."),
          "success" if not err else "error")
    return redirect(url_for("customer.bookings"))


@bp.post("/customer/booking/<int:bid>/review")
@role_required("customer")
def review(bid):
    b = db.session.get(Booking, bid)
    if not b or b.customer_id != g.user.id:
        abort(404)
    rating = request.form.get("rating", type=int)
    if b.status != "completed" or b.review or not rating or not 1 <= rating <= 5:
        flash(tr("রিভিউ দেওয়া সম্ভব নয়।", "You cannot review this booking."), "error")
        return redirect(url_for("customer.bookings"))
    db.session.add(Review(booking_id=b.id, customer_id=g.user.id, worker_id=b.worker_id, rating=rating,
                          text=(request.form.get("text") or "").strip()[:600]))
    db.session.commit()
    flash(tr("ধন্যবাদ! রিভিউ জমা হয়েছে।", "Thank you! Review submitted."), "success")
    return redirect(url_for("customer.bookings"))


@bp.route("/customer/payments")
@role_required("customer")
def payments():
    items = Transaction.query.filter_by(user_id=g.user.id, direction="debit").order_by(Transaction.created_at.desc()).all()
    return render_template("customer/payments.html", items=items)


@bp.post("/complaint")
def complaint():
    if not g.user or g.user.role not in ("worker", "customer"):
        abort(403)
    subject = (request.form.get("subject") or "").strip()[:120]
    if len(subject) < 3:
        flash(tr("বিষয় লিখুন।", "Please enter a subject."), "error")
    else:
        db.session.add(Complaint(user_id=g.user.id, booking_id=request.form.get("booking_id", type=int), subject=subject,
                                 body=(request.form.get("body") or "").strip()[:1000]))
        db.session.commit()
        flash(tr("অভিযোগ জমা হয়েছে।", "Complaint submitted."), "success")
    return redirect(request.referrer or url_for("main.landing"))
