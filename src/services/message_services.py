
import logging
import uuid
from datetime import datetime, timezone  # noqa: F401

from src.auth.config import settings
from src.models.message import Message

logger = logging.getLogger(__name__)


class MessageService:
    def __init__(self, message_store, session_service):
        self.message_store = message_store
        self.session_service = session_service

    def add_message(
        self,
        session_id: str,
        customer_id: str,
        role: str,
        content: str,
    ) -> Message:

        session = self.session_service.get_session(
            session_id,
            customer_id,
        )

        if not session:
            raise ValueError("Session not found")

        message = Message(
            message_id=str(uuid.uuid4()),
            session_id=session_id,
            customer_id=customer_id,
            role=role,
            content=content,
        )

        def save_message(messages):
            messages.append(message.model_dump(mode="json"))
            return messages

        self.message_store.update(save_message)

        logger.info(
            "Message saved | session_id=%s | customer_id=%s | role=%s",
            session_id,
            customer_id,
            role,
        )

        return message

    def get_history(
        self,
        session_id: str,
        customer_id: str,
    ) -> list[Message]:

        session = self.session_service.get_session(
            session_id,
            customer_id,
        )

        if not session:
            raise ValueError("Session not found")

        messages = self.message_store.read()

        history = [
            Message(**item)
            for item in messages
            if item.get("session_id") == session_id
            and item.get("customer_id") == customer_id
        ]

        return history[-settings.MAX_HISTORY_MESSAGES:]
