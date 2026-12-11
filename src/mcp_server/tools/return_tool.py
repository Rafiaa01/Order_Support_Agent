from mcp.server.mcpserver import Context


def register_return_tools(
    mcp,
    return_service,
    get_authenticated_customer,
    get_conversation_id,
):
    @mcp.tool()
    def check_return_eligibility(
        order_id: str,
        item_id: str,
        ctx: Context,
    ) -> dict:
        """Check whether an item is eligible for return."""

        customer = get_authenticated_customer(ctx)

        return return_service.check_return_eligibility(
            order_id=order_id,
            item_id=item_id,
            customer_id=customer["customer_id"],
        )

    @mcp.tool()
    def request_my_return(
        order_id: str,
        item_id: str,
        ctx: Context,
    ) -> dict:
        """Create a return request for an eligible item."""

        customer = get_authenticated_customer(ctx)
        conversation_id = get_conversation_id(ctx)

        return return_service.request_return(
            order_id=order_id,
            item_id=item_id,
            customer_id=customer["customer_id"],
            conversation_id=conversation_id,
        )
