import asyncio

from src.agent.mcp_client import create_customer_mcp_server


async def main():
    mcp_server = create_customer_mcp_server(
        api_key="cust_key_001",
        conversation_id="test-conversation-001",
    )

    try:
        async with mcp_server:
            tools = await mcp_server.list_tools()

            print("MCP connection successful!")
            print("Discovered tools:", len(tools))

            for tool in tools:
                print("-", tool.name)

    finally:
        await mcp_server.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
