import csv
import io
import re

from flask import Blueprint, Response, abort, request
from flask_login import current_user as user
from sqlalchemy.exc import IntegrityError

from .extensions import db, login
from .models import Category, Notification, Tag, Task
from .services.advanced import copy_task, reminders, report
from .services.tasks import (
    body,
    log,
    number,
    one,
    owned,
    query,
    serialize,
    stats,
    string,
    today,
    update,
)

api = Blueprint("api", __name__, url_prefix="/api/v1")


@api.before_request
def protect():
    if not user.is_authenticated:
        return login.unauthorized()


@api.get("/dashboard")
def dashboard():
    return stats()


@api.route("/tasks", methods=["GET", "POST"])
def tasks():
    if request.method == "POST":
        t = update(Task(user_id=user.id), body())
        db.session.commit()
        return serialize(t), 201
    a = request.args
    page = query(a).paginate(
        page=number(a.get("page", 1)),
        per_page=number(a.get("limit", 12), 100),
        error_out=False,
    )
    return {
        "items": [serialize(t) for t in page],
        "total": page.total,
        "pages": page.pages,
        "page": page.page,
    }


def locked(key):
    return owned(Task).filter_by(id=number(key)).with_for_update().first_or_404()


@api.route("/tasks/<int:key>", methods=["GET", "PATCH", "DELETE"])
@api.patch("/tasks/<int:key>/status")
def task(key):
    if request.method == "GET":
        return serialize(one(Task, key))
    t = locked(key)
    if request.method == "DELETE":
        log(t, "Deleted")
        db.session.delete(t)
        db.session.commit()
        return "", 204
    data = body()
    if request.path.endswith("/status") and set(data) != {"status"}:
        abort(400)
    update(t, data)
    db.session.commit()
    return serialize(t)


@api.post("/tasks/<int:key>/duplicate")
def duplicate(key):
    t = copy_task(one(Task, key))
    db.session.commit()
    return serialize(t), 201


@api.post("/bulk")
def bulk():
    data = body()
    ids = data.get("ids")
    if not isinstance(ids, list) or not 1 <= len(ids) <= 100:
        abort(400)
    actions = {
        "archive": {"archived": True},
        "restore": {"archived": False},
        "complete": {"status": "Completed"},
        "reopen": {"status": "Pending"},
        "delete": {},
    }
    action = str(data.get("action"))
    if action not in actions:
        abort(400)
    for key in sorted(set(map(number, ids))):
        t = locked(key)
        if action == "delete":
            log(t, "Deleted")
            db.session.delete(t)
        else:
            update(t, actions[action])
    db.session.commit()
    return {"ok": True}


@api.route("/tags", methods=["GET", "POST"])
@api.route("/tags/<int:key>", methods=["PATCH", "DELETE"])
@api.route("/categories", methods=["GET", "POST"])
@api.route("/categories/<int:key>", methods=["PATCH", "DELETE"])
def labels(key=None):
    model = Tag if request.path.startswith("/api/v1/tags") else Category
    if request.method == "GET":
        if model == Tag:
            return {
                "items": [
                    {"id": t.id, "name": t.name} for t in owned(Tag).order_by(Tag.name)
                ]
            }
        counts = dict(
            owned(Task)
            .with_entities(Task.category_id, db.func.count())
            .group_by(Task.category_id)
            .all()
        )
        return {
            "items": [
                {
                    "id": c.id,
                    "name": c.name,
                    "color": c.color,
                    "count": counts.get(c.id, 0),
                }
                for c in owned(model).order_by(model.name)
            ]
        }
    c = one(model, key) if key is not None else model(user_id=user.id)
    if request.method == "DELETE":
        db.session.delete(c)
        db.session.commit()
        return "", 204
    data = body()
    c.name = string(data.get("name", c.name), 50)
    if model == Category:
        c.color = string(data.get("color", c.color or "#5265ed"), 7)
        if not re.fullmatch("#[a-fA-F0-9]{6}", c.color):
            abort(400)
    db.session.add(c)
    try:
        db.session.commit()
    except IntegrityError:
        abort(409, "Name already used.")
    return {"id": c.id}, 200 if key else 201


@api.get("/analytics")
def analytics():
    return report()


@api.get("/calendar")
def events():
    from .services.tasks import day

    a = request.args
    start, end = day(a.get("start")), day(a.get("end"))
    if not start or not end or not 0 < (end - start).days <= 62:
        abort(400)
    return {
        "items": [
            {
                "id": k,
                "title": title,
                "start": due.isoformat(),
                "color": "#168370"
                if completed
                else "#c63855"
                if due < today()
                else "#5359d8",
            }
            for k, title, due, completed in owned(Task)
            .filter(Task.archived.is_(False), Task.due >= start, Task.due < end)
            .with_entities(Task.id, Task.title, Task.due, Task.completed)
        ]
    }


@api.route("/notifications", methods=["GET", "POST", "PATCH"])
def alerts():
    if request.method == "PATCH":
        data = body()
        if data.get("all") is True:
            owned(Notification).update({"seen": True})
        else:
            one(Notification, data.get("id")).seen = True
        db.session.commit()
        return {"ok": True}
    q = reminders(refresh=request.method == "POST")
    page = (
        q.add_columns(Task.title)
        .order_by(Notification.seen, Notification.id.desc())
        .paginate(
            page=number(request.args.get("page", 1)), per_page=25, error_out=False
        )
    )
    return {
        "unread": q.filter(Notification.seen.is_(False)).count(),
        "pages": page.pages,
        "page": page.page,
        "items": [
            {
                "id": n.id,
                "title": title,
                "kind": n.kind,
                "due": n.due.isoformat(),
                "seen": n.seen,
                "task_id": n.task_id,
            }
            for n, title in page
        ],
    }


@api.get("/export")
def export():
    from .services.tasks import iso

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Title",
            "Description",
            "Status",
            "Priority",
            "Start",
            "Due",
            "Archived",
            "Category",
            "Tags",
            "Progress",
            "Subtasks",
            "Created UTC",
            "Updated UTC",
            "Completed UTC",
            "Repeat",
        ]
    )
    names = {c.id: c.name for c in owned(Category)}
    for t in owned(Task):
        row = [
            t.title,
            t.description,
            t.status,
            t.priority,
            t.start,
            t.due,
            t.archived,
            names.get(t.category_id),
            " | ".join(tag.name for tag in t.tags),
            serialize(t)["progress"],
            " | ".join(("[x] " if s.done else "[ ] ") + s.title for s in t.steps),
            iso(t.created),
            iso(t.updated),
            iso(t.completed),
            f"{t.rule.every} {t.rule.unit}" if t.rule else "",
        ]
        writer.writerow(
            [
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for v in row
            ]
        )
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=daymark.csv"},
    )
