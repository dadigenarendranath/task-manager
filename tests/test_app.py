import pytest

from app import create_app, db


@pytest.fixture
def app():
    return create_app("testing")


def test_database(app):
    with app.app_context():
        assert (
            db.session.execute(db.text("SELECT DATABASE()")).scalar()
            == "task_manager_test_db"
        )


from uuid import uuid4

from werkzeug.security import check_password_hash

from app.models import User


@pytest.fixture
def client(app):
    app.config["WTF_CSRF_ENABLED"] = False
    return app.test_client()


def register(client):
    p = uuid4().hex + "9a"
    data = {
        "name": "Ada",
        "email": uuid4().hex + "@example.com",
        "password": p,
        "confirm": p,
    }
    assert client.post("/register", data=data).status_code == 302
    return data


def test_auth(client, app):
    assert client.get("/settings").location == "/login"
    data = register(client)
    with app.app_context():
        account = User.query.filter_by(email=data["email"]).one()
        assert check_password_hash(account.password_hash, data["password"])
    assert client.post("/logout").location == "/login"
    assert client.post("/register", data=data).status_code == 409
    assert client.post("/login", data=data).status_code == 302


def test_csrf(app):
    assert app.test_client().post("/login").status_code == 400


API = "/api/v1/"


def test_tasks(client):
    assert client.get(API + "tasks").status_code == 401
    register(client)

    def post(route, **data):
        return client.post(API + route, json=data)

    assert post("tasks", title=" ").status_code == 400
    c = post("categories", name="Work").json["id"]
    assert (
        client.patch(API + f"categories/{c}", json={"name": "Study"}).status_code == 200
    )
    a = post(
        "tasks", title="First", description="match", category_id=c, priority="Low"
    ).json
    b = post("tasks", title="Second", priority="High", due="2020-01-01").json
    assert b["overdue"]
    assert client.get(API + "tasks?sort=priority").json["items"][0] == b
    assert client.get(API + "tasks?sort=oldest").json["items"][0] == a
    assert client.get(API + "tasks?q=match&priority=Low").json["total"] == 1
    path = API + f"tasks/{a['id']}"
    assert client.get(path).json == a
    assert client.patch(path, json={"title": "New", "status": "Completed"}).json[
        "completed"
    ]
    assert client.get(API + "dashboard").json["rate"] == 50
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.delete(API + f"categories/{c}").status_code == 204


def test_isolation(client, app):
    register(client)
    other = app.test_client()
    register(other)
    key = client.post(API + "tasks", json={"title": "private"}).json["id"]
    path = API + f"tasks/{key}"
    assert other.get(path).status_code == 404
    assert other.patch(path, json={"title": "x"}).status_code == 404
    assert other.delete(path).status_code == 404
    assert other.get(API + "tasks").json["total"] == 0


def test_advanced(client):
    register(client)
    tag = client.post(API + "tags", json={"name": "Alpha"}).json["id"]
    data = {
        "title": "=1+1",
        "tags": [tag],
        "steps": [{"title": "Start", "done": True}, {"title": "End"}],
        "due": "2024-01-31",
        "repeat": {"unit": "month"},
    }
    task = client.post(API + "tasks", json=data).json
    assert task["progress"] == 50
    assert client.get(API + f"tasks?tag={tag}").json["total"] == 1
    assert client.post(API + "notifications").json["unread"] == 1
    assert client.post(API + "notifications").json["unread"] == 1
    assert client.patch(API + "notifications", json={"all": True}).status_code == 200
    assert client.post(API + "notifications").json["unread"] == 0
    for status in ["Completed", "Pending", "Completed", "Completed"]:
        assert (
            client.patch(
                API + f"tasks/{task['id']}/status", json={"status": status}
            ).status_code
            == 200
        )
    tasks = client.get(API + "tasks").json
    assert tasks["total"] == 2
    assert tasks["items"][0]["due"] == "2024-02-29"
    assert client.get(API + "analytics").json["day"] == 1
    assert (
        len(client.get(API + "calendar?start=2024-01-01&end=2024-03-01").json["items"])
        == 2
    )
    assert b"'=1+1" in client.get(API + "export").data


def test_ownership_and_atomic_bulk(client, app):
    register(client)
    other = app.test_client()
    register(other)

    def create(c, route, **data):
        return c.post(API + route, json=data).json["id"]

    private = create(client, "tasks", title="private", due="2001-01-01")
    mine = create(other, "tasks", title="mine")
    label = create(client, "categories", name="Secret")
    tag = create(client, "tags", name="Secret")
    note = client.post(API + "notifications").json["items"][0]["id"]
    assert other.patch(API + "notifications", json={"id": note}).status_code == 404
    for fields in ({"tags": [tag]}, {"category_id": label}):
        assert other.patch(API + f"tasks/{mine}", json=fields).status_code == 404
    assert other.delete(API + f"categories/{label}").status_code == 404
    assert (
        other.post(
            API + "bulk", json={"action": "complete", "ids": [private, mine]}
        ).status_code
        == 404
    )
    assert other.get(API + f"tasks/{mine}").json["status"] == "Pending"
    assert b"private" not in other.get(API + "export").data
    assert not other.get(API + "calendar?start=2001-01-01&end=2001-02-01").json["items"]


def test_lifecycle(client):
    register(client)
    for invalid in [
        {"due": "tomorrow"},
        {"start": "2026-02-01", "due": "2026-01-01"},
        {"priority": "bad"},
        {"repeat": {"unit": "day"}},
        {"steps": [{}]},
        {"user_id": 2},
    ]:
        assert (
            client.post(API + "tasks", json={"title": "Hello", **invalid}).status_code
            == 400
        )
    t = client.post(
        API + "tasks",
        json={
            "title": "Test",
            "due": "2024-01-10",
            "repeat": {"unit": "week", "every": 2},
        },
    ).json
    path = API + f"tasks/{t['id']}"
    assert client.post(path + "/duplicate").status_code == 201
    assert client.get(API + "tasks?limit=1").json["pages"] == 2
    for action in ("archive", "restore", "complete"):
        assert (
            client.post(
                API + "bulk", json={"ids": [t["id"]], "action": action}
            ).status_code
            == 200
        )
        if action == "archive":
            assert client.get(API + "tasks?view=archive").json["total"] == 1
    assert client.get(API + "tasks?from=2024-01-24&to=2024-01-24").json["total"] == 1
    assert client.get(API + "tasks?view=completed").json["total"] == 1
    assert client.get(API + "tasks?overdue=1").json["total"] == 2
    assert client.delete(path).status_code == 204


def test_profile(client):
    data = register(client)
    assert (
        client.post(
            "/settings",
            data={"zone": "Asia/Kolkata", "view": "board", "priority": "High"},
        ).status_code
        == 302
    )
    assert client.get("/").location == "/board"
    assert client.post("/profile", data={"current": "wrong"}).status_code == 403
    assert (
        client.post(
            "/profile", data={**data, "current": data["password"], "name": "Updated"}
        ).status_code
        == 302
    )
    new = uuid4().hex + "a9"
    assert (
        client.post(
            "/password",
            data={"current": data["password"], "password": new, "confirm": new},
        ).status_code
        == 302
    )
    assert client.post("/login", data=data).status_code == 401
    assert client.post("/login", data={**data, "password": new}).status_code == 302
    assert client.get("/missing").status_code == 404
    assert client.get("/tasks").headers["X-Frame-Options"] == "DENY"


def test_production():
    config = create_app("production").config
    assert config["SESSION_COOKIE_SECURE"] and config["REMEMBER_COOKIE_SECURE"]
    assert not config["DEBUG"]


def test_api_csrf(app):
    import re

    c = app.test_client()

    def csrf(path):
        html = c.get(path).text
        return re.search(
            r'(?:name="csrf_token" value|name="csrf" content)="([^"]+)"', html
        )[1]

    p = uuid4().hex + "a1"
    assert (
        c.post(
            "/register",
            data={
                "csrf_token": csrf("/register"),
                "email": uuid4().hex + "@example.com",
                "password": p,
                "confirm": p,
                "name": "Sam",
            },
        ).status_code
        == 302
    )
    assert c.post(API + "tasks", json={"title": "blocked"}).status_code == 400
    headers = {"X-CSRFToken": csrf("/overview")}
    assert (
        c.post(API + "tasks", json={"title": "allowed"}, headers=headers).status_code
        == 201
    )
    assert c.get(API + "tasks").json["total"] == 1


def test_sample_search_and_today(client):
    from datetime import timedelta

    from app.models import now

    register(client)
    today = now().date()
    for title, offset, state in [
        ("Receipt", -1, "Pending"),
        ("Notes", -4, "Completed"),
        ("Shopping", 0, "In Progress"),
    ]:
        assert (
            client.post(
                API + "tasks",
                json={
                    "title": title,
                    "due": (today + timedelta(days=offset)).isoformat(),
                    "status": state,
                },
            ).status_code
            == 201
        )
    assert client.get(API + "tasks?q=%20%20").json["total"] == 3
    assert client.get(API + "tasks?q=%20notes%20").json["total"] == 1
    items = client.get(API + "tasks?view=today&sort=deadline").json["items"]
    assert [i["title"] for i in items] == ["Receipt", "Shopping", "Notes"]


def test_daily_repeat_and_settings(client):
    register(client)
    assert (
        client.post(
            "/settings", data={"zone": "UTC", "priority": "Low", "view": "tasks"}
        ).status_code
        == 302
    )
    task = client.post(
        API + "tasks",
        json={
            "title": "Morning walk",
            "due": "2024-12-31",
            "repeat": {"unit": "day", "every": 2},
            "steps": [{"title": "Pack water", "done": True}],
        },
    ).json
    assert task["priority"] == "Low"
    assert not client.post(API + "notifications").json["items"]
    path = API + f"tasks/{task['id']}"
    assert client.patch(path, json={"status": "Completed"}).status_code == 200
    successor = client.get(API + "tasks?status=Pending").json["items"][0]
    assert successor["due"] == "2025-01-02" and successor["progress"] == 0
    assert (
        client.patch(API + f"tasks/{successor['id']}", json={"repeat": None}).json[
            "repeat"
        ]
        is None
    )


def test_login_throttle(monkeypatch):
    import app as application

    # Enable the production limiter on a test-only database and isolated IP.
    settings = application.settings

    def limited(mode):
        return {**settings(mode), "RATELIMIT_ENABLED": True, "WTF_CSRF_ENABLED": False}

    monkeypatch.setattr(application, "settings", limited)
    c = application.create_app("testing").test_client()
    for attempt in range(11):
        response = c.post(
            "/login",
            data={"email": uuid4().hex + "@example.com", "password": uuid4().hex},
            environ_base={"REMOTE_ADDR": "192.0.2.45"},
        )
        assert response.status_code == (401 if attempt < 10 else 429)


def test_logout_revokes_other_sessions(client, app):
    data = register(client)
    other = app.test_client()
    assert other.post("/login", data={**data, "remember": "on"}).status_code == 302
    assert other.get(API + "dashboard").status_code == 200
    assert client.post("/logout").status_code == 302
    assert other.get(API + "dashboard").status_code == 401


def test_validation_and_error_pages(client, app):
    assert (
        client.post(
            "/register",
            data={
                "name": "Alex",
                "email": "alex@example.com",
                "password": "short",
                "confirm": "short",
            },
        ).status_code
        == 400
    )
    data = register(client)
    assert (
        client.post(
            "/password",
            data={
                "current": data["password"],
                "password": data["password"],
                "confirm": "mismatch",
            },
        ).status_code
        == 400
    )
    assert client.post("/profile", data={"current": "wrong"}).status_code == 403
    assert client.get("/unknown-page").status_code == 404
    with app.test_request_context("/overview"):
        response = app.make_response(
            app.handle_user_exception(RuntimeError("private error details"))
        )
        assert (
            response.status_code == 500
            and b"private error details" not in response.data
        )
