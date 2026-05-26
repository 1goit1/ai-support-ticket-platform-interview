from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.models import User


def seed_demo_users(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    db.add_all(
        [
            User(username="admin", password_hash=get_password_hash("admin123"), role="admin"),
            User(username="user", password_hash=get_password_hash("user123"), role="user"),
        ]
    )
    db.commit()

