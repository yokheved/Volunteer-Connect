import pytest

from agent.agent_log import reset_agent_log
from app import create_app
from app.extensions import db, jwt_blocklist
from app.logging_config import close_logging


@pytest.fixture(autouse=True)
def quiet_agent_log(tmp_path, monkeypatch):
    """Keeps tests out of the real backend/logs/agent.log even when .env turns AGENT_LOGGING on.

    load_dotenv does not override variables that are already set, so these win.
    Tests of the agent log turn it back on with their own monkeypatch.setenv.
    """
    monkeypatch.setenv("AGENT_LOGGING", "false")
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    reset_agent_log()
    yield
    reset_agent_log()


@pytest.fixture
def app(tmp_path):
    jwt_blocklist.clear()
    database_uri = "sqlite:///" + (tmp_path / "test.db").as_posix()
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": database_uri,
            "JWT_SECRET_KEY": "test-secret-key-must-be-at-least-32-chars",
            "FRONTEND_ORIGIN": "http://localhost:5174",
            "LOG_DIR": str(tmp_path / "logs"),
        }
    )
    yield application
    jwt_blocklist.clear()
    close_logging(application)
    with application.app_context():
        db.drop_all()
        db.session.remove()


@pytest.fixture
def client(app):
    return app.test_client()
