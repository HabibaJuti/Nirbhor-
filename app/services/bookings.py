"""Booking rules: price calculation, conflict prevention and the status state machine."""
from datetime import timedelta

from ..extensions import db
from ..models import Booking, ServiceRate, now
from .notify import notify

ACTIVE = ("accepted", "in_progress")

# who may move a booking from one status to another
TRANSITIONS = {
    ("pending", "accepted"): "worker",
    ("pending", "rejected"): "worker",
    ("accepted", "in_progress"): "worker",
    ("in_progress", "completed"): "worker",
    ("pending", "cancelled"): "customer",
    ("accepted", "cancelled"): "customer",
}


def compute_end(start, duration_code, quantity):
    if duration_code == "hourly":
        return start + timedelta(hours=quantity)
    if duration_code == "daily":
        return start + timedelta(days=quantity)
    return start + timedelta(days=30 * quantity)  # monthly


def find_conflict(worker_id, start, end, exclude_id=None):
    q = Booking.query.filter(Booking.worker_id == worker_id, Booking.status.in_(ACTIVE),
                             Booking.start_at < end, Booking.end_at > start)
    if exclude_id:
        q = q.filter(Booking.id != exclude_id)
    return q.first()


def create_booking(customer, worker, category, duration, quantity, start, loc, notes=""):
    """Returns (booking, error_key). Rate is read from the worker's own price list."""
    if quantity < 1 or quantity > (24 if duration.code == "hourly" else 31 if duration.code == "daily" else 12):
        return None, "bad_quantity"
    if start < now():
        return None, "past_date"
    if worker.verification_status != "approved" or not worker.is_available:
        return None, "worker_unavailable"
    r = ServiceRate.query.filter_by(worker_id=worker.id, category_id=category.id, duration_id=duration.id).first()
    if not r:
        return None, "no_rate"
    end = compute_end(start, duration.code, quantity)
    if find_conflict(worker.id, start, end):
        return None, "conflict"
    b = Booking(customer_id=customer.id, worker_id=worker.id, category_id=category.id, duration_id=duration.id,
                quantity=quantity, rate=r.rate, amount=r.rate * quantity, start_at=start, end_at=end,
                division_id=loc.get("division_id"), district_id=loc.get("district_id"),
                upazila_id=loc.get("upazila_id"), area=loc.get("area"), address=loc.get("address"),
                notes=notes[:500])
    db.session.add(b)
    db.session.flush()
    notify(worker.user_id, "নতুন কাজের অনুরোধ এসেছে।", "You have a new booking request.", "/worker/jobs")
    return b, None


def change_status(booking, new_status, actor_role):
    """Returns error key or None. Re-checks conflicts on accept so double-booking is impossible."""
    allowed = TRANSITIONS.get((booking.status, new_status))
    if allowed != actor_role:
        return "bad_transition"
    if new_status == "accepted" and find_conflict(booking.worker_id, booking.start_at, booking.end_at, booking.id):
        return "conflict"
    booking.status = new_status
    msgs = {
        "accepted": ("আপনার বুকিং গৃহীত হয়েছে।", "Your booking was accepted."),
        "rejected": ("আপনার বুকিং প্রত্যাখ্যাত হয়েছে।", "Your booking was rejected."),
        "in_progress": ("কাজ শুরু হয়েছে।", "The work has started."),
        "completed": ("কাজ সম্পন্ন হয়েছে। অনুগ্রহ করে রিভিউ দিন।", "Work completed. Please leave a review."),
    }
    if new_status in msgs and actor_role == "worker":
        notify(booking.customer_id, *msgs[new_status], "/customer/bookings")
    if new_status == "cancelled":
        notify(booking.worker.user_id, "একটি বুকিং বাতিল হয়েছে।", "A booking was cancelled.", "/worker/my-work")
    return None
