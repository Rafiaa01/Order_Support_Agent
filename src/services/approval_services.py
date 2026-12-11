import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal

logger = logging.getLogger(__name__)


class ApprovalService:
    def __init__(
        self,
        approval_store,
        return_store,
        refund_store,
        order_store,
        audit_store,
    ):
        self.approval_store = approval_store
        self.return_store = return_store
        self.refund_store = refund_store
        self.order_store = order_store
        self.audit_store = audit_store

    def list_pending_approvals(self) -> list[dict]:
        approvals = self.approval_store.read()

        return [
            approval for approval in approvals if approval.get("status") == "pending"
        ]

    def approve_refund(
        self,
        approval_id: str,
        admin_id: str,
        conversation_id: str,
    ) -> dict:
        approvals = self.approval_store.read()

        approval = next(
            (
                item
                for item in approvals
                if item.get("approval_id") == approval_id
                and item.get("status") == "pending"
            ),
            None,
        )

        if not approval:
            return {
                "success": False,
                "message": "Pending approval not found.",
            }

        return_request = next(
            (
                item
                for item in self.return_store.read()
                if item.get("return_id") == approval.get("return_id")
                and item.get("customer_id") == approval.get("customer_id")
                and item.get("status") == "pending_approval"
            ),
            None,
        )

        if not return_request:
            return {
                "success": False,
                "message": "Associated return request is unavailable.",
            }

        amount = Decimal(approval["amount"])

        if amount <= Decimal("20000"):  # noqa: FURB157
            return {
                "success": False,
                "message": "This approval does not meet the high-value refund threshold.",
            }

        result = {"approved": False}

        def update_approvals(items):
            for item in items:
                if (
                    item.get("approval_id") == approval_id
                    and item.get("status") == "pending"
                ):
                    item["status"] = "approved"
                    item["admin_id"] = admin_id
                    item["reviewed_at"] = datetime.now(timezone.utc).isoformat()  # noqa: UP017
                    result["approved"] = True
                    break

            return items

        self.approval_store.update(update_approvals)

        if not result["approved"]:
            return {
                "success": False,
                "message": "Approval has already been reviewed.",
            }

        refund = {
            "refund_id": str(uuid.uuid4()),
            "return_id": approval["return_id"],
            "order_id": approval["order_id"],
            "item_id": approval["item_id"],
            "customer_id": approval["customer_id"],
            "conversation_id": approval["conversation_id"],
            "amount": str(amount),
            "status": "processed",
            "approved_by": admin_id,
            "processed_at": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        refund_result = {"created": False}

        def add_refund(refunds):
            existing = next(
                (
                    item
                    for item in refunds
                    if item.get("order_id") == approval["order_id"]
                    and item.get("item_id") == approval["item_id"]
                    and item.get("customer_id") == approval["customer_id"]
                ),
                None,
            )

            if existing:
                return refunds

            refunds.append(refund)
            refund_result["created"] = True
            return refunds

        self.refund_store.update(add_refund)

        if not refund_result["created"]:
            return {
                "success": False,
                "message": "A refund already exists for this item. Manual review is required.",
            }

        self.return_store.update(
            lambda returns: [
                {
                    **item,
                    "status": "refunded",
                }
                if item.get("return_id") == approval["return_id"]
                and item.get("customer_id") == approval["customer_id"]
                else item
                for item in returns
            ]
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
                        if item.get("item_id") == approval["item_id"]
                        else item
                        for item in order.get("items", [])
                    ],
                }
                if order.get("order_id") == approval["order_id"]
                and order.get("customer_id") == approval["customer_id"]
                else order
                for order in orders
            ]
        )

        self._write_audit(
            approval=approval,
            admin_id=admin_id,
            conversation_id=conversation_id,
            action="refund_approved",
        )

        logger.info(
            "Refund approved | approval_id=%s | admin_id=%s",
            approval_id,
            admin_id,
        )

        return {
            "success": True,
            "status": "approved",
            "message": "Refund approved and recorded as processed.",
            "refund_id": refund["refund_id"],
            "amount": str(amount),
        }

    def reject_refund(
        self,
        approval_id: str,
        admin_id: str,
        conversation_id: str,
        reason: str,
    ) -> dict:
        result = {"rejected": False}
        approval_data = {}

        def update_approvals(approvals):
            for approval in approvals:
                if (
                    approval.get("approval_id") == approval_id
                    and approval.get("status") == "pending"
                ):
                    approval["status"] = "rejected"
                    approval["admin_id"] = admin_id
                    approval["reason"] = reason
                    approval["reviewed_at"] = datetime.now(timezone.utc).isoformat()  # noqa: UP017

                    approval_data.update(approval)
                    result["rejected"] = True
                    break

            return approvals

        self.approval_store.update(update_approvals)

        if not result["rejected"]:
            return {
                "success": False,
                "message": "Pending approval not found.",
            }

        self.return_store.update(
            lambda returns: [
                {
                    **item,
                    "status": "rejected",
                }
                if item.get("return_id") == approval_data.get("return_id")
                and item.get("customer_id") == approval_data.get("customer_id")
                else item
                for item in returns
            ]
        )

        self._write_audit(
            approval=approval_data,
            admin_id=admin_id,
            conversation_id=conversation_id,
            action="refund_rejected",
            reason=reason,
        )

        logger.info(
            "Refund rejected | approval_id=%s | admin_id=%s",
            approval_id,
            admin_id,
        )

        return {
            "success": True,
            "status": "rejected",
            "message": "Refund request rejected.",
        }

    def _write_audit(
        self,
        approval: dict,
        admin_id: str,
        conversation_id: str,
        action: str,
        reason: str | None = None,
    ) -> None:
        audit_log = {
            "audit_id": str(uuid.uuid4()),
            "customer_id": approval["customer_id"],
            "admin_id": admin_id,
            "conversation_id": conversation_id,
            "action": action,
            "approval_id": approval["approval_id"],
            "return_id": approval["return_id"],
            "order_id": approval["order_id"],
            "amount": approval["amount"],
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),  # noqa: UP017
        }

        self.audit_store.update(lambda logs: logs + [audit_log])
