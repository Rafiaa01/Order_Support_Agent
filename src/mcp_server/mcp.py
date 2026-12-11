
import logging

from mcp.server.mcpserver import MCPServer

from src.mcp_server.mcp_auth import (
    get_authenticated_customer,
    get_conversation_id,
)
from src.mcp_server.tools.order_tool import register_order_tools
from src.mcp_server.tools.refund_tool import register_refund_tools
from src.mcp_server.tools.return_tool import register_return_tools
from src.services.order_services import OrderService
from src.services.return_service import ReturnService
from src.storage.store_initalization import create_stores

logger = logging.getLogger(__name__)

# Initialize MCP server
mcp = MCPServer("Order Support MCP")

# Initialize JSON stores
stores = create_stores()

# Initialize services
order_service = OrderService(
    stores["order_store"],
    stores["audit_store"],
)

return_service = ReturnService(
    stores["order_store"],
    stores["return_store"],
    stores["audit_store"],
)

# Register order tools
register_order_tools(
    mcp=mcp,
    order_service=order_service,
    get_authenticated_customer=get_authenticated_customer,
    get_conversation_id=get_conversation_id,
)

# Register return tools
register_return_tools(
    mcp=mcp,
    return_service=return_service,
    get_authenticated_customer=get_authenticated_customer,
    get_conversation_id=get_conversation_id,
)

# Register refund tools
register_refund_tools(mcp)


if __name__ == "__main__":
    logger.info("Starting Order Support MCP server")

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001,
    )
