from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Session(BaseModel):
    session_id: str
    customer_id: str
    title: str = "New Conversation"
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)  # noqa: UP017
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)  # noqa: UP017
    )
    is_active: bool = True