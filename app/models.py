"""Relational schema. Works on SQLite now and PostgreSQL later (no SQLite-only features used)."""
from datetime import datetime, timedelta

from sqlalchemy import UniqueConstraint, func

from .extensions import db


def now():
    return datetime.utcnow()


class Location(db.Model):
    __tablename__ = "locations"
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False, index=True)  # division | district | upazila
    parent_id = db.Column(db.Integer, db.ForeignKey("locations.id"), index=True)
    name_en = db.Column(db.String(80), nullable=False)
    name_bn = db.Column(db.String(80), nullable=False)

    def name(self, lang):
        return self.name_bn if lang == "bn" else self.name_en


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(15), unique=True, nullable=False, index=True)
    pin_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(120))
    role = db.Column(db.String(10), index=True)  # worker | customer | admin | None until onboarding
    lang = db.Column(db.String(2), default="bn")
    is_active_user = db.Column(db.Boolean, default=True)
    is_demo = db.Column(db.Boolean, default=False)
    failed_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    reset_code_hash = db.Column(db.String(255))
    reset_expires = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=now)
    last_login = db.Column(db.DateTime)

    worker = db.relationship("WorkerProfile", back_populates="user", uselist=False)
    customer = db.relationship("CustomerProfile", back_populates="user", uselist=False)

    @property
    def is_locked(self):
        return bool(self.locked_until and self.locked_until > now())


class WorkerProfile(db.Model):
    __tablename__ = "worker_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("locations.id"), index=True)
    district_id = db.Column(db.Integer, db.ForeignKey("locations.id"), index=True)
    upazila_id = db.Column(db.Integer, db.ForeignKey("locations.id"), index=True)
    area = db.Column(db.String(120), index=True)
    address = db.Column(db.String(300))
    gps_lat = db.Column(db.Float)  # optional, only with permission
    gps_lng = db.Column(db.Float)
    nid_encrypted = db.Column(db.Text)
    experience_years = db.Column(db.Integer, default=0)
    bio = db.Column(db.String(500))
    photo_path = db.Column(db.String(255))
    reg_step = db.Column(db.Integer, default=1)  # 1..6, resumable
    # incomplete | pending | approved | rejected
    verification_status = db.Column(db.String(12), default="incomplete", index=True)
    is_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=now)

    user = db.relationship("User", back_populates="worker")
    division = db.relationship("Location", foreign_keys=[division_id])
    district = db.relationship("Location", foreign_keys=[district_id])
    upazila = db.relationship("Location", foreign_keys=[upazila_id])
    documents = db.relationship("WorkerDocument", back_populates="worker", cascade="all,delete-orphan")
    rates = db.relationship("ServiceRate", back_populates="worker", cascade="all,delete-orphan")
    availability = db.relationship("Availability", back_populates="worker", cascade="all,delete-orphan")

    def avg_rating(self):
        r = db.session.query(func.avg(Review.rating), func.count(Review.id)).filter(
            Review.worker_id == self.id, Review.hidden.is_(False)).one()
        return (round(float(r[0]), 1) if r[0] else None), r[1]

    def location_text(self, lang="bn"):
        parts = [self.area, self.upazila and self.upazila.name(lang),
                 self.district and self.district.name(lang), self.division and self.division.name(lang)]
        return ", ".join(p for p in parts if p)


class CustomerProfile(db.Model):
    __tablename__ = "customer_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    district_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    upazila_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    area = db.Column(db.String(120))
    address = db.Column(db.String(300))
    user = db.relationship("User", back_populates="customer")
    division = db.relationship("Location", foreign_keys=[division_id])
    district = db.relationship("Location", foreign_keys=[district_id])
    upazila = db.relationship("Location", foreign_keys=[upazila_id])


class WorkerDocument(db.Model):
    """NID front/back and face photo. Files are stored privately; never exposed publicly."""
    __tablename__ = "worker_documents"
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    kind = db.Column(db.String(12), nullable=False)  # nid_front | nid_back | face
    path = db.Column(db.String(255), nullable=False)
    ocr_hint = db.Column(db.Text)  # optional OCR/barcode text, a HINT for admins only
    uploaded_at = db.Column(db.DateTime, default=now)
    worker = db.relationship("WorkerProfile", back_populates="documents")


class VerificationRecord(db.Model):
    __tablename__ = "verification_records"
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(12), nullable=False)  # submitted | approved | rejected
    note = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=now)


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(30), unique=True, nullable=False)
    name_bn = db.Column(db.String(60), nullable=False)
    name_en = db.Column(db.String(60), nullable=False)
    icon = db.Column(db.String(40), default="home_health")
    active = db.Column(db.Boolean, default=True)

    def name(self, lang):
        return self.name_bn if lang == "bn" else self.name_en


class BookingDuration(db.Model):
    """hourly / daily / monthly. Stored separately from the service category."""
    __tablename__ = "booking_durations"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    name_bn = db.Column(db.String(40), nullable=False)
    name_en = db.Column(db.String(40), nullable=False)
    unit_bn = db.Column(db.String(20), nullable=False)
    unit_en = db.Column(db.String(20), nullable=False)
    active = db.Column(db.Boolean, default=True)

    def name(self, lang):
        return self.name_bn if lang == "bn" else self.name_en

    def unit(self, lang):
        return self.unit_bn if lang == "bn" else self.unit_en


class ServiceRate(db.Model):
    """A worker's price for (service category x duration). Replaces separate WorkerServices."""
    __tablename__ = "service_rates"
    __table_args__ = (UniqueConstraint("worker_id", "category_id", "duration_id"),)
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id"), nullable=False, index=True)
    duration_id = db.Column(db.Integer, db.ForeignKey("booking_durations.id"), nullable=False, index=True)
    rate = db.Column(db.Integer, nullable=False)  # whole taka
    worker = db.relationship("WorkerProfile", back_populates="rates")
    category = db.relationship("ServiceCategory")
    duration = db.relationship("BookingDuration")


class Availability(db.Model):
    __tablename__ = "availability"
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    weekday = db.Column(db.Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_hour = db.Column(db.Integer, default=8)
    end_hour = db.Column(db.Integer, default=20)
    worker = db.relationship("WorkerProfile", back_populates="availability")


BOOKING_STATUSES = ["pending", "accepted", "rejected", "in_progress", "completed", "cancelled"]


class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id"), nullable=False)
    duration_id = db.Column(db.Integer, db.ForeignKey("booking_durations.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)  # hours / days / months
    rate = db.Column(db.Integer, nullable=False)  # rate frozen at booking time
    amount = db.Column(db.Integer, nullable=False)
    start_at = db.Column(db.DateTime, nullable=False, index=True)
    end_at = db.Column(db.DateTime, nullable=False)
    division_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    district_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    upazila_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    area = db.Column(db.String(120))
    address = db.Column(db.String(300))
    notes = db.Column(db.String(500))
    status = db.Column(db.String(12), default="pending", index=True)
    created_at = db.Column(db.DateTime, default=now)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)

    customer = db.relationship("User", foreign_keys=[customer_id])
    worker = db.relationship("WorkerProfile")
    category = db.relationship("ServiceCategory")
    duration = db.relationship("BookingDuration")
    upazila = db.relationship("Location", foreign_keys=[upazila_id])
    payments = db.relationship("Payment", back_populates="booking")
    review = db.relationship("Review", uselist=False, back_populates="booking")

    @property
    def paid(self):
        return any(p.status == "success" for p in self.payments)


class Payment(db.Model):
    __tablename__ = "payments"
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False, index=True)
    method = db.Column(db.String(10), nullable=False)  # bkash | nagad
    amount = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(10), default="initiated", index=True)  # initiated|success|failed|cancelled
    is_sandbox = db.Column(db.Boolean, default=True)
    provider_ref = db.Column(db.String(80))
    created_at = db.Column(db.DateTime, default=now)
    booking = db.relationship("Booking", back_populates="payments")


class Transaction(db.Model):
    """Ledger rows: one debit for the customer and one credit (net of fee) for the worker."""
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    txn_id = db.Column(db.String(24), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), index=True)
    payment_id = db.Column(db.Integer, db.ForeignKey("payments.id"))
    direction = db.Column(db.String(6), nullable=False)  # debit | credit
    amount = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(10))
    status = db.Column(db.String(10), default="success")
    is_sandbox = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=now)
    user = db.relationship("User")


class Review(db.Model):
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    text = db.Column(db.String(600))
    hidden = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)
    booking = db.relationship("Booking", back_populates="review")
    customer = db.relationship("User")


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    text_bn = db.Column(db.String(300), nullable=False)
    text_en = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(200))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)


class EmergencyReport(db.Model):
    __tablename__ = "emergency_reports"
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("worker_profiles.id"), nullable=False, index=True)
    gps_lat = db.Column(db.Float)
    gps_lng = db.Column(db.Float)
    note = db.Column(db.String(300))
    status = db.Column(db.String(12), default="open", index=True)  # open | handling | resolved
    is_test = db.Column(db.Boolean, default=False)
    handled_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now)
    worker = db.relationship("WorkerProfile")


class Complaint(db.Model):
    __tablename__ = "complaints"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"))
    subject = db.Column(db.String(120), nullable=False)
    body = db.Column(db.String(1000))
    status = db.Column(db.String(10), default="open", index=True)  # open | resolved
    created_at = db.Column(db.DateTime, default=now)
    user = db.relationship("User")


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    action = db.Column(db.String(60), nullable=False)
    target = db.Column(db.String(60))
    detail = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=now)
    admin = db.relationship("User")
