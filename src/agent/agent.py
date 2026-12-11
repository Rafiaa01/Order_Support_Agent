
from agents import Agent

from src.agent.guardrails import (
    customer_input_guardrail,
    customer_output_guardrail,
)
from src.auth.config import settings
from src.prompt.system_prompt import ORDER_SUPPORT_SYSTEM_PROMPT


def create_order_support_agent(mcp_server) -> Agent:
    return Agent(
        name="Order Support Agent",
        instructions=ORDER_SUPPORT_SYSTEM_PROMPT,
        model=settings.MODEL_NAME,
        mcp_servers=[mcp_server],
        input_guardrails=[
            customer_input_guardrail,
        ],
        output_guardrails=[
            customer_output_guardrail,
        ],
    )
