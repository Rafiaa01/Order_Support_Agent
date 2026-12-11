
import secrets

from mcp.server.mcpserver import Context

from src.auth.config import settings
from src.storage.store_initalization import create_stores

stores = create_stores()

api_key_store = stores["api_key_store"]
customer_store = stores["customer_store"]


def get_authenticated_customer(ctx: Context) -> dict:
    headers = ctx.headers or {}

    api_key = headers.get(
        settings.CUSTOMER_API_KEY_HEADER.lower()
    )

    if not api_key:
        raise PermissionError("API key is required.")

    stored_keys = api_key_store.read()

    matched_key = next(
        (
            item
            for item in stored_keys
            if secrets.compare_digest(
                str(item.get("api_key", "")),
                api_key,
            )
        ),
        None,
    )

    if not matched_key or not matched_key.get("is_active", False):
        raise PermissionError("Invalid or inactive API key.")

    customer_id = matched_key.get("customer_id")

    customers = customer_store.read()

    customer = next(
        (
            item
            for item in customers
            if item.get("customer_id") == customer_id
            and item.get("status") == "active"
        ),
        None,
    )

    if not customer:
        raise PermissionError("Customer account is unavailable.")

    return customer


def get_conversation_id(ctx: Context) -> str:
    headers = ctx.headers or {}

    conversation_id = headers.get("x-conversation-id")

    if not conversation_id:
        raise ValueError("Conversation ID is required.")

    return conversation_id
