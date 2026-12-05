from ..extensions import db
from ..models import Notification, User


def notify(user_id, bn, en, link=None):
    db.session.add(Notification(user_id=user_id, text_bn=bn, text_en=en, link=link))


def notify_admins(bn, en, link=None):
    for a in User.query.filter_by(role="admin", is_active_user=True).all():
        notify(a.id, bn, en, link)
