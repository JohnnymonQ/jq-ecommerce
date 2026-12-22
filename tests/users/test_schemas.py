from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.modules.users.schemas import UserCreate, UserUpdate

VALID = {
    "email": "Ana@Example.com",
    "password": "s3cret-password",
    "first_name": "Ana",
    "last_name": "Torres",
}


def test_user_create_lowercases_email():
    assert UserCreate(**VALID).email == "ana@example.com"


@pytest.mark.parametrize(
    "document_type,document_number",
    [("DNI", "12345678"), ("RUC", "20123456789"), ("CE", "001234567")],
)
def test_user_create_accepts_valid_documents(document_type, document_number):
    user = UserCreate(
        **VALID, document_type=document_type, document_number=document_number
    )

    assert user.document_number == document_number


@pytest.mark.parametrize(
    "extra",
    [
        {"document_type": "DNI"},
        {"document_number": "12345678"},
        {"document_type": "DNI", "document_number": "1234567"},
        {"document_type": "RUC", "document_number": "12345678"},
        {"document_type": "CE", "document_number": "12-456789"},
        {"date_of_birth": date.today() + timedelta(days=1)},
        {"role": "admin"},
        {"is_active": False},
        {"email": "not-an-email"},
        {"password": "short"},
        {"password": "x" * 129},
        {"first_name": "   "},
        {"phone": "9" * 21},
    ],
)
def test_user_create_rejects_invalid_data(extra):
    with pytest.raises(ValidationError):
        UserCreate(**{**VALID, **extra})


@pytest.mark.parametrize(
    "field",
    ["email", "password", "first_name", "last_name", "role", "accepts_marketing"],
)
def test_user_update_rejects_null_for_required_columns(field):
    with pytest.raises(ValidationError):
        UserUpdate(**{field: None})


def test_user_update_allows_clearing_optional_columns():
    assert UserUpdate(phone=None).model_dump(exclude_unset=True) == {"phone": None}
