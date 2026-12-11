
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class OrderService:
    def __init__(self, order_store, audit_store):
        self.order_store = order_store
        self.audit_store = audit_store

    def get_order(
        self,
        order_id: str,
        customer_id: str,
    ) -> dict | None:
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

        return order

    def list_orders(self, customer_id: str) -> list[dict]:
        orders = self.order_store.read()

        return [
            order
            for order in orders
            if order.get("customer_id") == customer_id
        ]

    def get_order_status(
        self,
        order_id: str,
        customer_id: str,
    ) -> dict | None:
        order = self.get_order(order_id, customer_id)

        if not order:
            return None

        return {
            "order_id": order["order_id"],
            "order_status": order["order_status"],
            "created_at": order.get("created_at"),
            "delivered_at": order.get("delivered_at"),
        }

    def cancel_order(
        self,
        order_id: str,
        customer_id: str,
        conversation_id: str,
    ) -> dict:
        result = {"cancelled": False, "message": ""}

        def update_orders(orders):
            for order in orders:
                if (
                    order.get("order_id") == order_id
                    and order.get("customer_id") == customer_id
                ):
                    if order.get("order_status") not in {
                        "pending",
                        "processing",
                    }:
                        result["message"] = (
                            "This order can no longer be cancelled."
                        )
                        return orders

                    order["order_status"] = "cancelled"
                    result["cancelled"] = True
                    result["message"] = "Order cancelled successfully."
                    return orders

            result["message"] = "Order not found."
            return orders

        self.order_store.update(update_orders)

        if result["cancelled"]:
            audit_log = {
                "audit_id": str(uuid.uuid4()),
                "customer_id": customer_id,
                "conversation_id": conversation_id,
                "action": "order_cancelled",
                "order_id": order_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
            }

            self.audit_store.update(
                lambda logs: logs + [audit_log]
            )

            logger.info(
                "Order cancelled | order_id=%s | customer_id=%s",
                order_id,
                customer_id,
            )

        return result
