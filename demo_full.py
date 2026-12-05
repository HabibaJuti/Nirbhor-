"""Fill Nirbhor with a realistic, clearly-labelled DEMO dataset so you can show every screen.

    python demo_full.py            # add demo data (skips if it already exists)
    python demo_full.py --reset    # WIPE the whole database first, then add demo data

Every demo user has a [ডেমো] name tag and PIN 1234. Never run this on a real site.
"""
import sys

from app import create_app
from app.extensions import db
from app.models import User
from app.services.demo import PIN, seed_full_demo
from app.services.seed import seed_reference

app = create_app()


def main():
    if "--reset" in sys.argv:
        if app.config["ENV"] == "production":
            sys.exit("Refusing to wipe a production database.")
        if input("This DELETES ALL DATA (including your admin). Type YES to continue: ") != "YES":
            sys.exit("Cancelled.")
        with app.app_context():
            db.drop_all(); db.create_all(); seed_reference()
    with app.app_context():
        had_admin = User.query.filter_by(role="admin").first() is not None
        if not seed_full_demo():
            sys.exit("Demo data already exists. Use:  python demo_full.py --reset  to rebuild it.")
        made_admin = not had_admin
    print("\nDemo data added. Every PIN is 1234.\n")
    print("ADMIN     01711111111  (created because you had no admin)" if made_admin else "ADMIN     use the admin you created earlier")
    print("CUSTOMERS 01700000009 | 01700000010 | 01700000011 | 01700000012")
    print("WORKERS   01700000001..06 approved | 01700000007 pending | 01700000008 rejected")


if __name__ == "__main__":
    main()
