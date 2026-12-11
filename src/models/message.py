from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Message(BaseModel):
    message_id: str
    session_id: str
    customer_id: str
    role: str
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))  # noqa: UP017
