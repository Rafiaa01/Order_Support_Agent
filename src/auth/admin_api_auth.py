
import logging
import secrets

from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)


def get_current_admin(request: Request) -> dict:
    admin_api_key = request.headers.get("X-Admin-API-Key")

    if not admin_api_key:
        logger.warning("Admin authentication failed: API key missing")
        raise HTTPException(
            status_code=401,
            detail="Admin API key is required.",
        )

    admin_store = request.app.state.admin_api_key_store
    admins = admin_store.read()

    matched_admin = next(
        (
            admin
            for admin in admins
            if secrets.compare_digest(
                str(admin.get("api_key", "")),
                admin_api_key,
            )
        ),
        None,
    )

    if not matched_admin or not matched_admin.get("is_active", False):
        logger.warning("Admin authentication failed: invalid API key")
        raise HTTPException(
            status_code=401,
            detail="Invalid or inactive admin API key.",
        )

    admin_id = matched_admin.get("admin_id")

    if not admin_id:
        logger.error("Admin record has no admin_id")
        raise HTTPException(
            status_code=500,
            detail="Invalid admin configuration.",
        )

    logger.info(
        "Admin authenticated successfully | admin_id=%s",
        admin_id,
    )

    return {
        "admin_id": admin_id,
    }
