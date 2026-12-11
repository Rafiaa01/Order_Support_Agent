import logging
import uuid
from datetime import datetime, timezone

from src.models.session import Session

logger = logging.getLogger(__name__)


class SessionService:
    def __init__(self, session_store):
        self.session_store = session_store

    def create_session(self, customer_id: str) -> Session:
        session = Session(
            session_id=str(uuid.uuid4()),
            customer_id=customer_id,
        )

        def add_session(sessions):
            sessions.append(session.model_dump(mode="json"))
            return sessions

        self.session_store.update(add_session)

        logger.info(
            "Session created | customer_id=%s | session_id=%s",
            customer_id,
            session.session_id,
        )

        return session

    def list_sessions(self, customer_id: str) -> list[Session]:
        sessions = self.session_store.read()

        return [
            Session(**item)
            for item in sessions
            if item.get("customer_id") == customer_id
            and item.get("is_active", True)
        ]

    def get_session(
        self,
        session_id: str,
        customer_id: str,
    ) -> Session | None:
        sessions = self.session_store.read()

        for item in sessions:
            if (
                item.get("session_id") == session_id
                and item.get("customer_id") == customer_id
                and item.get("is_active", True)
            ):
                return Session(**item)

        return None

    def delete_session(
        self,
        session_id: str,
        customer_id: str,
    ) -> bool:
        def deactivate(sessions):
            for item in sessions:
                if (
                    item.get("session_id") == session_id
                    and item.get("customer_id") == customer_id
                    and item.get("is_active", True)
                ):
                    item["is_active"] = False
                    item["updated_at"] = datetime.now(
                        timezone.utc  # noqa: UP017
                    ).isoformat()
                    return sessions, True

            return sessions, False

        result = {"deleted": False}

        def update_sessions(sessions):
            updated, deleted = deactivate(sessions)
            result["deleted"] = deleted
            return updated

        self.session_store.update(update_sessions)

        if result["deleted"]:
            logger.info(
                "Session deactivated | customer_id=%s | session_id=%s",
                customer_id,
                session_id,
            )

        return result["deleted"]