import re
import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.modules.users.models import DocumentType
from app.shared.types import UserRole

DOCUMENT_PATTERNS = {
    DocumentType.DNI: r"[0-9]{8}",
    DocumentType.RUC: r"[0-9]{11}",
    DocumentType.CE: r"[A-Za-z0-9]{9,12}",
}


def validate_document(
    document_type: DocumentType | None, document_number: str | None
) -> None:
    if document_type is None and document_number is None:
        return
    if document_type is None or document_number is None:
        raise ValueError("document_type and document_number must be set together")
    if not re.fullmatch(DOCUMENT_PATTERNS[document_type], document_number):
        raise ValueError(f"Invalid {document_type.value} number")


def validate_past_date(value: date) -> date:
    if value > date.today():
        raise ValueError("date_of_birth cannot be in the future")
    return value


Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
Password = Annotated[str, Field(min_length=8, max_length=128)]
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Phone = Annotated[str, Field(max_length=20)]
BirthDate = Annotated[date, AfterValidator(validate_past_date)]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Password
    first_name: Name
    last_name: Name
    phone: Phone | None = None
    document_type: DocumentType | None = None
    document_number: str | None = None
    date_of_birth: BirthDate | None = None
    accepts_marketing: bool = False

    @model_validator(mode="after")
    def check_document(self) -> Self:
        validate_document(self.document_type, self.document_number)
        return self


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email | None = None
    password: Password | None = None
    current_password: str | None = Field(default=None, max_length=128)
    first_name: Name | None = None
    last_name: Name | None = None
    phone: Phone | None = None
    document_type: DocumentType | None = None
    document_number: str | None = None
    date_of_birth: BirthDate | None = None
    accepts_marketing: bool | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    is_email_verified: bool | None = None

    @model_validator(mode="after")
    def reject_null_for_required_columns(self) -> Self:
        required = {
            "email",
            "password",
            "first_name",
            "last_name",
            "accepts_marketing",
            "role",
            "is_active",
            "is_email_verified",
        }
        for name in required & self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    phone: str | None
    role: UserRole
    document_type: DocumentType | None
    document_number: str | None
    date_of_birth: date | None
    accepts_marketing: bool
    is_active: bool
    is_email_verified: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
