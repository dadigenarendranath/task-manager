"""Create a separate local demo workspace on explicit request."""

import os
from datetime import timedelta
from getpass import getpass

from flask_login import login_user

from app import create_app, db
from app.auth import identity, password
from app.models import Category, Preference, Task, User
from app.services.tasks import today, update


def main():
    app = create_app()
    if os.getenv("APP_ENV", "development") != "development":
        raise SystemExit("Development only")
    with app.test_request_context():
        name, email = identity(
            {"name": "Alex Morgan", "email": input("New demo email: ")}
        )
        if User.query.filter_by(email=email).first():
            raise SystemExit("Choose an unused address")
        digest = password(
            {"password": getpass("Password: "), "confirm": getpass("Repeat: ")}
        )
        user = User(name=name, email=email, password_hash=digest, prefs=Preference())
        db.session.add(user)
        db.session.flush()
        login_user(user)
        for label, color, tasks in [
            (
                "Studio",
                "#7565de",
                [
                    ("Review launch checklist", 0, "High", "In Progress"),
                    ("Send project recap", -1, "Medium", "Completed"),
                    ("Plan customer interviews", 2, "Medium", "Pending"),
                ],
            ),
            (
                "Personal",
                "#20806f",
                [
                    ("Book a dental checkup", -1, "High", "Pending"),
                    ("Pick up library books", 0, "Low", "Pending"),
                    ("Plan weekend hike", 4, "Low", "Pending"),
                ],
            ),
        ]:
            category = Category(name=label, color=color, user_id=user.id)
            db.session.add(category)
            db.session.flush()
            for title, offset, priority, status in tasks:
                update(
                    Task(user_id=user.id),
                    {
                        "title": title,
                        "priority": priority,
                        "status": status,
                        "due": (today() + timedelta(days=offset)).isoformat(),
                        "category_id": category.id,
                    },
                )
        db.session.commit()
        print("Demo workspace created.")


if __name__ == "__main__":
    main()
