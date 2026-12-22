import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidError,
    NotFoundError,
    UnauthorizedError,
    register_exception_handlers,
)


@pytest.mark.parametrize(
    "error_class,status_code",
    [
        (UnauthorizedError, 401),
        (ForbiddenError, 403),
        (NotFoundError, 404),
        (ConflictError, 409),
        (InvalidError, 422),
    ],
)
def test_app_errors_become_http_responses(error_class, status_code):
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/fail")
    def fail():
        raise error_class("Something happened")

    response = TestClient(app).get("/fail")

    assert response.status_code == status_code
    assert response.json() == {"detail": "Something happened"}


def test_unauthorized_error_asks_for_a_bearer_token():
    assert UnauthorizedError().headers == {"WWW-Authenticate": "Bearer"}
