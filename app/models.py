import secrets
from datetime import UTC, datetime

from flask_login import UserMixin

from .extensions import db, login

STATUS = ("Pending", "In Progress", "Completed")
PRIORITY = ("High", "Medium", "Low")


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def token():
    return secrets.token_hex(24)


def field(kind, **kwargs):
    return db.Column(kind, nullable=False, **kwargs)


def pk():
    return field(db.Integer, primary_key=True)


def ref(table):
    return db.Column(
        db.Integer,
        db.ForeignKey(table + ".id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class User(UserMixin, db.Model):
    id = pk()
    name = field(db.String(80))
    email = field(db.String(254), unique=True)
    password_hash = field(db.String(255))
    session_id = field(db.String(48), unique=True, default=token)
    bio = field(db.String(400), default="")
    prefs = db.relationship("Preference", uselist=False, cascade="all, delete-orphan")

    def get_id(self):
        return self.session_id


@login.user_loader
def load(key):
    return User.query.filter_by(session_id=key).first()


class Preference(db.Model):
    id = pk()
    user_id = ref("user")
    __table_args__ = (db.UniqueConstraint("user_id"),)
    zone = field(db.String(80), default="UTC")
    priority = field(db.Enum(*PRIORITY), default="Medium")
    view = field(db.String(30), default="overview")
    notify = field(db.Boolean, default=True)


class Owned:
    id = pk()
    user_id = ref("user")


class Category(Owned, db.Model):
    name = field(db.String(50))
    color = field(db.String(7))
    __table_args__ = (db.UniqueConstraint("user_id", "name"),)


class Tag(Owned, db.Model):
    name = field(db.String(50))
    __table_args__ = (db.UniqueConstraint("user_id", "name"),)


links = db.Table(
    "task_tag",
    db.Column(
        "task_id", db.ForeignKey("task.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column("tag_id", db.ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True),
)


class Task(Owned, db.Model):
    title = field(db.String(180))
    description = field(db.Text, default="")
    category_id = db.Column(
        db.Integer, db.ForeignKey("category.id", ondelete="SET NULL")
    )
    category = db.relationship(Category)
    tags = db.relationship(Tag, secondary=links, lazy="selectin")
    priority = field(db.Enum(*PRIORITY))
    status = field(db.Enum(*STATUS), default=STATUS[0])
    start = db.Column(db.Date)
    due = db.Column(db.Date)
    archived = field(db.Boolean, default=False)
    created = field(db.DateTime, default=now)
    updated = field(db.DateTime, default=now, onupdate=now)
    completed = db.Column(db.DateTime)
    steps = db.relationship(
        "Subtask", cascade="all, delete-orphan", lazy="selectin", order_by="Subtask.id"
    )
    rule = db.relationship(
        "Recurrence", cascade="all, delete-orphan", uselist=False, lazy="joined"
    )
    generated = field(db.Boolean, default=False)
    __table_args__ = (
        db.Index("ix_deadline", "user_id", "archived", "due"),
        db.Index("ix_state", "user_id", "status", "completed"),
        db.CheckConstraint("start IS NULL OR due IS NULL OR start <= due"),
    )


class Subtask(db.Model):
    id = pk()
    task_id = ref("task")
    title = field(db.String(180))
    done = field(db.Boolean, default=False)


class Recurrence(db.Model):
    id = pk()
    task_id = ref("task")
    unit = field(db.Enum("day", "week", "month"))
    every = field(db.Integer)
    __table_args__ = (db.UniqueConstraint("task_id"), db.CheckConstraint("every>0"))


class Notification(Owned, db.Model):
    task_id = ref("task")
    due = field(db.Date)
    kind = field(db.String(20))
    seen = field(db.Boolean, default=False)
    created = field(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("task_id", "due", "kind"),)


class Activity(Owned, db.Model):
    message = field(db.String(255))
    created = field(db.DateTime, default=now, index=True)
