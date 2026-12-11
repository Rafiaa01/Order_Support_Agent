
from mcp.server.mcpserver import Context

from src.mcp_server.mcp_auth import (
    get_authenticated_customer,
    get_conversation_id,
)
from src.services.refund_service import RefundService
from src.storage.store_initalization import create_stores

stores = create_stores()

order_store = stores["order_store"]
return_store = stores["return_store"]
refund_store = stores["refund_store"]
approval_store = stores["approval_store"]
audit_store = stores["audit_store"]


refund_service = RefundService(
    order_store=order_store,
    return_store=return_store,
    refund_store=refund_store,
    approval_store=approval_store,
    audit_store=audit_store,
)


def register_refund_tools(mcp):
    @mcp.tool()
    def process_my_refund(
        return_id: str,
        ctx: Context,
    ) -> dict:
        """
        Process a refund or request human approval when required.
        """

        customer = get_authenticated_customer(ctx)
        conversation_id = get_conversation_id(ctx)
    
        return refund_service.process_refund(
            return_id=return_id,
            customer_id=customer["customer_id"],
            conversation_id=conversation_id,
        )
    
    @mcp.tool()
    def get_my_return_status(
        return_id: str,
        ctx: Context,
    ) -> dict:
        """
        Get the return and refund status for the authenticated customer.
        """

        customer = get_authenticated_customer(ctx)

        return refund_service.get_return_status(
            return_id=return_id,
            customer_id=customer["customer_id"],
        )
