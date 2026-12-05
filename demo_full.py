"""Fill Nirbhor with a realistic, clearly-labelled DEMO dataset so you can show every screen.

Run from the project folder (venv active):
    python demo_full.py            # add demo data (safe: skips if demo data already exists)
    python demo_full.py --reset    # WIPE the whole database first, then add demo data

Every demo user has is_demo=True, a [ডেমো] name tag and PIN 1234. Never run this on a real site.
"""
import io
import os
import random
import sys
from datetime import datetime, timedelta

from PIL import Image, ImageDraw

from app import create_app
from app.extensions import db
from app.models import (Availability, Booking, BookingDuration, Complaint, CustomerProfile, EmergencyReport, Location,
                        Notification, Payment, Review, ServiceCategory, ServiceRate, Transaction, User,
                        VerificationRecord, WorkerDocument, WorkerProfile)
from app.security import encrypt_text, hash_pin
from app.services.seed import ensure_admin, seed_reference

app = create_app()
random.seed(7)
PIN = "1234"
TAG = " [ডেমো]"


def find(kind, name_en, parent=None):
    q = Location.query.filter_by(kind=kind, name_en=name_en)
    if parent:
        q = q.filter_by(parent_id=parent.id)
    return q.first()


def place(div, dis, upa):
    d = find("division", div)
    s = find("district", dis, d)
    u = find("upazila", upa, s)
    assert d and s and u, (div, dis, upa)
    return d, s, u


def avatar(rel, color, label=""):
    full = os.path.join(app.config["PRIVATE_UPLOAD_DIR"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im = Image.new("RGB", (400, 400), color)
    dr = ImageDraw.Draw(im)
    dr.ellipse((130, 70, 270, 210), fill=(255, 255, 255))
    dr.ellipse((60, 230, 340, 520), fill=(255, 255, 255))
    if label:
        dr.text((12, 12), label, fill=(255, 255, 255))
    im.save(full, "JPEG", quality=85)


def fake_nid(rel, side, name):
    full = os.path.join(app.config["PRIVATE_UPLOAD_DIR"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im = Image.new("RGB", (640, 400), (236, 244, 238))
    dr = ImageDraw.Draw(im)
    dr.rectangle((10, 10, 630, 390), outline=(0, 96, 55), width=4)
    dr.text((30, 30), f"SAMPLE NID - {side.upper()} (DEMO, NOT A REAL DOCUMENT)", fill=(0, 96, 55))
    dr.text((30, 80), f"Name: {name}", fill=(20, 28, 45))
    dr.text((30, 120), "NID: 1234567890 (fake)", fill=(20, 28, 45))
    im.save(full, "JPEG", quality=85)


WORKERS = [
    # phone, name, (division, district, upazila), area, years, bio, {category: (hourly, daily, monthly)}, status, photo colour
    ("01700000001", "রহিমা বেগম", ("Dhaka", "Dhaka", "Savar"), "আশুলিয়া", 6, "ঘর পরিষ্কারে ৬ বছরের অভিজ্ঞতা। সময়মতো আসি, কাজ পরিপাটি করি।", {"cleaning": (150, 900, 14000), "household": (130, 800, 12500)}, "approved", (0, 96, 55)),
    ("01700000002", "সালমা খাতুন", ("Dhaka", "Dhaka", "Dhamrai"), "ধামরাই সদর", 8, "বাঙালি ও দেশি সব ধরনের রান্না পারি। পরিচ্ছন্নতা মেনে কাজ করি।", {"cooking": (200, 1100, 16000)}, "approved", (27, 111, 165)),
    ("01700000003", "ফাতেমা আক্তার", ("Dhaka", "Dhaka", "Keraniganj"), "কেরানীগঞ্জ", 5, "শিশুদের যত্নে অভিজ্ঞ। ধৈর্য ও ভালোবাসা নিয়ে কাজ করি।", {"babycare": (180, 1000, 15000), "household": (120, 750, 11500)}, "approved", (180, 83, 9)),
    ("01700000004", "নাসরিন সুলতানা", ("Chattogram", "Chattogram", "Patiya"), "পটিয়া সদর", 4, "চট্টগ্রামে রান্না ও গৃহস্থালির কাজ করি।", {"cooking": (170, 950, 14500), "cleaning": (140, 850, 13000)}, "approved", (21, 128, 61)),
    ("01700000005", "জান্নাতুল ফেরদৌস", ("Sylhet", "Sylhet", "Sylhet Sadar"), "জিন্দাবাজার", 7, "শিশু যত্ন ও ঘর পরিষ্কার দুটোই করি।", {"babycare": (190, 1050, 15500), "cleaning": (150, 880, 13500)}, "approved", (123, 31, 162)),
    ("01700000006", "মরিয়ম বিবি", ("Rajshahi", "Rajshahi", "Paba"), "পবা", 3, "নতুন কর্মী, পরিশ্রমী ও বিশ্বস্ত।", {"household": (110, 700, 10500), "cleaning": (120, 720, 11000)}, "approved", (68, 90, 100)),
    ("01700000007", "শিউলি আক্তার", ("Dhaka", "Dhaka", "Savar"), "সাভার বাজার", 2, "যাচাইয়ের জন্য তথ্য জমা দিয়েছি।", {"cleaning": (130, 780, 12000)}, "pending", (150, 100, 40)),
    ("01700000008", "পারভীন নাহার", ("Khulna", "Khulna", "Rupsa"), "রূপসা", 1, "এখনও সম্পূর্ণ তথ্য দেওয়া হয়নি।", {"household": (100, 650, 10000)}, "rejected", (90, 90, 90)),
]
CUSTOMERS = [
    ("01700000009", "নুসরাত জাহান", ("Dhaka", "Dhaka", "Savar"), "আশুলিয়া", "বাড়ি ১২, রোড ৩, আশুলিয়া বাজার"),
    ("01700000010", "তানভীর আহমেদ", ("Dhaka", "Dhaka", "Dhamrai"), "ধামরাই", "হাউজ ৪৫, ব্লক সি, ধামরাই সদর"),
    ("01700000011", "সাবিনা ইয়াসমিন", ("Chattogram", "Chattogram", "Patiya"), "পটিয়া", "ফ্ল্যাট ৩বি, জিইসি মোড়"),
    ("01700000012", "আরিফুল ইসলাম", ("Sylhet", "Sylhet", "Sylhet Sadar"), "জিন্দাবাজার", "বাসা ৮, জিন্দাবাজার রোড"),
]
REVIEWS = [(5, "খুব ভালো কাজ করেছেন, সময়মতো এসেছেন। আবার নেব।"), (5, "অসাধারণ রান্না, পরিচ্ছন্ন ও ভদ্র।"), (4, "কাজ ভালো ছিল, একটু দেরিতে এসেছিলেন।"),
           (5, "বাচ্চার সাথে খুব যত্নশীল। ধন্যবাদ।"), (4, "পরিষ্কার ও গোছানো কাজ।"), (3, "মোটামুটি, আরও ভালো হতে পারত।")]


def txn(prefix="NB"):
    return prefix + "".join(random.choice("0123456789ABCDEF") for _ in range(10))


def main():
    if "--reset" in sys.argv:
        if app.config["ENV"] == "production":
            sys.exit("Refusing to wipe a production database.")
        if input("This DELETES ALL DATA (including your admin). Type YES to continue: ") != "YES":
            sys.exit("Cancelled.")
        with app.app_context():
            db.drop_all(); db.create_all(); seed_reference()
    with app.app_context():
        if User.query.filter_by(is_demo=True).first():
            sys.exit("Demo data already exists. Use:  python demo_full.py --reset  to rebuild it.")
        cats = {c.slug: c for c in ServiceCategory.query.all()}
        durs = {d.code: d for d in BookingDuration.query.all()}
        wp = {}
        for ph, name, loc, area, yrs, bio, rates, status, col in WORKERS:
            d, s, u = place(*loc)
            usr = User(phone=ph, pin_hash=hash_pin(PIN), name=name + TAG, role="worker", is_demo=True)
            db.session.add(usr); db.session.flush()
            w = WorkerProfile(user_id=usr.id, division_id=d.id, district_id=s.id, upazila_id=u.id, area=area,
                              address=f"{area}, {u.name_bn}", experience_years=yrs, bio=bio, reg_step=6,
                              nid_encrypted=encrypt_text("1234567890"), verification_status=status)
            db.session.add(w); db.session.flush()
            for cslug, prices in rates.items():
                for code, price in zip(("hourly", "daily", "monthly"), prices):
                    db.session.add(ServiceRate(worker_id=w.id, category_id=cats[cslug].id, duration_id=durs[code].id, rate=price))
            for wd in range(7 if status == "approved" else 5):
                db.session.add(Availability(worker_id=w.id, weekday=wd, start_hour=8, end_hour=20))
            rel = f"worker_{w.id}/photo_demo.jpg"; avatar(rel, col)
            db.session.add(WorkerDocument(worker_id=w.id, kind="photo", path=rel))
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
            wp[ph] = w
        cu = {}
        for ph, name, loc, area, addr in CUSTOMERS:
            d, s, u = place(*loc)
            usr = User(phone=ph, pin_hash=hash_pin(PIN), name=name + TAG, role="customer", is_demo=True)
            db.session.add(usr); db.session.flush()
            db.session.add(CustomerProfile(user_id=usr.id, division_id=d.id, district_id=s.id, upazila_id=u.id, area=area, address=addr))
            cu[ph] = (usr, d, s, u, area, addr)
        db.session.flush()

        now = datetime.now()

        def booking(cph, wph, cat, dur, qty, start, status, paid=False, review=None):
            usr, d, s, u, area, addr = cu[cph]
            w = wp[wph]
            r = ServiceRate.query.filter_by(worker_id=w.id, category_id=cats[cat].id, duration_id=durs[dur].id).first()
            days = {"hourly": 0, "daily": qty, "monthly": 30 * qty}[dur]
            end = start + (timedelta(hours=qty) if dur == "hourly" else timedelta(days=days))
            b = Booking(customer_id=usr.id, worker_id=w.id, category_id=cats[cat].id, duration_id=durs[dur].id, quantity=qty,
                        rate=r.rate, amount=r.rate * qty, start_at=start, end_at=end, division_id=d.id, district_id=s.id,
                        upazila_id=u.id, area=area, address=addr, notes="ডেমো বুকিং", status=status, created_at=start - timedelta(days=2))
            db.session.add(b); db.session.flush()
            if paid:
                method = random.choice(["bkash", "nagad"])
                p = Payment(booking_id=b.id, method=method, amount=b.amount, status="success", is_sandbox=True, provider_ref=txn("SBX"))
                db.session.add(p); db.session.flush()
                db.session.add(Transaction(txn_id=txn(), user_id=usr.id, booking_id=b.id, payment_id=p.id, direction="debit", amount=b.amount, method=method, created_at=start))
                db.session.add(Transaction(txn_id=txn(), user_id=w.user_id, booking_id=b.id, payment_id=p.id, direction="credit", amount=b.amount, method=method, created_at=start))
            if review:
                db.session.add(Review(booking_id=b.id, customer_id=usr.id, worker_id=w.id, rating=review[0], text=review[1], created_at=start + timedelta(days=1)))
            return b

        H = lambda days, hour=10: (now + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
        # completed + paid + reviewed (history)
        booking("01700000009", "01700000001", "cleaning", "hourly", 3, H(-20), "completed", True, REVIEWS[0])
        booking("01700000009", "01700000001", "cleaning", "daily", 1, H(-12), "completed", True, REVIEWS[4])
        booking("01700000010", "01700000002", "cooking", "daily", 1, H(-15), "completed", True, REVIEWS[1])
        booking("01700000010", "01700000002", "cooking", "hourly", 4, H(-6), "completed", True, REVIEWS[2])
        booking("01700000009", "01700000003", "babycare", "daily", 2, H(-25, 9), "completed", True, REVIEWS[3])
        booking("01700000011", "01700000004", "cooking", "hourly", 3, H(-9), "completed", True, REVIEWS[1])
        booking("01700000012", "01700000005", "babycare", "monthly", 1, H(-40), "completed", True, REVIEWS[3])
        booking("01700000012", "01700000005", "cleaning", "hourly", 2, H(-4), "completed", True, REVIEWS[5])
        booking("01700000011", "01700000006", "household", "daily", 1, H(-3), "completed", False)   # completed, awaiting payment
        # live pipeline
        booking("01700000009", "01700000001", "household", "hourly", 2, now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1), "in_progress", True)
        booking("01700000010", "01700000003", "babycare", "hourly", 5, H(2, 14), "accepted")
        booking("01700000011", "01700000004", "cleaning", "daily", 1, H(3, 9), "accepted")
        booking("01700000009", "01700000002", "cooking", "hourly", 2, H(1, 17), "pending")
        booking("01700000010", "01700000001", "cleaning", "hourly", 3, H(2, 8), "pending")
        booking("01700000012", "01700000005", "babycare", "daily", 1, H(4, 9), "pending")
        booking("01700000009", "01700000003", "household", "hourly", 2, H(5, 11), "rejected")
        booking("01700000011", "01700000006", "cleaning", "hourly", 2, H(6, 15), "cancelled")

        # complaints, SOS, notifications
        db.session.add(Complaint(user_id=cu["01700000009"][0].id, subject="কর্মী দেরিতে এসেছেন", body="সকাল ১০টার বদলে ১১:৩০-এ এসেছেন। (ডেমো অভিযোগ)", status="open"))
        db.session.add(Complaint(user_id=wp["01700000002"].user_id, subject="পেমেন্ট দেরিতে পেয়েছি", body="(ডেমো অভিযোগ)", status="resolved"))
        db.session.add(EmergencyReport(worker_id=wp["01700000003"].id, gps_lat=23.7104, gps_lng=90.4074, note="ডেমো জরুরি অনুরোধ — পরীক্ষা", status="open", is_test=True))
        db.session.add(EmergencyReport(worker_id=wp["01700000001"].id, note="ডেমো, আগের পরীক্ষা", status="resolved", is_test=True))
        for ph in ("01700000001", "01700000002"):
            db.session.add(Notification(user_id=wp[ph].user_id, text_bn="নতুন কাজের অনুরোধ এসেছে।", text_en="You have a new booking request.", link="/worker/jobs"))
        db.session.add(Notification(user_id=cu["01700000009"][0].id, text_bn="আপনার বুকিং গৃহীত হয়েছে।", text_en="Your booking was accepted.", link="/customer/bookings"))
        db.session.commit()

        # an admin for the demo, only if none exists
        if not User.query.filter_by(role="admin").first():
            ensure_admin("01711111111", PIN, "Demo Admin")
            created_admin = True
        else:
            created_admin = False
    print("\nDemo data added. Every PIN is 1234.\n")
    print("ADMIN     01711111111  (only created if you had no admin yet)" if created_admin else "ADMIN     use the admin you created earlier")
    print("CUSTOMERS 01700000009 নুসরাত | 01700000010 তানভীর | 01700000011 সাবিনা | 01700000012 আরিফুল")
    print("WORKERS   01700000001 রহিমা (cleaning) | ...02 সালমা (cooking) | ...03 ফাতেমা (baby care) | ...04..06 more")
    print("          01700000007 = pending verification | 01700000008 = rejected")


if __name__ == "__main__":
    main()
