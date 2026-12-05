"""Every page renders (HTTP 200) for the role that owns it, in both languages."""
from datetime import datetime, timedelta

from app.models import Booking, WorkerProfile
from conftest import login, make_approved_worker, make_user
from test_app import _book


def test_every_page_renders_in_both_languages(app, client):
    admin = app.test_client()
    wid, cat, h, d = make_approved_worker(app, client, admin)
    cust = app.test_client(); make_user(cust, "01733000000", "9021", "নুসরাত", "customer")
    from app.extensions import db
    w = db.session.get(WorkerProfile, wid)
    from app.models import User
    cp = User.query.filter_by(phone="01733000000").first().customer
    cp.division_id, cp.district_id, cp.upazila_id, cp.area, cp.address = w.division_id, w.district_id, w.upazila_id, "মিরপুর", "রোড ৫"
    db.session.commit()
    _book(cust, wid, cat, h, datetime.now() + timedelta(days=2))
    client.post(f"/worker/booking/{Booking.query.first().id}/accept")  # payable only once accepted
    for lang in ("bn", "en"):
        for c, urls in (
            (client, ["/worker", "/worker/jobs", "/worker/my-work", "/worker/earnings", "/worker/sos", "/notifications", "/help"] + [f"/worker/register?step={i}" for i in range(1, 7)]),
            (cust, ["/customer", "/customer/profile", f"/workers/{wid}", "/customer/bookings", "/customer/payments", f"/pay/{Booking.query.first().id}", "/notifications", f"/media/photo/{wid}"]),
            (admin, ["/admin", f"/admin/workers/{wid}", "/admin/workers?status=approved"]),
            (app.test_client(), ["/", "/login", "/register", "/reset-pin", "/help", "/nope"]),
        ):
            c.get(f"/lang/{lang}")
            for u in urls:
                r = c.get(u)
                assert r.status_code in (200, 404 if u == "/nope" else 200), (lang, u, r.status_code)
                if r.status_code == 200 and r.mimetype == "text/html":
                    html = r.get_data(as_text=True)
                    assert "Traceback" not in html and "{{" not in html and "{%" not in html, u
