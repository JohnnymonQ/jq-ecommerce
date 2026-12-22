import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, String, false, text
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.shared.models import BaseModel
from app.shared.types import UserRole


class DocumentType(StrEnum):
    DNI = "DNI"
    RUC = "RUC"
    CE = "CE"


def string_enum(enum_class: type[StrEnum]) -> Enum:
    return Enum(
        enum_class,
        native_enum=False,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


class User(BaseModel):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))
    role: Mapped[UserRole] = mapped_column(
        string_enum(UserRole),
        default=UserRole.CUSTOMER,
        server_default=UserRole.CUSTOMER.value,
    )
    is_email_verified: Mapped[bool] = mapped_column(
        default=False, server_default=false()
    )
    accepts_marketing: Mapped[bool] = mapped_column(
        default=False, server_default=false()
    )
    document_type: Mapped[DocumentType | None] = mapped_column(
        string_enum(DocumentType)
    )
    document_number: Mapped[str | None] = mapped_column(String(20))
    date_of_birth: Mapped[date | None]
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_login_attempts: Mapped[int] = mapped_column(
        default=0, server_default=text("0")
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @validates("email")
    def normalize_email(self, key: str, value: str) -> str:
        return value.strip().lower()
