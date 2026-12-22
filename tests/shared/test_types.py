import pytest
from pydantic import ValidationError

from app.shared.types import Currency, Pagination, UserRole


def test_user_roles():
    assert [role.value for role in UserRole] == ["customer", "admin", "staff"]


def test_currencies():
    assert [currency.value for currency in Currency] == ["PEN", "USD"]


def test_pagination_defaults():
    assert Pagination().model_dump() == {"limit": 20, "offset": 0}


@pytest.mark.parametrize("values", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_pagination_rejects_out_of_range_values(values):
    with pytest.raises(ValidationError):
        Pagination(**values)
