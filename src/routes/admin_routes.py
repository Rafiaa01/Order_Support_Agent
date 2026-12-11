import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from src.auth.admin_api_auth import get_current_admin
from src.services.approval_services import ApprovalService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/approvals",
    tags=["Admin Approvals"],
)


class RejectRefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(
        min_length=5,
        max_length=500,
        description="Reason for rejecting the refund request.",
    )


def get_approval_service(request: Request) -> ApprovalService:
    return ApprovalService(
        approval_store=request.app.state.approval_store,
        return_store=request.app.state.return_store,
        refund_store=request.app.state.refund_store,
        order_store=request.app.state.order_store,
        audit_store=request.app.state.audit_store,
    )


def get_pending_approval(
    request: Request,
    approval_id: str,
) -> dict:
    approvals = request.app.state.approval_store.read()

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
        raise HTTPException(
            status_code=404,
            detail="Pending approval not found.",
        )

    # Use the original customer conversation for audit traceability.
    if not approval.get("conversation_id"):
        raise HTTPException(
            status_code=409,
            detail="Approval record has no originating conversation ID.",
        )

    return approval


@router.get("/pending")
def list_pending_approvals(
    request: Request,
    admin: dict = Depends(get_current_admin),  # noqa: B008
):
    service = get_approval_service(request)
    approvals = service.list_pending_approvals()

    return {
        "success": True,
        "count": len(approvals),
        "approvals": approvals,
    }


@router.post("/{approval_id}/approve")
def approve_refund(
    approval_id: str,
    request: Request,
    admin: dict = Depends(get_current_admin),  # noqa: B008
):
    approval = get_pending_approval(request, approval_id)
    service = get_approval_service(request)

    result = service.approve_refund(
        approval_id=approval_id,
        admin_id=admin["admin_id"],
        conversation_id=approval["conversation_id"],
    )

    if not result.get("success"):
        logger.warning(
            "Admin refund approval failed | approval_id=%s | admin_id=%s",
            approval_id,
            admin["admin_id"],
        )
        raise HTTPException(
            status_code=409,
            detail=result.get("message", "Unable to approve refund."),
        )

    logger.info(
        "Admin approved refund | approval_id=%s | admin_id=%s",
        approval_id,
        admin["admin_id"],
    )

    return {
        **result,
        "approval_id": approval_id,
        "admin_id": admin["admin_id"],
    }


@router.post("/{approval_id}/reject")
def reject_refund(
    approval_id: str,
    payload: RejectRefundRequest,
    request: Request,
    admin: dict = Depends(get_current_admin),  # noqa: B008
):
    approval = get_pending_approval(request, approval_id)
    service = get_approval_service(request)

    result = service.reject_refund(
        approval_id=approval_id,
        admin_id=admin["admin_id"],
        conversation_id=approval["conversation_id"],
        reason=payload.reason,
    )

    if not result.get("success"):
        logger.warning(
            "Admin refund rejection failed | approval_id=%s | admin_id=%s",
            approval_id,
            admin["admin_id"],
        )
        raise HTTPException(
            status_code=409,
            detail=result.get("message", "Unable to reject refund."),
        )

    logger.info(
        "Admin rejected refund | approval_id=%s | admin_id=%s",
        approval_id,
        admin["admin_id"],
    )

    return {
        **result,
        "approval_id": approval_id,
        "admin_id": admin["admin_id"],
    }
