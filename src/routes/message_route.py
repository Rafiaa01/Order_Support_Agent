import logging

from agents import Runner
from agents.exceptions import (
    InputGuardrailTripwireTriggered,
    OutputGuardrailTripwireTriggered,
    ToolInputGuardrailTripwireTriggered,
    ToolOutputGuardrailTripwireTriggered,
)
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from src.agent.agent import create_order_support_agent
from src.agent.mcp_client import create_customer_mcp_server
from src.auth.authentication import get_current_customer
from src.auth.config import settings
from src.services.message_services import MessageService
from src.services.session_services import SessionService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Conversation History"])


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    message: str = Field(
        min_length=1,
        max_length=4000,
        description="Message sent by the customer.",
    )


def get_message_service(request: Request) -> MessageService:
    session_service = SessionService(request.app.state.session_store)

    return MessageService(
        message_store=request.app.state.message_store,
        session_service=session_service,
    )


@router.get("/sessions/{session_id}/history")
def get_conversation_history(
    session_id: str,
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    service = get_message_service(request)

    try:
        return service.get_history(
            session_id=session_id,
            customer_id=customer["customer_id"],
        )
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        )


@router.post("/sessions/{session_id}/chat")
async def chat_with_agent(
    session_id: str,
    payload: ChatRequest,
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    customer_id = customer["customer_id"]

    # Get the authenticated API key from the request.
    # Authentication has already been performed by get_current_customer.
    api_key = request.headers.get(settings.CUSTOMER_API_KEY_HEADER)

    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="Customer authentication required.",
        )

    message_service = get_message_service(request)

    # Verify that the session belongs to this customer.
    try:
        previous_history = message_service.get_history(
            session_id=session_id,
            customer_id=customer_id,
        )
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Session not found.",
        )

    # Keep the configured maximum history size, including the new message.
    history_limit = max(settings.MAX_HISTORY_MESSAGES - 1, 0)

    previous_history = previous_history[-history_limit:] if history_limit else []

    # Only pass valid conversation roles to the agent.
    agent_input = [
        {
            "role": message.role,
            "content": message.content,
        }
        for message in previous_history
        if message.role in {"user", "assistant"}
    ]

    current_message = payload.message

    # Persist the customer's message.
    message_service.add_message(
        session_id=session_id,
        customer_id=customer_id,
        role="user",
        content=current_message,
    )

    # Add the current message to the agent input.
    agent_input.append(
        {
            "role": "user",
            "content": current_message,
        }
    )

    logger.info(
        "Customer chat started | customer_id=%s | session_id=%s",
        customer_id,
        session_id,
    )

    # Create an authenticated MCP connection.
    mcp_server = create_customer_mcp_server(
        api_key=api_key,
        conversation_id=session_id,
    )

    try:
        async with mcp_server:
            agent = create_order_support_agent(mcp_server)

            result = await Runner.run(
                agent,
                input=agent_input,
                max_turns=10,
            )

            assistant_response = str(result.final_output)

        # Persist the assistant's response.
        assistant_message = message_service.add_message(
            session_id=session_id,
            customer_id=customer_id,
            role="assistant",
            content=assistant_response,
        )

        logger.info(
            "Customer chat completed | customer_id=%s | session_id=%s",
            customer_id,
            session_id,
        )

        return {
            "success": True,
            "session_id": session_id,
            "message_id": assistant_message.message_id,
            "response": assistant_message.content,
            "created_at": assistant_message.created_at,
        }

    except InputGuardrailTripwireTriggered:
        logger.warning(
            "Customer input blocked by guardrail | customer_id=%s",
            customer_id,
        )
        raise HTTPException(
            status_code=400,
            detail="Your message was blocked by the safety checks.",
        )

    except ToolInputGuardrailTripwireTriggered:
        logger.warning(
            "Tool input blocked by guardrail | customer_id=%s",
            customer_id,
        )
        raise HTTPException(
            status_code=400,
            detail="The requested operation was blocked by a security check.",
        )

    except (
        OutputGuardrailTripwireTriggered,
        ToolOutputGuardrailTripwireTriggered,
    ):
        logger.warning(
            "Agent output blocked by guardrail | customer_id=%s",
            customer_id,
        )
        raise HTTPException(
            status_code=502,
            detail="The assistant response could not pass safety checks.",
        )

    except Exception:
        logger.exception(
            "Agent execution failed | customer_id=%s | session_id=%s",
            customer_id,
            session_id,
        )
        raise HTTPException(
            status_code=502,
            detail="The support assistant is temporarily unavailable.",
        )
@router.post("/chat")
async def start_new_conversation(
    payload: ChatRequest,
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    # Automatically create a session for the authenticated customer.
    session_service = SessionService(
        request.app.state.session_store
    )

    session = session_service.create_session(
        customer_id=customer["customer_id"]
    )

    # Reuse the existing chat implementation.
    result = await chat_with_agent(
        session_id=session.session_id,
        payload=payload,
        request=request,
        customer=customer,
    )

    result["new_session"] = True

    return result