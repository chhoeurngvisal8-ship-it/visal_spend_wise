import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from config import TestConfig  # noqa: E402


@pytest.fixture
def app():
    app = create_app(TestConfig())
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def sign_up(app, name):
    client = app.test_client()
    response = client.post(
        "/register",
        data={
            "name": name,
            "email": f"{name}@example.com",
            "password": "correct-horse",
            "confirm": "correct-horse",
        },
    )
    assert response.status_code == 302
    return client


@pytest.fixture
def dara(app):
    return sign_up(app, "dara")


@pytest.fixture
def sophea(app):
    return sign_up(app, "sophea")
