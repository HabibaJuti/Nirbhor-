"""Labelled DEMO dataset: ~18 workers, 16 customers, ~50 bookings with payments, reviews, complaints and SOS.

Used by `python demo_full.py` and by AUTO_DEMO=1 on demo deployments. Every demo user has is_demo=True,
a [ডেমো] tag in the name and PIN 1234. Never use on a site with real users' trust.
"""
import os
import random
from datetime import datetime, timedelta

from flask import current_app
from PIL import Image, ImageDraw

from ..extensions import db
from ..models import (Availability, Booking, BookingDuration, Complaint, CustomerProfile, EmergencyReport, Location,
                      Notification, Payment, Review, ServiceCategory, ServiceRate, Transaction, User,
                      VerificationRecord, WorkerDocument, WorkerProfile)
from ..security import encrypt_text, hash_pin
from .seed import ensure_admin

PIN = "1234"
TAG = " [ডেমো]"
COLORS = [(0, 96, 55), (27, 111, 165), (180, 83, 9), (21, 128, 61), (123, 31, 162), (68, 90, 100), (190, 24, 93), (3, 105, 161)]

# phone, name, (division, district, nth upazila of that district), years, bio, services, status
WORKERS = [
    ("01700000001", "রহিমা বেগম", ("Dhaka", "Dhaka", 0), 6, "ঘর পরিষ্কারে ৬ বছরের অভিজ্ঞতা। সময়মতো আসি, কাজ পরিপাটি করি।", ["cleaning", "household"], "approved"),
    ("01700000002", "সালমা খাতুন", ("Dhaka", "Dhaka", 1), 8, "দেশি ও বিদেশি সব ধরনের রান্না পারি। পরিচ্ছন্নতা মেনে কাজ করি।", ["cooking"], "approved"),
    ("01700000003", "ফাতেমা আক্তার", ("Dhaka", "Dhaka", 2), 5, "শিশুদের যত্নে অভিজ্ঞ। ধৈর্য ও ভালোবাসা নিয়ে কাজ করি।", ["babycare", "household"], "approved"),
    ("01700000004", "নাসরিন সুলতানা", ("Chattogram", "Chattogram", 0), 4, "চট্টগ্রামে রান্না ও ঘর পরিষ্কারের কাজ করি।", ["cooking", "cleaning"], "approved"),
    ("01700000005", "জান্নাতুল ফেরদৌস", ("Sylhet", "Sylhet", 0), 7, "শিশু যত্ন ও ঘর পরিষ্কার দুটোই করি।", ["babycare", "cleaning"], "approved"),
    ("01700000006", "মরিয়ম বিবি", ("Rajshahi", "Rajshahi", 0), 3, "নতুন কর্মী, পরিশ্রমী ও বিশ্বস্ত।", ["household", "cleaning"], "approved"),
    ("01700000007", "শিউলি আক্তার", ("Dhaka", "Dhaka", 0), 2, "যাচাইয়ের জন্য তথ্য জমা দিয়েছি।", ["cleaning"], "pending"),
    ("01700000008", "পারভীন নাহার", ("Khulna", "Khulna", 0), 1, "আগের ছবি অস্পষ্ট ছিল।", ["household"], "rejected"),
    ("01700000009", "রুবিনা ইয়াসমিন", ("Dhaka", "Gazipur", 0), 9, "রান্না ও গৃহস্থালি কাজে অনেক বছরের অভিজ্ঞতা।", ["cooking", "household"], "approved"),
    ("01700000010", "আয়েশা সিদ্দিকা", ("Dhaka", "Narayanganj", 0), 5, "ঘর পরিষ্কার ও কাপড় ধোয়ার কাজ করি।", ["cleaning"], "approved"),
    ("01700000011", "তাহমিনা আক্তার", ("Chattogram", "Chattogram", 1), 6, "বাচ্চাদের দেখাশোনায় দক্ষ, প্রাথমিক চিকিৎসার প্রশিক্ষণ আছে।", ["babycare"], "approved"),
    ("01700000012", "কহিনূর বেগম", ("Chattogram", "Cox's Bazar", 0), 10, "বড় পরিবারের রান্না ও সংসারের সব কাজ পারি।", ["cooking", "household", "cleaning"], "approved"),
    ("01700000013", "শাহানা পারভীন", ("Sylhet", "Sylhet", 1), 4, "পরিষ্কার-পরিচ্ছন্নতা আমার বিশেষত্ব।", ["cleaning", "cooking"], "approved"),
    ("01700000014", "লাইলী বেগম", ("Rajshahi", "Bogura", 0), 7, "শিশু ও বয়স্কদের যত্ন নিতে পারি।", ["babycare", "household"], "approved"),
    ("01700000015", "মাহমুদা খানম", ("Khulna", "Khulna", 1), 3, "রান্না ও গৃহস্থালিতে সময়মতো কাজ করি।", ["cooking", "household"], "approved"),
    ("01700000016", "সুমি আক্তার", ("Mymensingh", "Mymensingh", 0), 2, "যাচাইয়ের জন্য কাগজ জমা দিয়েছি।", ["babycare"], "pending"),
    ("01700000017", "রেহানা পারভীন", ("Barishal", "Barishal", 0), 5, "ঘর পরিষ্কার ও রান্না, দুটোই করি।", ["cleaning", "cooking"], "approved"),
    ("01700000018", "নুরজাহান বেগম", ("Rangpur", "Rangpur", 0), 1, "নিবন্ধন এখনও অসম্পূর্ণ।", ["household"], "incomplete"),
]
CUSTOMERS = [
    ("01800000001", "নুসরাত জাহান", ("Dhaka", "Dhaka", 0)), ("01800000002", "তানভীর আহমেদ", ("Dhaka", "Dhaka", 1)),
    ("01800000003", "সাবিনা ইয়াসমিন", ("Chattogram", "Chattogram", 0)), ("01800000004", "আরিফুল ইসলাম", ("Sylhet", "Sylhet", 0)),
    ("01800000005", "মেহেদী হাসান", ("Dhaka", "Dhaka", 2)), ("01800000006", "ফারহানা রহমান", ("Dhaka", "Gazipur", 0)),
    ("01800000007", "কামরুল হাসান", ("Rajshahi", "Rajshahi", 0)), ("01800000008", "শাম্মী আক্তার", ("Khulna", "Khulna", 0)),
    ("01800000009", "রাশেদুল করিম", ("Dhaka", "Narayanganj", 0)), ("01800000010", "তাসনিমা হক", ("Chattogram", "Chattogram", 1)),
    ("01800000011", "জাহিদ হোসেন", ("Sylhet", "Sylhet", 1)), ("01800000012", "মৌসুমী দাস", ("Barishal", "Barishal", 0)),
    ("01800000013", "ইমরান খান", ("Rangpur", "Rangpur", 0)), ("01800000014", "লায়লা পারভীন", ("Mymensingh", "Mymensingh", 0)),
    ("01800000015", "সোহেল রানা", ("Rajshahi", "Bogura", 0)), ("01800000016", "নাজমা আক্তার", ("Chattogram", "Cox's Bazar", 0)),
]
BASE = {"cleaning": (140, 850, 13000), "cooking": (190, 1050, 15500), "household": (115, 720, 11000), "babycare": (180, 1000, 15000)}
REVIEWS = [(5, "খুব ভালো কাজ করেছেন, সময়মতো এসেছেন। আবার নেব।"), (5, "অসাধারণ রান্না, পরিচ্ছন্ন ও ভদ্র।"), (4, "কাজ ভালো ছিল, একটু দেরিতে এসেছিলেন।"),
           (5, "বাচ্চার সাথে খুব যত্নশীল। ধন্যবাদ।"), (4, "পরিষ্কার ও গোছানো কাজ।"), (3, "মোটামুটি, আরও ভালো হতে পারত।"),
           (5, "বিশ্বস্ত ও পরিশ্রমী। সবাইকে সুপারিশ করব।"), (4, "রান্নার স্বাদ খুব ভালো ছিল।"), (5, "বাসা ঝকঝকে করে দিয়েছেন।"),
           (4, "ভদ্র ব্যবহার, কাজে মনোযোগী।"), (5, "শিশু তার কাছে খুব স্বচ্ছন্দ ছিল।"), (4, "সময় মেনে কাজ শেষ করেছেন।")]
COMPLAINTS = [("কর্মী দেরিতে এসেছেন", "সকাল ১০টার বদলে ১১:৩০-এ এসেছেন।", "open"), ("পেমেন্ট নিয়ে সমস্যা", "টাকা কেটেছে কিন্তু বুকিংয়ে দেখাচ্ছে না।", "open"),
              ("কাজের মান নিয়ে অভিযোগ", "রান্না প্রত্যাশা মতো হয়নি।", "resolved"), ("অ্যাপে ভুল ঠিকানা", "আমার ঠিকানা ভুল দেখাচ্ছে।", "open"),
              ("গ্রাহক কাজ বাতিল করেছেন", "শেষ মুহূর্তে বাতিল, আগে জানাননি।", "resolved")]


# ---------- helpers ----------
def _place(div, dis, i):
    d = Location.query.filter_by(kind="division", name_en=div).first()
    s = Location.query.filter_by(kind="district", name_en=dis, parent_id=d.id).first()
    ups = Location.query.filter_by(kind="upazila", parent_id=s.id).order_by(Location.id).all()
    return d, s, ups[i % len(ups)]


def avatar(rel, color, label=""):
    full = os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im = Image.new("RGB", (400, 400), color)
    dr = ImageDraw.Draw(im)
    dr.ellipse((130, 70, 270, 210), fill=(255, 255, 255))
    dr.ellipse((60, 230, 340, 520), fill=(255, 255, 255))
    if label:
        dr.text((12, 12), label, fill=(255, 255, 255))
    im.save(full, "JPEG", quality=85)


def fake_nid(rel, side, name):
    full = os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im = Image.new("RGB", (640, 400), (236, 244, 238))
    dr = ImageDraw.Draw(im)
    dr.rectangle((10, 10, 630, 390), outline=(0, 96, 55), width=4)
    dr.text((30, 30), f"SAMPLE NID - {side.upper()} (DEMO, NOT A REAL DOCUMENT)", fill=(0, 96, 55))
    dr.text((30, 80), "Name: (demo worker)", fill=(20, 28, 45))
    dr.text((30, 120), "NID: 1234567890 (fake)", fill=(20, 28, 45))
    im.save(full, "JPEG", quality=85)


def _txn():
    return "NB" + "".join(random.choice("0123456789ABCDEF") for _ in range(10))


def purge_demo():
    """Delete ONLY demo users and everything that hangs off them. Real users, admins and reference data stay."""
    uids = [u.id for u in User.query.filter_by(is_demo=True).all()]
    if not uids:
        return 0
    wids = [w.id for w in WorkerProfile.query.filter(WorkerProfile.user_id.in_(uids)).all()]
    bids = [b.id for b in Booking.query.filter((Booking.customer_id.in_(uids)) | (Booking.worker_id.in_(wids))).all()]
    q = lambda m: m.query
    if bids:
        q(Review).filter(Review.booking_id.in_(bids)).delete(synchronize_session=False)
        q(Transaction).filter(Transaction.booking_id.in_(bids)).delete(synchronize_session=False)
        q(Payment).filter(Payment.booking_id.in_(bids)).delete(synchronize_session=False)
        Complaint.query.filter(Complaint.booking_id.in_(bids)).delete(synchronize_session=False)
        q(Booking).filter(Booking.id.in_(bids)).delete(synchronize_session=False)
    Transaction.query.filter(Transaction.user_id.in_(uids)).delete(synchronize_session=False)
    Complaint.query.filter(Complaint.user_id.in_(uids)).delete(synchronize_session=False)
    Notification.query.filter(Notification.user_id.in_(uids)).delete(synchronize_session=False)
    if wids:
        for m in (EmergencyReport, WorkerDocument, VerificationRecord, Availability, ServiceRate):
            m.query.filter(m.worker_id.in_(wids)).delete(synchronize_session=False)
        WorkerProfile.query.filter(WorkerProfile.id.in_(wids)).delete(synchronize_session=False)
    CustomerProfile.query.filter(CustomerProfile.user_id.in_(uids)).delete(synchronize_session=False)
    User.query.filter(User.id.in_(uids)).delete(synchronize_session=False)
    db.session.commit()
    return len(uids)


def seed_full_demo():
    """Needs an app context. Returns True if data was added, False if demo data already exists."""
    if User.query.filter_by(is_demo=True).first():
        return False
    random.seed(11)
    cats = {c.slug: c for c in ServiceCategory.query.all()}
    durs = {d.code: d for d in BookingDuration.query.all()}
    wp, cu = {}, {}

    for n, (ph, name, loc, yrs, bio, services, status) in enumerate(WORKERS):
        d, s, u = _place(*loc)
        usr = User(phone=ph, pin_hash=hash_pin(PIN), name=name + TAG, role="worker", is_demo=True)
        db.session.add(usr); db.session.flush()
        w = WorkerProfile(user_id=usr.id, division_id=d.id, district_id=s.id, upazila_id=u.id, area=u.name_bn + " সদর",
                          address=f"{u.name_bn}, {s.name_bn}", experience_years=yrs, bio=bio,
                          reg_step=3 if status == "incomplete" else 6, verification_status=status)
        if status != "incomplete":
            w.nid_encrypted = encrypt_text("1234567890")
        db.session.add(w); db.session.flush()
        for cslug in services:
            f = random.uniform(0.9, 1.2)
            for code, price in zip(("hourly", "daily", "monthly"), BASE[cslug]):
                db.session.add(ServiceRate(worker_id=w.id, category_id=cats[cslug].id, duration_id=durs[code].id, rate=int(round(price * f, -1))))
        for wd in range(7 if status == "approved" else 5):
            db.session.add(Availability(worker_id=w.id, weekday=wd, start_hour=8, end_hour=20))
        col = COLORS[n % len(COLORS)]
        rel = f"worker_{w.id}/photo_demo.jpg"; avatar(rel, col)
        db.session.add(WorkerDocument(worker_id=w.id, kind="photo", path=rel))
        if status != "incomplete":
            rel = f"worker_{w.id}/face_demo.jpg"; avatar(rel, col, "SELFIE")
            db.session.add(WorkerDocument(worker_id=w.id, kind="face", path=rel))
            for side in ("front", "back"):
                rel = f"worker_{w.id}/nid_{side}_demo.jpg"; fake_nid(rel, side, name)
                db.session.add(WorkerDocument(worker_id=w.id, kind=f"nid_{side}", path=rel))
            db.session.add(VerificationRecord(worker_id=w.id, status="submitted"))
        if status == "approved":
            db.session.add(VerificationRecord(worker_id=w.id, status="approved", note="ডেমো অনুমোদন"))
        if status == "rejected":
            db.session.add(VerificationRecord(worker_id=w.id, status="rejected", note="NID ছবি অস্পষ্ট, আবার জমা দিন"))
        wp[ph] = (w, services)

    for ph, name, loc in CUSTOMERS:
        d, s, u = _place(*loc)
        usr = User(phone=ph, pin_hash=hash_pin(PIN), name=name + TAG, role="customer", is_demo=True)
        db.session.add(usr); db.session.flush()
        area, addr = u.name_bn + " বাজার", f"বাড়ি {random.randint(2, 60)}, রোড {random.randint(1, 12)}, {u.name_bn}"
        db.session.add(CustomerProfile(user_id=usr.id, division_id=d.id, district_id=s.id, upazila_id=u.id, area=area, address=addr))
        cu[ph] = (usr, d, s, u, area, addr)
    db.session.flush()

    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    slot = {}  # per worker: next free day offsets, so accepted/finished jobs never overlap

    def when(wph, future):
        k = slot.get((wph, future), 0); slot[(wph, future)] = k + 1
        return now.replace(hour=random.choice([8, 9, 10, 14, 15])) + timedelta(days=(2 + 3 * k) if future else -(3 + 4 * k))

    busy = {}  # worker phone -> [(start, end)] of committed jobs: the demo never double-books anyone

    def clash(wph, a, b):
        return any(a < be and bs < b for bs, be in busy.get(wph, []))

    def booking(cph, wph, cat, dur, qty, start, status, paid=False, review=None):
        usr, d, s, u, area, addr = cu[cph]
        w, _ = wp[wph]
        r = ServiceRate.query.filter_by(worker_id=w.id, category_id=cats[cat].id, duration_id=durs[dur].id).first()
        span = timedelta(hours=qty) if dur == "hourly" else timedelta(days=qty if dur == "daily" else 30 * qty)
        end = start + span
        if status in ("accepted", "in_progress", "completed"):
            if status == "in_progress":
                if clash(wph, start, end):
                    return None
            else:
                step = timedelta(days=max(1, span.days + 1)) * (-1 if status == "completed" else 1)
                for _ in range(40):
                    if not clash(wph, start, end):
                        break
                    start, end = start + step, end + step
            busy.setdefault(wph, []).append((start, end))
        b = Booking(customer_id=usr.id, worker_id=w.id, category_id=cats[cat].id, duration_id=durs[dur].id, quantity=qty, rate=r.rate,
                    amount=r.rate * qty, start_at=start, end_at=end, division_id=d.id, district_id=s.id, upazila_id=u.id, area=area,
                    address=addr, notes="ডেমো বুকিং", status=status, created_at=start - timedelta(days=2))
        db.session.add(b); db.session.flush()
        if paid:
            method = random.choice(["bkash", "nagad"])
            p = Payment(booking_id=b.id, method=method, amount=b.amount, status="success", is_sandbox=True, provider_ref="SBX" + _txn())
            db.session.add(p); db.session.flush()
            db.session.add(Transaction(txn_id=_txn(), user_id=usr.id, booking_id=b.id, payment_id=p.id, direction="debit", amount=b.amount, method=method, created_at=start))
            db.session.add(Transaction(txn_id=_txn(), user_id=w.user_id, booking_id=b.id, payment_id=p.id, direction="credit", amount=b.amount, method=method, created_at=start))
        if review:
            db.session.add(Review(booking_id=b.id, customer_id=usr.id, worker_id=w.id, rating=review[0], text=review[1], created_at=start + timedelta(days=1)))
        return b

    def pick(wph):
        w, services = wp[wph]
        cat = random.choice(services)
        dur = random.choice(["hourly", "hourly", "daily", "monthly"])
        qty = {"hourly": random.randint(2, 5), "daily": random.randint(1, 3), "monthly": 1}[dur]
        return cat, dur, qty

    approved = [ph for ph, *_r in WORKERS if wp[ph][0].verification_status == "approved"]
    custs = list(cu)
    # --- showcase accounts: worker 01700000001 and customer 01800000001 have a little of everything ---
    R = REVIEWS
    booking("01800000001", "01700000001", "cleaning", "hourly", 3, when("01700000001", False), "completed", True, R[0])
    booking("01800000002", "01700000001", "cleaning", "daily", 1, when("01700000001", False), "completed", True, R[4])
    booking("01800000005", "01700000001", "household", "hourly", 2, when("01700000001", False), "completed", True, R[8])
    booking("01800000009", "01700000001", "cleaning", "hourly", 2, when("01700000001", False), "completed", False)   # awaiting payment
    booking("01800000001", "01700000001", "household", "hourly", 2, now - timedelta(hours=1), "in_progress", True)
    booking("01800000006", "01700000001", "cleaning", "hourly", 3, when("01700000001", True), "accepted")
    booking("01800000001", "01700000001", "cleaning", "daily", 1, when("01700000001", True), "pending")
    booking("01800000002", "01700000001", "household", "hourly", 4, when("01700000001", True), "pending")
    booking("01800000001", "01700000002", "cooking", "hourly", 2, when("01700000002", False), "completed", True, R[1])
    booking("01800000001", "01700000004", "cooking", "hourly", 3, when("01700000004", False), "completed", True)   # paid, no review yet -> review form
    booking("01800000001", "01700000003", "babycare", "daily", 2, when("01700000003", False), "completed", True, R[3])
    booking("01800000001", "01700000009", "cooking", "hourly", 3, when("01700000009", True), "accepted")
    booking("01800000001", "01700000011", "babycare", "hourly", 3, when("01700000011", True), "pending")
    booking("01800000001", "01700000012", "household", "hourly", 2, when("01700000012", True), "rejected")
    # --- spread across everyone else ---
    statuses = ["completed"] * 14 + ["accepted"] * 4 + ["pending"] * 6 + ["rejected"] * 2 + ["cancelled"] * 3 + ["in_progress"] * 2
    random.shuffle(statuses)
    for st in statuses:
        wph, cph = random.choice(approved), random.choice(custs[1:])
        cat, dur, qty = pick(wph)
        future = st in ("accepted", "pending", "rejected", "cancelled")
        if st == "in_progress":
            start = now - timedelta(hours=1)
            if slot.get((wph, "ip")):
                continue
            slot[(wph, "ip")] = 1
            dur, qty = "hourly", 3
            booking(cph, wph, cat, dur, qty, start, st, paid=random.random() < .5)
            continue
        paid = st == "completed" and random.random() < .85
        booking(cph, wph, cat, dur, qty, when(wph, future), st, paid, random.choice(R) if paid and random.random() < .8 else None)

    # complaints, SOS, notifications
    cust_users = [cu[p][0] for p in custs]
    for i, (sub, body, st) in enumerate(COMPLAINTS):
        owner = cust_users[i] if i % 2 == 0 else wp[approved[i]][0].user
        db.session.add(Complaint(user_id=owner.id, subject=sub, body=body + " (ডেমো অভিযোগ)", status=st))
    db.session.add(EmergencyReport(worker_id=wp["01700000003"][0].id, gps_lat=23.7104, gps_lng=90.4074, note="ডেমো জরুরি অনুরোধ — পরীক্ষা", status="open", is_test=True))
    db.session.add(EmergencyReport(worker_id=wp["01700000012"][0].id, gps_lat=21.4272, gps_lng=92.0058, note="ডেমো, দেখা হচ্ছে", status="handling", is_test=True))
    db.session.add(EmergencyReport(worker_id=wp["01700000004"][0].id, note="ডেমো, আগের পরীক্ষা", status="resolved", is_test=True))
    db.session.add(EmergencyReport(worker_id=wp["01700000001"][0].id, gps_lat=23.8759, gps_lng=90.3795, note="ডেমো জরুরি অনুরোধ", status="open", is_test=True))
    for ph in ("01700000001", "01700000002", "01700000009"):
        db.session.add(Notification(user_id=wp[ph][0].user_id, text_bn="নতুন কাজের অনুরোধ এসেছে।", text_en="You have a new booking request.", link="/worker/jobs"))
    db.session.add(Notification(user_id=cu["01800000001"][0].id, text_bn="আপনার বুকিং গৃহীত হয়েছে।", text_en="Your booking was accepted.", link="/customer/bookings"))
    db.session.add(Notification(user_id=cu["01800000001"][0].id, text_bn="কাজ সম্পন্ন হয়েছে। অনুগ্রহ করে রিভিউ দিন।", text_en="Work completed. Please leave a review.", link="/customer/bookings"))
    db.session.commit()
    ensure_admin("01711111111", PIN, "Demo Admin")
    return True


def ensure_demo_images():
    """Free hosts wipe the disk on restart: redraw any demo image that is missing."""
    root = current_app.config["PRIVATE_UPLOAD_DIR"]
    docs = (WorkerDocument.query.join(WorkerProfile, WorkerProfile.id == WorkerDocument.worker_id)
            .join(User, User.id == WorkerProfile.user_id).filter(User.is_demo.is_(True)).all())
    for d in docs:
        if os.path.exists(os.path.join(root, d.path)):
            continue
        if d.kind.startswith("nid"):
            fake_nid(d.path, d.kind.split("_")[1], "")
        else:
            avatar(d.path, COLORS[d.worker_id % len(COLORS)], "SELFIE" if d.kind == "face" else "")
