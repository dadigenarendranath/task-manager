from zoneinfo import available_timezones

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, abort, flash, redirect, render_template, request, session
from flask_login import current_user as user
from flask_login import login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, limiter
from .models import PRIORITY, Preference, User, token

auth = Blueprint("auth", __name__)
zones = sorted(available_timezones())
views = ["overview", "tasks", "today", "board", "calendar"]


def identity(f):
    name = f.get("name", "").strip()
    if not 1 <= len(name) <= 80:
        abort(400, "Enter a display name of up to 80 characters.")
    try:
        email = validate_email(
            f.get("email", ""), check_deliverability=False
        ).normalized.lower()
    except EmailNotValidError:
        abort(400, "Enter a valid email.")
    return name, email


def password(f):
    p = f.get("password", "")
    if not (
        10 <= len(p) <= 128
        and any(c.isalpha() for c in p)
        and any(c.isdigit() for c in p)
    ):
        abort(400, "Use 10–128 characters including a letter and a number.")
    if p != f.get("confirm"):
        abort(400, "Passwords do not match.")
    return generate_password_hash(p)


def save():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "That email is already registered.")


@auth.route("/register", methods=["GET", "POST"])
@auth.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def sign():
    register = request.path == "/register"
    if user.is_authenticated:
        return redirect("/")
    if request.method == "POST":
        f = request.form
        if register:
            name, email = identity(f)
            account = User(
                name=name,
                email=email,
                password_hash=password(f),
                prefs=Preference(
                    zone=f.get("zone") if f.get("zone") in zones else "UTC"
                ),
            )
            db.session.add(account)
            save()
        else:
            account = User.query.filter_by(
                email=f.get("email", "").strip().lower()
            ).first()
            if not account or not check_password_hash(
                account.password_hash, f.get("password", "")
            ):
                return render_template(
                    "auth.html", error="Incorrect email or password."
                ), 401
        session.clear()
        login_user(account, remember="remember" in f)
        return redirect("/" + account.prefs.view)
    return render_template("auth.html", register=register)


@auth.post("/logout")
@login_required
def logout():
    user.session_id = token()
    save()
    logout_user()
    return redirect("/login")


@auth.route("/<any(profile,settings,password):page>", methods=["GET", "POST"])
@login_required
def profile(page):
    if request.method == "POST":
        f = request.form
        if page == "settings":
            if (
                f["priority"] not in PRIORITY
                or f["zone"] not in zones
                or f["view"] not in views
            ):
                abort(400)
            p = user.prefs
            p.zone, p.priority, p.view, p.notify = (
                f["zone"],
                f["priority"],
                f["view"],
                "notify" in f,
            )
        else:
            if not check_password_hash(user.password_hash, f.get("current", "")):
                abort(403, "Check your current password.")
            if page == "password":
                user.password_hash = password(f)
                user.session_id = token()
            else:
                user.name, user.email = identity(f)
                user.bio = f.get("bio", "")[:400]
        save()
        if page == "password":
            logout_user()
            return redirect("/login")
        flash("Changes saved")
        return redirect(request.path)
    return render_template(
        "profile.html", page=page, zones=zones, views=views, priorities=PRIORITY
    )
