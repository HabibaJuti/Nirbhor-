import secrets
from datetime import timedelta

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..i18n import tr
from ..models import CustomerProfile, User, WorkerProfile, now
from ..security import (check_pin, hash_pin, ip_record, ip_throttled, login_required, normalize_phone,
                        to_en_digits, valid_pin)
from .main import home_for

bp = Blueprint("auth", __name__)


def _safe_next(n):
    return n if n and n.startswith("/") and not n.startswith("//") else None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(home_for(g.user))
    if request.method == "POST":
        if ip_throttled():
            flash(tr("অনেকবার চেষ্টা করা হয়েছে। কিছুক্ষণ পর আবার চেষ্টা করুন।", "Too many attempts. Try again later."), "error")
            return render_template("auth/login.html"), 429
        ip_record()
        phone = normalize_phone(request.form.get("phone"))
        pin = request.form.get("pin", "")
        user = User.query.filter_by(phone=phone).first() if phone else None
        generic = tr("মোবাইল নম্বর বা পিন ভুল।", "Wrong mobile number or PIN.")
        if user and user.is_locked:
            mins = int((user.locked_until - now()).total_seconds() // 60) + 1
            flash(tr(f"অ্যাকাউন্ট সাময়িক বন্ধ। {mins} মিনিট পর চেষ্টা করুন।", f"Account locked. Try again in {mins} min."), "error")
            return render_template("auth/login.html"), 423
        if not user or not valid_pin(pin) or not check_pin(user.pin_hash, pin):
            if user:
                user.failed_attempts = (user.failed_attempts or 0) + 1
                if user.failed_attempts >= current_app.config["MAX_FAILED_LOGINS"]:
                    user.locked_until = now() + timedelta(minutes=current_app.config["LOCKOUT_MINUTES"])
                    user.failed_attempts = 0
                db.session.commit()
            flash(generic, "error")
            return render_template("auth/login.html", phone=request.form.get("phone", "")), 401
        if not user.is_active_user:
            flash(tr("এই অ্যাকাউন্ট বন্ধ আছে।", "This account is disabled."), "error")
            return render_template("auth/login.html"), 403
        user.failed_attempts = 0
        user.locked_until = None
        user.last_login = now()
        db.session.commit()
        session.clear()
        session["uid"] = user.id
        session.permanent = True
        return redirect(_safe_next(request.args.get("next")) or home_for(user))
    return render_template("auth/login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(home_for(g.user))
    if request.method == "POST":
        phone = normalize_phone(request.form.get("phone"))
        pin, pin2 = request.form.get("pin", ""), request.form.get("pin2", "")
        err = None
        if not phone:
            err = tr("সঠিক মোবাইল নম্বর দিন (যেমন ০১৭১২৩৪৫৬৭৮)।", "Enter a valid mobile number (e.g. 01712345678).")
        elif not valid_pin(pin):
            err = tr("পিন অবশ্যই ৪টি সংখ্যা হতে হবে।", "PIN must be exactly 4 digits.")
        elif to_en_digits(pin) != to_en_digits(pin2):
            err = tr("দুটি পিন মেলেনি।", "The two PINs do not match.")
        elif to_en_digits(pin) in ("0000", "1111", "1234", "4321") and not current_app.config["DEMO_MODE"]:
            err = tr("খুব সহজ পিন। অন্য একটি দিন।", "That PIN is too easy to guess.")
        elif User.query.filter_by(phone=phone).first():
            err = tr("এই নম্বর দিয়ে আগেই নিবন্ধন করা হয়েছে।", "This number is already registered.")
        if err:
            flash(err, "error")
            return render_template("auth/register.html", phone=request.form.get("phone", "")), 400
        u = User(phone=phone, pin_hash=hash_pin(pin), lang=session.get("lang", "bn"))
        db.session.add(u)
        db.session.commit()
        session.clear()
        session["uid"] = u.id
        session.permanent = True
        return redirect(url_for("auth.onboarding"))
    return render_template("auth/register.html")


@bp.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    return redirect(url_for("main.landing"))


@bp.route("/onboarding", methods=["GET", "POST"])
@login_required
def onboarding():
    """Step 1: name. Step 2: worker or customer. Then role specific onboarding."""
    u = g.user
    if u.role == "admin":
        return redirect(home_for(u))
    if request.method == "POST":
        step = request.form.get("step")
        if step == "name":
            name = (request.form.get("name") or "").strip()
            if len(name) < 2 or len(name) > 80:
                flash(tr("নাম লিখুন (কমপক্ষে ২ অক্ষর)।", "Please enter your name (at least 2 characters)."), "error")
                return render_template("auth/onboarding.html", step="name"), 400
            u.name = name
            db.session.commit()
            return redirect(url_for("auth.onboarding"))
        if step == "role":
            role = request.form.get("role")
            if role not in ("worker", "customer") or u.role:
                flash(tr("একটি অপশন বেছে নিন।", "Please choose an option."), "error")
                return render_template("auth/onboarding.html", step="role"), 400
            u.role = role
            if role == "worker":
                db.session.add(WorkerProfile(user_id=u.id))
            else:
                db.session.add(CustomerProfile(user_id=u.id))
            db.session.commit()
            return redirect(url_for("worker.register") if role == "worker" else url_for("customer.profile"))
    if not u.name:
        return render_template("auth/onboarding.html", step="name")
    if not u.role:
        return render_template("auth/onboarding.html", step="role")
    return redirect(home_for(u))


# ---- PIN reset: needs an SMS gateway in production. Dev/demo logs the code to the server console. ----
@bp.route("/reset-pin", methods=["GET", "POST"])
def reset_pin():
    stage = "request"
    shown_code = None
    if request.method == "POST":
        if request.form.get("stage") == "request":
            phone = normalize_phone(request.form.get("phone"))
            user = User.query.filter_by(phone=phone).first() if phone else None
            if user:
                code = f"{secrets.randbelow(1000000):06d}"
                user.reset_code_hash = generate_password_hash(code)
                user.reset_expires = now() + timedelta(minutes=10)
                db.session.commit()
                current_app.logger.warning("PIN reset code for %s: %s (wire an SMS gateway in production)", phone, code)
                if current_app.config["DEMO_MODE"]:
                    shown_code = code  # only in demo mode, because no SMS gateway is connected
            flash(tr("যদি নম্বরটি নিবন্ধিত থাকে, একটি কোড পাঠানো হয়েছে।", "If the number is registered, a code has been sent."), "info")
            stage = "confirm"
            return render_template("auth/reset.html", stage=stage, phone=request.form.get("phone", ""), shown_code=shown_code)
        phone = normalize_phone(request.form.get("phone"))
        user = User.query.filter_by(phone=phone).first() if phone else None
        code, pin = request.form.get("code", "").strip(), request.form.get("pin", "")
        ok = (user and user.reset_code_hash and user.reset_expires and user.reset_expires > now()
              and check_password_hash(user.reset_code_hash, code) and valid_pin(pin))
        if ok:
            user.pin_hash = hash_pin(pin)
            user.reset_code_hash = None
            user.failed_attempts, user.locked_until = 0, None
            db.session.commit()
            flash(tr("পিন বদলানো হয়েছে। এখন লগইন করুন।", "PIN changed. Please log in."), "success")
            return redirect(url_for("auth.login"))
        flash(tr("কোড ভুল বা মেয়াদ শেষ।", "Wrong or expired code."), "error")
        return render_template("auth/reset.html", stage="confirm", phone=request.form.get("phone", "")), 400
    return render_template("auth/reset.html", stage=stage)
