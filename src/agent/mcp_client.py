
from agents.mcp import MCPServerStreamableHttp

from src.agent.guardrails import (
    customer_tool_input_guardrail,
    customer_tool_output_guardrail,
)
from src.auth.config import settings


def create_customer_mcp_server(
    api_key: str,
    conversation_id: str,
) -> MCPServerStreamableHttp:
    """
    Create an authenticated, customer-specific MCP connection.
    """

    if not api_key:
        raise ValueError("Customer API key is required.")

    if not conversation_id:
        raise ValueError("Conversation ID is required.")

    return MCPServerStreamableHttp(
        name="Order Support MCP",
        params={
            "url": settings.MCP_SERVER_URL,
            "headers": {
                settings.CUSTOMER_API_KEY_HEADER: api_key,
                "X-Conversation-ID": conversation_id,
            },
            "timeout": 10,
        },
        cache_tools_list=True,
        tool_input_guardrails=[
            customer_tool_input_guardrail,
        ],
        tool_output_guardrails=[
            customer_tool_output_guardrail,
        ],
    )
