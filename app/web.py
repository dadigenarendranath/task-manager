from flask import Blueprint, abort, redirect, render_template
from flask_login import current_user, login_required

from .services.tasks import today

web = Blueprint("web", __name__)
nav = {
    "overview": ("Overview", "layout-dashboard"),
    "tasks": ("My Tasks", "list-checks"),
    "today": ("Today", "sun"),
    "upcoming": ("Upcoming", "calendar-days"),
    "board": ("Kanban Board", "columns-3"),
    "calendar": ("Calendar", "calendar"),
    "categories": ("Categories", "shapes"),
    "analytics": ("Analytics", "chart-no-axes-combined"),
    "completed": ("Completed", "circle-check"),
    "archive": ("Archive", "archive"),
    "notifications": ("Notifications", "bell"),
    "settings": ("Settings", "settings"),
}


@web.app_context_processor
def context():
    return {"nav": nav}


@web.get("/")
@login_required
def home():
    return redirect("/" + current_user.prefs.view)


@web.get("/<page>")
@login_required
def workspace(page):
    if page not in nav:
        abort(404)
    return render_template("base.html", page=page, date=today())
