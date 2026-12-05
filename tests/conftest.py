import io
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.services.seed import ensure_admin  # noqa: E402
from config import TestConfig  # noqa: E402


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        ensure_admin("01711111111", "7391", "Admin")
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def png():
    b = io.BytesIO()
    Image.new("RGB", (40, 40), (10, 120, 60)).save(b, "PNG")
    b.seek(0)
    return b


def login(c, phone, pin):
    return c.post("/login", data={"phone": phone, "pin": pin}, follow_redirects=False)


def make_user(c, phone, pin, name, role):
    c.post("/register", data={"phone": phone, "pin": pin, "pin2": pin})
    c.post("/onboarding", data={"step": "name", "name": name})
    c.post("/onboarding", data={"step": "role", "role": role})


def loc_ids(app):
    from app.models import Location
    d = Location.query.filter_by(kind="district", name_en="Dhaka").first()
    u = Location.query.filter_by(kind="upazila", parent_id=d.id).first()
    return d.parent_id, d.id, u.id


def make_approved_worker(app, client, admin_client, phone="01722222222"):
    """Registers a worker through every step via HTTP, then an admin approves them."""
    from app.models import ServiceCategory, BookingDuration, WorkerProfile
    div, dis, upa = loc_ids(app)
    make_user(client, phone, "2468", "রহিমা বেগম", "worker")
    assert client.post("/worker/register?step=1", data={"step": "1", "division_id": div, "district_id": dis, "upazila_id": upa,
                       "area": "আশুলিয়া", "address": "বাড়ি ১২, রোড ৩"}).status_code == 302
    r = client.post("/worker/register?step=2", data={"step": "2", "nid": "1234567890123",
                    "nid_front": (png(), "f.png"), "nid_back": (png(), "b.png")}, content_type="multipart/form-data")
    assert r.status_code == 302, r.data[:300]
    assert client.post("/worker/register?step=3", data={"step": "3", "photo": (png(), "p.png"), "face": (png(), "s.png")},
                       content_type="multipart/form-data").status_code == 302
    cat = ServiceCategory.query.filter_by(slug="babycare").first(); h = BookingDuration.query.filter_by(code="hourly").first()
    d = BookingDuration.query.filter_by(code="daily").first()
    assert client.post("/worker/register?step=4", data={"step": "4", f"rate_{cat.id}_{h.id}": "200", f"rate_{cat.id}_{d.id}": "1000",
                       "experience": "4"}).status_code == 302
    assert client.post("/worker/register?step=5", data={"step": "5", "days": ["0", "1", "2", "3", "4", "5", "6"], "start_hour": "8", "end_hour": "20"}).status_code == 302
    assert client.post("/worker/register?step=6", data={"step": "6"}).status_code == 302
    w = WorkerProfile.query.first()
    assert w.verification_status == "pending"
    login(admin_client, "01711111111", "7391")
    assert admin_client.post(f"/admin/workers/{w.id}/verify", data={"decision": "approved"}).status_code == 302
    return w.id, cat.id, h.id, d.id
