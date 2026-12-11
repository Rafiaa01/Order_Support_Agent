import logging
import secrets

from fastapi import Header, HTTPException, Request, status

from src.auth.config import settings

logger = logging.getLogger(__name__)


async def get_current_customer(
    request: Request,
    api_key: str | None = Header(
        default=None,
        alias=settings.CUSTOMER_API_KEY_HEADER,
    ),
) -> dict:
    """
    Authenticate a customer using their API key.

    Customer identity is obtained from the stored API key,
    never from the request body.
    """

    if not api_key:
        logger.warning("Authentication failed: API key missing")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is required",
        )

    api_key_store = request.app.state.api_key_store
    customer_store = request.app.state.customer_store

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

    if not matched_key:
        logger.warning("Authentication failed: invalid API key")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    if not matched_key.get("is_active", False):
        logger.warning(
            "Authentication failed: inactive customer key"
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is inactive",
        )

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
        logger.warning(
            "Authentication failed: customer unavailable | customer_id=%s",
            customer_id,
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer account is inactive or unavailable",
        )

    logger.info(
        "Customer authenticated successfully | customer_id=%s",
        customer_id,
    )

    return customer