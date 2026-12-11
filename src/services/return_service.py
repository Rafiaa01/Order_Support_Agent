import logging
import uuid
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

RETURN_WINDOW_DAYS = 14


class ReturnService:
    def __init__(self, order_store, return_store, audit_store):
        self.order_store = order_store
        self.return_store = return_store
        self.audit_store = audit_store

    def check_return_eligibility(
        self,
        order_id: str,
        item_id: str,
        customer_id: str,
    ) -> dict:
        orders = self.order_store.read()

        order = next(
            (
                item
                for item in orders
                if item.get("order_id") == order_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        if not order:
            return {"eligible": False, "message": "Order not found."}

        if order.get("order_status") != "delivered":
            return {
                "eligible": False,
                "message": "Only delivered orders can be returned.",
            }

        order_item = next(
            (item for item in order.get("items", []) if item.get("item_id") == item_id),
            None,
        )

        if not order_item:
            return {"eligible": False, "message": "Item not found."}

        if order_item.get("is_final_sale", False):
            return {
                "eligible": False,
                "message": "Final-sale items cannot be returned.",
            }

        if order_item.get("refund_status", "none") != "none":
            return {
                "eligible": False,
                "message": "This item has already been refunded.",
            }

        existing_returns = self.return_store.read()

        existing = next(
            (
                item
                for item in existing_returns
                if item.get("order_id") == order_id
                and item.get("item_id") == item_id
                and item.get("customer_id") == customer_id
                and item.get("status") != "rejected"
            ),
            None,
        )

        if existing:
            return {
                "eligible": False,
                "message": "A return request already exists for this item.",
            }

        delivered_at = datetime.fromisoformat(
            order["delivered_at"].replace("Z", "+00:00")  # noqa: FURB162
        )

        if delivered_at.tzinfo is None:
            delivered_at = delivered_at.replace(tzinfo=timezone.utc)  # noqa: UP017

        deadline = delivered_at + timedelta(days=RETURN_WINDOW_DAYS)

        if datetime.now(timezone.utc) > deadline:  # noqa: UP017
            return {
                "eligible": False,
                "message": "The 14-day return window has expired.",
            }

        return {
            "eligible": True,
            "message": "This item is eligible for return.",
        }

    def request_return(
        self,
        order_id: str,
        item_id: str,
        customer_id: str,
        conversation_id: str,
    ) -> dict:
        eligibility = self.check_return_eligibility(
            order_id,
            item_id,
            customer_id,
        )

        if not eligibility["eligible"]:
            return {
                "success": False,
                "message": eligibility["message"],
            }

        return_request = {
            "return_id": str(uuid.uuid4()),
            "order_id": order_id,
            "item_id": item_id,
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "status": "requested",
            "created_at": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        result = {"created": False}

        def add_return(returns):
            existing = next(
                (
                    item
                    for item in returns
                    if item.get("order_id") == order_id
                    and item.get("item_id") == item_id
                    and item.get("customer_id") == customer_id
                    and item.get("status") != "rejected"
                ),
                None,
            )

            if existing:
                return returns

            returns.append(return_request)
            result["created"] = True
            return returns

        self.return_store.update(add_return)

        if not result["created"]:
            return {
                "success": False,
                "message": "A return request already exists.",
            }

        audit_log = {
            "audit_id": str(uuid.uuid4()),
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "action": "return_requested",
            "return_id": return_request["return_id"],
            "order_id": order_id,
            "item_id": item_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        self.audit_store.update(lambda logs: logs + [audit_log])

        logger.info(
            "Return requested | return_id=%s | customer_id=%s",
            return_request["return_id"],
            customer_id,
        )

        return {
            "success": True,
            "message": "Return request created successfully.",
            "return": return_request,
        }
