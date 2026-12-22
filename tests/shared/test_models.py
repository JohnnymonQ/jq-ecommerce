from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import BaseModel


def test_base_model_is_abstract_and_part_of_base():
    assert issubclass(BaseModel, Base)
    assert BaseModel.__abstract__ is True


def test_base_model_provides_audit_columns():
    class Sample(BaseModel):
        __tablename__ = "sample_audit"
        id: Mapped[int] = mapped_column(primary_key=True)

    columns = Sample.__table__.columns
    names = set(columns.keys())
    Base.metadata.remove(Sample.__table__)

    assert {"is_active", "created_at", "updated_at", "deleted_at"} <= names
    assert columns["created_at"].type.timezone is True
    assert columns["deleted_at"].nullable is True


def test_soft_delete_marks_the_record():
    class Other(BaseModel):
        __tablename__ = "sample_soft_delete"
        id: Mapped[int] = mapped_column(primary_key=True)

    record = Other()
    record.soft_delete()
    Base.metadata.remove(Other.__table__)

    assert record.is_active is False
    assert record.deleted_at is not None
