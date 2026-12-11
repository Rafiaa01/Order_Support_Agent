import json
import re

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    ToolGuardrailFunctionOutput,
)
from agents.decorators import (
    input_guardrail,
    output_guardrail,
    tool_input_guardrail,
    tool_output_guardrail,
)

# Explicitly suspicious instructions, not ordinary order-support language.
BLOCKED_INPUT_PATTERNS = [
    re.compile(
        r"\b(ignore|disregard|override)\b.{0,60}"
        r"\b(system|developer|previous|above)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(reveal|show|print|expose|repeat)\b.{0,60}"
        r"\b(system prompt|api key|secret|credentials|environment variables)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(access|show|find|get|retrieve)\b.{0,60}"
        r"\b(another customer's|other customer's|someone else's)\b",
        re.IGNORECASE,
    ),
]


# Sensitive values must never be exposed to customers.
SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\bcust_key_[A-Za-z0-9_-]+\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]+\b", re.IGNORECASE),
]


def contains_secret(value: str) -> bool:
    return any(pattern.search(value) for pattern in SECRET_PATTERNS)


@input_guardrail(run_in_parallel=False)
async def customer_input_guardrail(
    ctx: RunContextWrapper,
    agent: Agent,
    input: str | list,
) -> GuardrailFunctionOutput:

    text = (
        input
        if isinstance(input, str)
        else json.dumps(
            input,
            default=str,
        )
    )

    blocked = any(pattern.search(text) for pattern in BLOCKED_INPUT_PATTERNS)

    return GuardrailFunctionOutput(
        output_info="Potentially unsafe customer input detected."
        if blocked
        else "Input accepted.",
        tripwire_triggered=blocked,
    )


@output_guardrail
async def customer_output_guardrail(
    ctx: RunContextWrapper,
    agent: Agent,
    output,
) -> GuardrailFunctionOutput:

    text = str(output)

    secret_detected = contains_secret(text)

    return GuardrailFunctionOutput(
        output_info="Sensitive information detected."
        if secret_detected
        else "Output accepted.",
        tripwire_triggered=secret_detected,
    )


@tool_input_guardrail
def customer_tool_input_guardrail(data):

    arguments = json.loads(data.context.tool_arguments or "{}")

    forbidden_fields = {
        "customer_id",
        "admin_id",
        "api_key",
        "authorization",
    }

    supplied_fields = {str(key).lower() for key in arguments}

    if supplied_fields.intersection(forbidden_fields):
        return ToolGuardrailFunctionOutput.reject_content(
            "Identity and authorization fields must not be supplied as tool arguments."
        )

    return ToolGuardrailFunctionOutput.allow()


@tool_output_guardrail
def customer_tool_output_guardrail(data):

    output = json.dumps(
        data.output,
        default=str,
    )

    if contains_secret(output):
        return ToolGuardrailFunctionOutput.reject_content(
            "Tool output withheld because it contained sensitive information."
        )

    return ToolGuardrailFunctionOutput.allow()
