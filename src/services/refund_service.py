import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)

REFUND_APPROVAL_LIMIT = Decimal("20000")  # noqa: FURB157


class RefundService:
    def __init__(
        self,
        order_store,
        return_store,
        refund_store,
        approval_store,
        audit_store,
    ):
        self.order_store = order_store
        self.return_store = return_store
        self.refund_store = refund_store
        self.approval_store = approval_store
        self.audit_store = audit_store

    def calculate_refund_amount(
        self,
        order_id: str,
        item_id: str,
        customer_id: str,
    ) -> Decimal | None:
        orders = self.order_store.read()

        order = next(
            (
                item for item in orders
                if item.get("order_id") == order_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        if not order:
            return None

        order_item = next(
            (
                item for item in order.get("items", [])
                if item.get("item_id") == item_id
            ),
            None,
        )

        if not order_item:
            return None

        try:
            price = Decimal(str(order_item["price"]))
            quantity = Decimal(str(order_item["quantity"]))
        except (KeyError, InvalidOperation, ValueError) as exc:
            raise ValueError("Invalid item price or quantity.") from exc

        if price < 0 or quantity <= 0:
            raise ValueError("Invalid item price or quantity.")

        return price * quantity

    def process_refund(
        self,
        return_id: str,
        customer_id: str,
        conversation_id: str,
    ) -> dict:
        returns = self.return_store.read()

        return_request = next(
            (
                item for item in returns
                if item.get("return_id") == return_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        if not return_request:
            return {
                "success": False,
                "message": "Return request not found.",
            }

        if return_request.get("status") != "requested":
            return {
                "success": False,
                "message": "This return request cannot be processed.",
            }

        order_id = return_request["order_id"]
        item_id = return_request["item_id"]

        amount = self.calculate_refund_amount(
            order_id,
            item_id,
            customer_id,
        )

        if amount is None:
            return {
                "success": False,
                "message": "Order or item not found.",
            }

        if amount <= 0:
            return {
                "success": False,
                "message": "Refund amount must be greater than zero.",
            }

        existing_refunds = self.refund_store.read()

        already_refunded = any(
            item.get("order_id") == order_id
            and item.get("item_id") == item_id
            and item.get("customer_id") == customer_id
            for item in existing_refunds
        )

        if already_refunded:
            return {
                "success": False,
                "message": "This item has already been refunded.",
            }

        if amount > REFUND_APPROVAL_LIMIT:
            return self._request_human_approval(
                return_request=return_request,
                amount=amount,
                customer_id=customer_id,
                conversation_id=conversation_id,
            )

        return self._complete_refund(
            return_request=return_request,
            amount=amount,
            customer_id=customer_id,
            conversation_id=conversation_id,
        )

    def get_return_status(
        self,
        return_id: str,
        customer_id: str,
    ) -> dict:
        """Retrieve a return's status, plus any related refund or approval."""
        returns = self.return_store.read()

        return_request = next(
            (
                item for item in returns
                if item.get("return_id") == return_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        if not return_request:
            return {
                "success": False,
                "message": "Return request not found.",
            }

        refunds = self.refund_store.read()
        refund = next(
            (
                item for item in refunds
                if item.get("return_id") == return_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        approvals = self.approval_store.read()
        approval = next(
            (
                item for item in approvals
                if item.get("return_id") == return_id
                and item.get("customer_id") == customer_id
            ),
            None,
        )

        return {
            "success": True,
            "return_id": return_request["return_id"],
            "order_id": return_request["order_id"],
            "item_id": return_request["item_id"],
            "return_status": return_request.get("status"),
            "created_at": return_request.get("created_at"),
            "refund": {
                "refund_id": refund.get("refund_id"),
                "status": refund.get("status"),
                "amount": refund.get("amount"),
                "processed_at": refund.get("processed_at"),
            } if refund else None,
            "approval": {
                "approval_id": approval.get("approval_id"),
                "status": approval.get("status"),
                "amount": approval.get("amount"),
            } if approval else None,
        }

    def _request_human_approval(
        self,
        return_request: dict,
        amount: Decimal,
        customer_id: str,
        conversation_id: str,
    ) -> dict:
        approval = {
            "approval_id": str(uuid.uuid4()),
            "return_id": return_request["return_id"],
            "order_id": return_request["order_id"],
            "item_id": return_request["item_id"],
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "amount": str(amount),
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        result = {"created": False}

        def add_approval(approvals):
            existing = next(
                (
                    item for item in approvals
                    if item.get("return_id") == return_request["return_id"]
                    and item.get("status") == "pending"
                ),
                None,
            )

            if existing:
                return approvals

            approvals.append(approval)
            result["created"] = True
            return approvals

        self.approval_store.update(add_approval)

        if not result["created"]:
            return {
                "success": False,
                "message": "A pending approval already exists.",
            }

        self.return_store.update(
            lambda returns: [
                {
                    **item,
                    "status": "pending_approval",
                }
                if item.get("return_id") == return_request["return_id"]
                and item.get("customer_id") == customer_id
                else item
                for item in returns
            ]
        )

        self._write_audit(
            customer_id=customer_id,
            conversation_id=conversation_id,
            action="refund_approval_requested",
            return_id=return_request["return_id"],
            order_id=return_request["order_id"],
            amount=amount,
        )

        logger.info(
            "Human approval requested | return_id=%s | amount=%s",
            return_request["return_id"],
            amount,
        )

        return {
            "success": True,
            "status": "pending_approval",
            "message": "This refund requires human approval.",
            "amount": str(amount),
        }

    def _complete_refund(
        self,
        return_request: dict,
        amount: Decimal,
        customer_id: str,
        conversation_id: str,
    ) -> dict:
        refund = {
            "refund_id": str(uuid.uuid4()),
            "return_id": return_request["return_id"],
            "order_id": return_request["order_id"],
            "item_id": return_request["item_id"],
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "amount": str(amount),
            "status": "processed",
            "processed_at": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        result = {"created": False}

        def add_refund(refunds):
            existing = next(
                (
                    item for item in refunds
                    if item.get("order_id") == return_request["order_id"]
                    and item.get("item_id") == return_request["item_id"]
                    and item.get("customer_id") == customer_id
                ),
                None,
            )

            if existing:
                return refunds

            refunds.append(refund)
            result["created"] = True
            return refunds

        self.refund_store.update(add_refund)

        if not result["created"]:
            return {
                "success": False,
                "message": "This item has already been refunded.",
            }

        self._update_return_status(
            return_request["return_id"],
            customer_id,
            "refunded",
        )

        self.order_store.update(
            lambda orders: [
                {
                    **order,
                    "items": [
                        {
                            **item,
                            "refund_status": "refunded",
                        }
                        if item.get("item_id") == return_request["item_id"]
                        else item
                        for item in order.get("items", [])
                    ],
                }
                if order.get("order_id") == return_request["order_id"]
                and order.get("customer_id") == customer_id
                else order
                for order in orders
            ]
        )

        self._write_audit(
            customer_id=customer_id,
            conversation_id=conversation_id,
            action="refund_processed",
            return_id=return_request["return_id"],
            order_id=return_request["order_id"],
            amount=amount,
        )

        logger.info(
            "Refund processed | return_id=%s | amount=%s",
            return_request["return_id"],
            amount,
        )

        return {
            "success": True,
            "status": "processed",
            "message": "Refund processed successfully.",
            "amount": str(amount),
            "refund_id": refund["refund_id"],
        }

    def _update_return_status(
        self,
        return_id: str,
        customer_id: str,
        status: str,
    ) -> None:
        self.return_store.update(
            lambda returns: [
                {
                    **item,
                    "status": status,
                }
                if item.get("return_id") == return_id
                and item.get("customer_id") == customer_id
                else item
                for item in returns
            ]
        )

    def _write_audit(
        self,
        customer_id: str,
        conversation_id: str,
        action: str,
        return_id: str,
        order_id: str,
        amount: Decimal,
    ) -> None:
        audit_log = {
            "audit_id": str(uuid.uuid4()),
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "action": action,
            "return_id": return_id,
            "order_id": order_id,
            "amount": str(amount),
            "timestamp": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        self.audit_store.update(
            lambda logs: logs + [audit_log]
        )
