from mcp.server.mcpserver import Context


def register_order_tools(
    mcp,
    order_service,
    get_authenticated_customer,
    get_conversation_id,
):
    @mcp.tool()
    def list_my_orders(ctx: Context) -> list[dict]:
        """List orders belonging to the authenticated customer."""

        customer = get_authenticated_customer(ctx)

        orders = order_service.list_orders(customer["customer_id"])

        return [
            {
                "order_id": order["order_id"],
                "order_status": order["order_status"],
                "created_at": order.get("created_at"),
                "delivered_at": order.get("delivered_at"),
                "items": [
                    {
                        "item_id": item["item_id"],
                        "product_name": item["product_name"],
                        "quantity": item["quantity"],
                        "price": item["price"],
                    }
                    for item in order.get("items", [])
                ],
            }
            for order in orders
        ]

    @mcp.tool()
    def get_order_status(
        order_id: str,
        ctx: Context,
    ) -> dict:
        """Get the status of an order owned by the customer."""

        customer = get_authenticated_customer(ctx)

        result = order_service.get_order_status(
            order_id,
            customer["customer_id"],
        )

        if not result:
            return {
                "success": False,
                "message": "Order not found.",
            }

        return {
            "success": True,
            "order": result,
        }

    @mcp.tool()
    def cancel_my_order(
        order_id: str,
        ctx: Context,
    ) -> dict:
        """Cancel an eligible customer order."""

        customer = get_authenticated_customer(ctx)
        conversation_id = get_conversation_id(ctx)

        return order_service.cancel_order(
            order_id=order_id,
            customer_id=customer["customer_id"],
            conversation_id=conversation_id,
        )
