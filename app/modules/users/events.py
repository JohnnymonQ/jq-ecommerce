import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class UserRegistered:
    user_id: uuid.UUID
    email: str
