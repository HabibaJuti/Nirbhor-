import io
from datetime import datetime, timedelta

from app.extensions import db
from app.models import (Booking, EmergencyReport, Location, Notification, Payment, Review, Transaction, User, WorkerDocument, WorkerProfile)
from conftest import login, make_approved_worker, make_user, png


# ---------- reference data ----------
def test_all_bangladesh_locations_loaded(client):
    assert Location.query.filter_by(kind="division").count() == 8
    assert Location.query.filter_by(kind="district").count() == 64
    assert Location.query.filter_by(kind="upazila").count() == 495
    dhaka_div = client.get("/api/locations/divisions").json
    div_id = next(d["id"] for d in dhaka_div if d["name_en"] == "Dhaka")
    districts = client.get(f"/api/locations/districts?division_id={div_id}").json
    assert any(d["name_bn"] == "ঢাকা" for d in districts) and len(districts) == 13  # filtered by division
    dis_id = next(d["id"] for d in districts if d["name_en"] == "Dhaka")
    assert any(u["name_bn"] == "সাভার" for u in client.get(f"/api/locations/upazilas?district_id={dis_id}").json)


def test_default_language_is_bengali_and_switchable(client):
    assert "নির্ভর" in client.get("/").get_data(as_text=True)
    client.get("/lang/en")
    html = client.get("/").get_data(as_text=True)
    assert "Nirbhor" in html and "গৃহসাথী" not in html and "GrihoSathi" not in html


# ---------- auth ----------
def test_register_login_logout_and_pin_hashing(client, app):
    make_user(client, "01733333333", "9021", "করিম", "customer")
    u = User.query.filter_by(phone="01733333333").first()
    assert u.pin_hash != "9021" and u.pin_hash.startswith(("scrypt", "pbkdf2"))
    client.get("/logout")
    assert client.get("/customer").status_code == 302
    assert login(client, "০১৭৩৩৩৩৩৩৩৩", "৯০২১").status_code == 302  # Bengali digits accepted


def test_failed_login_lockout(client):
    make_user(client, "01744444444", "9021", "লাল", "customer")
    client.get("/logout")
    for _ in range(3):
        assert login(client, "01744444444", "0000").status_code == 401
    assert login(client, "01744444444", "9021").status_code == 423  # locked even with the right PIN


def test_bad_inputs_rejected(client):
    assert client.post("/register", data={"phone": "123", "pin": "1234", "pin2": "1234"}).status_code == 400
    assert client.post("/register", data={"phone": "01755555555", "pin": "12", "pin2": "12"}).status_code == 400
    assert client.post("/register", data={"phone": "01755555555", "pin": "1234", "pin2": "9999"}).status_code == 400


def test_pin_reset_flow(client):
    make_user(client, "01766666666", "9021", "নুর", "customer")
    client.get("/logout")
    r = client.post("/reset-pin", data={"stage": "request", "phone": "01766666666"})
    import re
    code = re.search(r'font-mono">(\d{6})<', r.get_data(as_text=True)).group(1)
    assert client.post("/reset-pin", data={"stage": "confirm", "phone": "01766666666", "code": "000000", "pin": "5555"}).status_code == 400
    assert client.post("/reset-pin", data={"stage": "confirm", "phone": "01766666666", "code": code, "pin": "5555"}).status_code == 302
    assert login(client, "01766666666", "5555").status_code == 302


def test_open_redirect_blocked(client):
    make_user(client, "01788888888", "9021", "x", "customer")
    client.get("/logout")
    r = client.post("/login?next=//evil.com", data={"phone": "01788888888", "pin": "9021"})
    assert "evil.com" not in r.headers["Location"]


# ---------- role-based access ----------
def test_rbac(client, app):
    make_user(client, "01777777777", "9021", "গ্রাহক", "customer")
    for url in ("/admin", "/admin/workers", "/worker", "/worker/jobs", "/admin/audit"):
        assert client.get(url).status_code == 403
    client.get("/logout")
    for url in ("/admin", "/customer", "/worker/sos"):
        assert client.get(url).status_code == 302  # anonymous -> login


# ---------- worker registration + private documents ----------
def test_worker_registration_verification_and_private_docs(app, client):
    admin = app.test_client()
    wid, cat, h, d = make_approved_worker(app, client, admin)
    w = db.session.get(WorkerProfile, wid)
    assert w.verification_status == "approved"
    assert w.nid_encrypted and "1234567890123" not in w.nid_encrypted  # encrypted at rest
    nid_doc = next(x for x in w.documents if x.kind == "nid_front")
    assert admin.get(f"/admin/documents/{nid_doc.id}").status_code == 200          # admin may view
    assert client.get(f"/admin/documents/{nid_doc.id}").status_code == 200          # owner may view
    other = app.test_client(); make_user(other, "01799999999", "9021", "অন্য", "customer")
    assert other.get(f"/admin/documents/{nid_doc.id}").status_code == 403          # others never
    assert other.get(f"/static/../instance/private_uploads/{nid_doc.path}").status_code in (404, 400)
    anon = app.test_client()
    assert anon.get(f"/admin/documents/{nid_doc.id}").status_code == 302
    assert Notification.query.filter_by(user_id=w.user_id).count() >= 1


def test_registration_validation_and_resume(app, client):
    make_user(client, "01722222222", "2468", "রহিমা", "worker")
    div_id = Location.query.filter_by(kind="division").first().id
    other_district = Location.query.filter_by(kind="district").filter(Location.parent_id != div_id).first()
    ups = Location.query.filter_by(kind="upazila", parent_id=other_district.id).first()
    bad = client.post("/worker/register?step=1", data={"step": "1", "division_id": div_id, "district_id": other_district.id,
                      "upazila_id": ups.id, "area": "x", "address": "বাড়ি ১২"})
    assert bad.status_code == 400  # inconsistent division/district rejected server side
    assert client.post("/worker/register?step=2", data={"step": "2", "nid": "123"}).status_code == 400
    evil = client.post("/worker/register?step=2", data={"step": "2", "nid": "1234567890", "nid_front": (io.BytesIO(b"<?php evil"), "a.php"),
                       "nid_back": (png(), "b.png")}, content_type="multipart/form-data")
    assert evil.status_code == 400
    fake = client.post("/worker/register?step=2", data={"step": "2", "nid": "1234567890", "nid_front": (io.BytesIO(b"not an image"), "a.png"),
                       "nid_back": (png(), "b.png")}, content_type="multipart/form-data")
    assert fake.status_code == 400
    # save-for-later keeps progress
    r = client.post("/worker/register?step=4", data={"step": "4", "action": "later", "rate_1_1": "100"})
    assert r.status_code == 302


# ---------- booking lifecycle ----------
def _book(client, wid, cat, dur, when, qty=2):
    div = Location.query.filter_by(kind="division", name_en="Dhaka").first()
    dis = Location.query.filter_by(kind="district", parent_id=div.id, name_en="Dhaka").first()
    upa = Location.query.filter_by(kind="upazila", parent_id=dis.id).first()
    return client.post(f"/workers/{wid}/book", data={"category_id": cat, "duration_id": dur, "quantity": qty, "date": when.strftime("%Y-%m-%d"),
                       "time": when.strftime("%H:%M"), "division_id": div.id, "district_id": dis.id, "upazila_id": upa.id,
                       "area": "মিরপুর", "address": "রোড ৫, বাড়ি ১০"})


def test_full_booking_payment_review_flow(app, client):
    admin = app.test_client()
    wid, cat, h, d = make_approved_worker(app, client, admin)
    cust = app.test_client(); make_user(cust, "01733000000", "9021", "নুসরাত", "customer")
    cust.post("/customer/profile", data={"division_id": 1, "district_id": 1, "upazila_id": 1})  # incomplete -> still routed to profile
    # search by location + service + duration
    w = db.session.get(WorkerProfile, wid)
    found = cust.get(f"/customer?district_id={w.district_id}&category_id={cat}&duration_id={h}")
    # customer without address is redirected to profile first
    assert found.status_code == 302
    cp = User.query.filter_by(phone="01733000000").first().customer
    cp.district_id = w.district_id; db.session.commit()
    html = cust.get(f"/customer?district_id={w.district_id}&category_id={cat}&duration_id={h}").get_data(as_text=True)
    assert "রহিমা বেগম" in html
    assert "রহিমা বেগম" not in cust.get(f"/customer?upazila_id=999999").get_data(as_text=True)
    # booking: 2 hours x 200 = 400, stored separately from category
    when = datetime.now() + timedelta(days=2, hours=1)
    assert _book(cust, wid, cat, h, when).status_code == 302
    b = Booking.query.one()
    assert (b.amount, b.rate, b.quantity, b.status) == (400, 200, 2, "pending")
    assert b.duration.code == "hourly" and b.category.slug == "babycare"
    # no rate for monthly -> refused
    from app.models import BookingDuration
    m = BookingDuration.query.filter_by(code="monthly").first()
    _book(cust, wid, cat, m.id, when + timedelta(days=9))
    assert Booking.query.count() == 1
    # worker accepts; an overlapping request is refused; customer cannot act as worker
    assert client.post(f"/worker/booking/{b.id}/accept").status_code == 302
    assert db.session.get(Booking, b.id).status == "accepted"
    _book(cust, wid, cat, h, when + timedelta(minutes=30))
    assert Booking.query.count() == 1  # conflict prevented
    assert cust.post(f"/worker/booking/{b.id}/complete").status_code == 403
    # illegal jump pending->completed style: accepted -> completed not allowed
    assert client.post(f"/worker/booking/{b.id}/complete", headers={"Accept": "application/json"}).status_code == 400
    # cannot review / cannot be paid-for-nothing before completion
    assert cust.post(f"/customer/booking/{b.id}/review", data={"rating": 5}).status_code == 302
    assert Review.query.count() == 0
    # sandbox payment
    assert cust.post(f"/pay/{b.id}", data={"method": "bkash"}).status_code == 302
    p = Payment.query.one(); assert p.is_sandbox and p.status == "initiated"
    assert "SANDBOX" in cust.get(f"/pay/sandbox/{p.id}").get_data(as_text=True)
    cust.post(f"/pay/sandbox/{p.id}/success")
    assert db.session.get(Payment, p.id).status == "success"
    assert Transaction.query.filter_by(direction="debit").one().amount == 400
    assert Transaction.query.filter_by(direction="credit").one().amount == 400  # 0 % platform fee by default
    assert cust.post(f"/pay/{b.id}", data={"method": "nagad"}).status_code == 302  # already paid -> bounced, no 2nd payment
    assert Payment.query.count() == 1
    # work flow
    assert client.post(f"/worker/booking/{b.id}/start").status_code == 302
    assert client.post(f"/worker/booking/{b.id}/complete").status_code == 302
    assert db.session.get(Booking, b.id).status == "completed"
    # earnings page shows real numbers
    assert "৪০০" in client.get("/worker/earnings").get_data(as_text=True)
    # review only by that customer, once
    other = app.test_client(); make_user(other, "01733000001", "9021", "অন্য", "customer")
    assert other.post(f"/customer/booking/{b.id}/review", data={"rating": 5}).status_code == 404
    cust.post(f"/customer/booking/{b.id}/review", data={"rating": 4, "text": "ভালো কাজ"})
    cust.post(f"/customer/booking/{b.id}/review", data={"rating": 1, "text": "dup"})
    assert Review.query.count() == 1 and w.avg_rating() == (4.0, 1)


def test_reject_and_cancel(app, client):
    admin = app.test_client()
    wid, cat, h, d = make_approved_worker(app, client, admin)
    cust = app.test_client(); make_user(cust, "01733000000", "9021", "নুসরাত", "customer")
    when = datetime.now() + timedelta(days=3)
    _book(cust, wid, cat, h, when); _book(cust, wid, cat, d, when + timedelta(days=5))
    b1, b2 = Booking.query.order_by(Booking.id).all()
    client.post(f"/worker/booking/{b1.id}/reject")
    cust.post(f"/customer/booking/{b2.id}/cancel")
    assert db.session.get(Booking, b1.id).status == "rejected" and db.session.get(Booking, b2.id).status == "cancelled"
    # unapproved worker is not bookable
    w = db.session.get(WorkerProfile, wid); w.verification_status = "pending"; db.session.commit()
    assert _book(cust, wid, cat, h, when + timedelta(days=9)).status_code == 302 and Booking.query.count() == 2


# ---------- SOS ----------
def test_sos_flow(app, client):
    admin = app.test_client()
    make_approved_worker(app, client, admin)
    assert client.post("/worker/sos/send", data={}).status_code == 302
    assert EmergencyReport.query.count() == 0                      # needs explicit confirmation
    client.post("/worker/sos/send", data={"confirm": "yes", "lat": "23.78", "lng": "90.41", "note": "test"})
    r = EmergencyReport.query.one(); assert r.is_test and r.gps_lat == 23.78  # demo mode flags it as a test
    html = admin.get("/admin/sos").get_data(as_text=True)
    assert "TEST" in html and "স্বয়ংক্রিয়ভাবে" in html
    admin.post("/admin/sos", data={"id": r.id, "status": "resolved"})
    assert db.session.get(EmergencyReport, r.id).status == "resolved"
    assert "জাতীয় জরুরি সেবা" in client.get("/worker/sos").get_data(as_text=True)


# ---------- admin ----------
def test_admin_pages_and_audit(app, client):
    admin = app.test_client()
    make_approved_worker(app, client, admin)
    for url in ("/admin", "/admin/workers", "/admin/customers", "/admin/bookings", "/admin/payments", "/admin/sos",
                "/admin/complaints", "/admin/reviews", "/admin/services", "/admin/audit"):
        assert admin.get(url).status_code == 200, url
    assert "worker_approved" in admin.get("/admin/audit").get_data(as_text=True)
    assert admin.post("/admin/services", data={"kind": "new_category", "name_bn": "বাগান", "name_en": "Gardening"}).status_code == 302


# ---------- voice API ----------
def test_voice_api(client):
    r = client.post("/api/voice/parse", json={"kind": "phone", "text": "জিরো এক সাত এক দুই তিন চার পাঁচ ছয় সাত আট"}).json
    assert r["value"] == "01712345678" and r["valid"]
    r = client.post("/api/voice/parse", json={"kind": "command", "text": "আমি কাজটি গ্রহণ করব"}).json
    assert r["intent"] == "accept" and r["requires_confirmation"]
    r = client.post("/api/voice/parse", json={"kind": "location", "text": "আমি সাভারে থাকি"}).json
    c = r["candidates"][0]; assert c["name_en"] == "Savar" and c["district_id"] and c["division_id"]
    # no local engine configured: honest "unavailable", never a fake transcript
    resp = client.post("/api/voice/transcribe", data={"audio": (io.BytesIO(b"abc"), "s.webm"), "kind": "phone"}, content_type="multipart/form-data")
    assert resp.status_code == 501 and resp.json["status"] == "unavailable"
    assert client.post("/api/voice/transcribe", data={"kind": "phone"}).status_code == 400
    st = client.get("/api/voice/status").json
    assert st["mode"] == "browser" and st["stt_ready"] is False


def test_no_old_brand_anywhere(client):
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    for f in list((root / "app").rglob("*.html")) + list((root / "app").rglob("*.py")) + list((root / "app").rglob("*.js")) + [root / "README.md"]:
        if f.exists():
            txt = f.read_text(encoding="utf8", errors="ignore")
            assert "GrihoSathi" not in txt and "গৃহসাথী" not in txt and "grihosathi" not in txt.lower(), f
