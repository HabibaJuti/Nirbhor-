import os

import click
from flask import Flask, g, render_template, session

from config import Config
from .extensions import csrf, db
from .i18n import bn_num, current_lang, t, taka, tr


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config["ENV"] == "production" and app.config["SECRET_KEY"] in ("dev-only-change-me", "change-me-to-a-long-random-string"):
        raise RuntimeError("Set a strong SECRET_KEY environment variable in production.")
    os.makedirs(app.config["PRIVATE_UPLOAD_DIR"], exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    from .routes import admin, api, auth, customer, main, payments, worker
    for bp in (main.bp, auth.bp, worker.bp, customer.bp, payments.bp, admin.bp, api.bp):
        app.register_blueprint(bp)

    from .models import Notification, User

    @app.before_request
    def load_user():
        uid = session.get("uid")
        g.user = db.session.get(User, uid) if uid else None
        if g.user and not g.user.is_active_user:
            session.clear()
            g.user = None

    @app.context_processor
    def inject():
        unread = 0
        if g.get("user"):
            unread = Notification.query.filter_by(user_id=g.user.id, is_read=False).count()
        return dict(t=t, tr=tr, lang=current_lang(), bn_num=bn_num, taka=taka, current_user=g.get("user"),
                    unread=unread, demo_mode=app.config["DEMO_MODE"])

    app.jinja_env.filters["bn_num"] = bn_num
    app.jinja_env.filters["taka"] = taka

    @app.template_filter("dt")
    def fmt_dt(v, fmt="%d %b %Y, %I:%M %p"):
        return bn_num(v.strftime(fmt)) if v else ""

    @app.after_request
    def headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        # camera/mic/location only for this site
        resp.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self)")
        return resp

    for code in (403, 404, 413, 500):
        app.register_error_handler(code, lambda e, c=code: (render_template("error.html", code=c), c))

    with app.app_context():
        db.create_all()
        from .services.seed import ensure_admin, seed_reference
        seed_reference()
        if app.config["ADMIN_PHONE"] and app.config["ADMIN_PIN"]:
            ensure_admin(app.config["ADMIN_PHONE"], app.config["ADMIN_PIN"], app.config["ADMIN_NAME"])
        if app.config["AUTO_DEMO"] and app.config["DEMO_MODE"]:
            from .services.demo import ensure_demo_images, purge_demo, seed_full_demo
            if os.environ.get("DEMO_RESEED") == "1":   # replace the old demo set once, then remove this variable
                purge_demo()
            seed_full_demo()
            ensure_demo_images()

    register_cli(app)
    return app


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Create tables, load Bangladesh locations and service categories."""
        from .services.seed import seed_reference
        db.create_all()
        seed_reference()
        click.echo("Database ready.")

    @app.cli.command("create-admin")
    @click.option("--phone", prompt=True)
    @click.option("--name", default="Admin")
    @click.option("--pin", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(phone, name, pin):
        """Create the first admin securely (PIN is prompted, never stored in files)."""
        from .services.seed import ensure_admin
        u, created = ensure_admin(phone, pin, name)
        click.echo("Admin created." if created else "Admin already exists.")

    @app.cli.command("seed-demo")
    def seed_demo_cmd():
        """Add clearly-labelled DEMO workers/customer (PIN 1234). Never use in production."""
        from .services.seed import seed_demo
        click.echo(f"Added {seed_demo()} demo users.")
