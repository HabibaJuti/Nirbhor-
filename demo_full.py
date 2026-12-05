"""Fill Nirbhor with a realistic, clearly-labelled DEMO dataset so you can show every screen.

    python demo_full.py            # add demo data (skips if it already exists)
    python demo_full.py --refresh  # delete ONLY the old demo users + their data, then add the new demo set
    python demo_full.py --reset    # WIPE the whole database (admin too), then add demo data

Every demo user has a [ডেমো] name tag and PIN 1234. Never run this on a real site.
"""
import sys

from app import create_app
from app.extensions import db
from app.services.demo import purge_demo, seed_full_demo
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
        if "--refresh" in sys.argv:
            print("Removed old demo users:", purge_demo())
        if not seed_full_demo():
            sys.exit("Demo data already exists. Use:  python demo_full.py --refresh")
    print("\nDemo data added. Every PIN is 1234.\n")
    print("ADMIN      01711111111")
    print("WORKERS    01700000001 .. 01700000018   (01700000007 & 16 pending, 08 rejected, 18 incomplete)")
    print("CUSTOMERS  01800000001 .. 01800000016")
    print("Best accounts to show: worker 01700000001, customer 01800000001")


if __name__ == "__main__":
    main()
