import os

from flask import Flask, redirect, render_template, request
from werkzeug.exceptions import HTTPException

from config import settings

from .extensions import csrf, db, limiter, login, migrate


def create_app(mode=None):
    app = Flask(__name__)
    app.config.update(settings(mode or os.getenv("APP_ENV", "development")))
    for extension in (db, login, csrf, limiter):
        extension.init_app(app)
    migrate.init_app(app, db)
    from . import models  # noqa: F401
    from .auth import auth

    app.register_blueprint(auth)
    from .api import api

    app.register_blueprint(api)
    from .web import web

    app.register_blueprint(web)

    @login.unauthorized_handler
    def unauthorized():
        return (
            ({"error": "Sign in again"}, 401)
            if request.path.startswith("/api/")
            else redirect("/login")
        )

    @app.errorhandler(Exception)
    def error(exc):
        db.session.rollback()
        code = exc.code if isinstance(exc, HTTPException) else 500
        if code == 500:
            app.logger.error(
                "Request failed: %s at %s", type(exc).__name__, request.endpoint
            )
        message = exc.description if code != 500 else "Unable to process this request."
        if request.path.startswith("/api/"):
            return {"error": message}, code
        return render_template("error.html", code=code, message=message), code

    @app.after_request
    def secure(response):
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
                "Referrer-Policy": "same-origin",
                "Cache-Control": "no-store",
            }
        )
        return response

    return app
