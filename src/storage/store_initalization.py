
from fastapi import FastAPI

from src.auth.config import settings
from src.storage.json_store import JSONStore


def create_stores() -> dict:
    return {
        "api_key_store": JSONStore(
            settings.data_path / "api_keys.json",
            default_factory=list,
        ),
        "admin_api_key_store": JSONStore(
            settings.data_path / "admin_api.json",
            default_factory=list,
        ),
        "customer_store": JSONStore(
            settings.data_path / "customers.json",
            default_factory=list,
        ),
        "session_store": JSONStore(
            settings.data_path / "sessions.json",
            default_factory=list,
        ),
        "order_store": JSONStore(
            settings.data_path / "orders.json",
            default_factory=list,
        ),
        "audit_store": JSONStore(
            settings.data_path / "audit_logs.json",
            default_factory=list,
        ),
        "return_store": JSONStore(
            settings.data_path / "returns.json",
            default_factory=list,
        ),
        "refund_store": JSONStore(
            settings.data_path / "refunds.json",
            default_factory=list,
        ),
        "approval_store": JSONStore(
            settings.data_path / "approvals.json",
            default_factory=list,
        ),
        "message_store": JSONStore(
            settings.data_path / "messages.json",
            default_factory=list,
        ),
    }


def initialize_stores(app: FastAPI) -> None:
    stores = create_stores()

    for name, store in stores.items():
        setattr(app.state, name, store)
