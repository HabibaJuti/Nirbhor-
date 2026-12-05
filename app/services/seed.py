"""Idempotent reference data + optional clearly-labelled demo records."""
import json
import os
from datetime import datetime

from flask import current_app

from ..extensions import db
from ..models import (Availability, BookingDuration, Location, ServiceCategory, ServiceRate, User,
                      WorkerProfile, CustomerProfile)
from ..security import hash_pin

CATEGORIES = [
    ("cleaning", "ঘর পরিষ্কার", "House Cleaning", "cleaning_services"),
    ("cooking", "রান্না", "Cooking", "skillet"),
    ("household", "গৃহস্থালি সহায়তা", "Household Assistance", "home_health"),
    ("babycare", "শিশু যত্ন", "Baby Care", "child_care"),
]
DURATIONS = [
    ("hourly", "ঘণ্টা ভিত্তিক", "Hourly", "ঘণ্টা", "hours"),
    ("daily", "দৈনিক / পূর্ণ দিন", "Daily / Full-day", "দিন", "days"),
    ("monthly", "মাসিক", "Monthly", "মাস", "months"),
]


def seed_reference():
    for slug, bn, en, icon in CATEGORIES:
        if not ServiceCategory.query.filter_by(slug=slug).first():
            db.session.add(ServiceCategory(slug=slug, name_bn=bn, name_en=en, icon=icon))
    for code, bn, en, ubn, uen in DURATIONS:
        if not BookingDuration.query.filter_by(code=code).first():
            db.session.add(BookingDuration(code=code, name_bn=bn, name_en=en, unit_bn=ubn, unit_en=uen))
    if Location.query.count() == 0:
        path = os.path.join(current_app.root_path, "..", "data", "bangladesh_locations.json")
        with open(path, encoding="utf8") as f:
            data = json.load(f)
        # keep the dataset ids so parent links are simple: offset per kind
        div_map, dis_map = {}, {}
        for d in data["divisions"]:
            loc = Location(kind="division", name_en=d["name_en"], name_bn=d["name_bn"])
            db.session.add(loc); db.session.flush(); div_map[d["id"]] = loc.id
        for d in data["districts"]:
            loc = Location(kind="district", parent_id=div_map[d["division_id"]], name_en=d["name_en"], name_bn=d["name_bn"])
            db.session.add(loc); db.session.flush(); dis_map[d["id"]] = loc.id
        for u in data["upazilas"]:
            db.session.add(Location(kind="upazila", parent_id=dis_map[u["district_id"]],
                                    name_en=u["name_en"], name_bn=u["name_bn"]))
    db.session.commit()


def ensure_admin(phone, pin, name="Admin"):
    from ..security import normalize_phone, valid_pin
    p = normalize_phone(phone)
    if not p or not valid_pin(pin):
        raise ValueError("Admin phone must be a BD mobile number and PIN 4 digits.")
    u = User.query.filter_by(phone=p).first()
    if u:
        return u, False
    u = User(phone=p, pin_hash=hash_pin(pin), name=name, role="admin", lang="bn")
    db.session.add(u)
    db.session.commit()
    return u, True


def seed_demo():
    """Demo records. Names carry a [ডেমো]/[DEMO] marker and users have is_demo=True."""
    if User.query.filter_by(is_demo=True).first():
        return 0
    dhaka = Location.query.filter_by(kind="district", name_en="Dhaka").first()
    div = db.session.get(Location, dhaka.parent_id)
    upazilas = Location.query.filter_by(kind="upazila", parent_id=dhaka.id).limit(3).all()
    cats = {c.slug: c for c in ServiceCategory.query.all()}
    durs = {d.code: d for d in BookingDuration.query.all()}
    people = [("01700000001", "রহিমা বেগম [ডেমো]", "cleaning", (150, 900, 14000)),
              ("01700000002", "সালমা খাতুন [ডেমো]", "cooking", (200, 1100, 16000)),
              ("01700000003", "ফাতেমা আক্তার [ডেমো]", "babycare", (180, 1000, 15000))]
    for i, (ph, nm, cat, rates) in enumerate(people):
        u = User(phone=ph, pin_hash=hash_pin("1234"), name=nm, role="worker", is_demo=True)
        db.session.add(u); db.session.flush()
        w = WorkerProfile(user_id=u.id, division_id=div.id, district_id=dhaka.id,
                          upazila_id=upazilas[i % len(upazilas)].id, area="ডেমো এলাকা", address="ডেমো ঠিকানা",
                          experience_years=3 + i, bio="এটি একটি ডেমো প্রোফাইল।", reg_step=6,
                          verification_status="approved")
        db.session.add(w); db.session.flush()
        for d, r in zip(("hourly", "daily", "monthly"), rates):
            db.session.add(ServiceRate(worker_id=w.id, category_id=cats[cat].id, duration_id=durs[d].id, rate=r))
        for wd in range(7):
            db.session.add(Availability(worker_id=w.id, weekday=wd))
    c = User(phone="01700000009", pin_hash=hash_pin("1234"), name="নুসরাত জাহান [ডেমো]", role="customer", is_demo=True)
    db.session.add(c); db.session.flush()
    db.session.add(CustomerProfile(user_id=c.id, division_id=div.id, district_id=dhaka.id,
                                   upazila_id=upazilas[0].id, area="ডেমো এলাকা", address="ডেমো ঠিকানা"))
    db.session.commit()
    return len(people) + 1
