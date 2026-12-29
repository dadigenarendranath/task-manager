import os

from dotenv import load_dotenv
from sqlalchemy import URL

load_dotenv()


def settings(mode):
    prod = mode == "production"
    test = mode == "testing"
    if (
        mode not in ("production", "development", "testing")
        or len(os.environ["SECRET_KEY"]) < 32
    ):
        raise RuntimeError("Check environment and secret length")
    socket = os.getenv("DB_SOCKET")
    uri = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER", "task_app"),
        password=os.environ["DB_PASSWORD"],
        host=os.getenv("DB_HOST", "127.0.0.1"),
        database="task_manager_test_db" if test else "task_manager_db",
        query={"charset": "utf8mb4", **({"unix_socket": socket} if socket else {})},
    )
    return {
        "SECRET_KEY": os.environ["SECRET_KEY"],
        "TESTING": test,
        "DEBUG": False,
        "SQLALCHEMY_DATABASE_URI": uri,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True, "hide_parameters": True},
        "SESSION_COOKIE_SECURE": prod,
        "REMEMBER_COOKIE_SECURE": prod,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "REMEMBER_COOKIE_SAMESITE": "Lax",
        "MAX_CONTENT_LENGTH": 256000,
        "RATELIMIT_STORAGE_URI": "memory://",
        "RATELIMIT_ENABLED": not test,
    }
