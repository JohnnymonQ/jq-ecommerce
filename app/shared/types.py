from enum import StrEnum

from pydantic import BaseModel, Field


class UserRole(StrEnum):
    CUSTOMER = "customer"
    ADMIN = "admin"
    STAFF = "staff"


class Currency(StrEnum):
    PEN = "PEN"
    USD = "USD"


class Pagination(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
