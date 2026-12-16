"""Order-status assistant that answers questions by calling a Python tool.

Usage:
    python main.py                           # run two demo questions
    python main.py "Where is order B200?"    # ask your own question
    python main.py --raw "Status of A123?"   # also print raw API responses
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv
from groq import APIConnectionError, APIStatusError, Groq

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_ROUNDS = 5
TEMPERATURE = 0.2

SYSTEM_PROMPT = (
    "You are a customer-support assistant for an online store. "
    "Use the provided tools to look up order information instead of guessing. "
    "If a tool says an order was not found, tell the customer plainly and "
    "suggest double-checking the order ID. Never invent order details."
)

DEMO_QUESTIONS = [
    "What's the status of order A123?",
    "Can you check on order Z999 for me?",
]

API_ERROR_HINTS = {
    400: (
        "Groq rejected the request. Models occasionally write a malformed tool call, "
        "so try again. If the message mentions the model, set GROQ_MODEL in .env "
        "to one listed at console.groq.com/docs/models."
    ),
    401: "Groq rejected your API key. Check GROQ_API_KEY in .env.",
    404: "Model not found. Set GROQ_MODEL in .env to one listed at console.groq.com/docs/models.",
    429: "Free-tier rate limit reached. Wait a minute and try again.",
}

FAKE_ORDERS = {
    "A123": {"status": "shipped", "carrier": "UPS", "estimated_delivery": "2026-12-18"},
    "A124": {"status": "processing", "carrier": None, "estimated_delivery": None},
    "B200": {"status": "delivered", "carrier": "FedEx", "estimated_delivery": "2026-12-09"},
    "B201": {"status": "cancelled", "carrier": None, "estimated_delivery": None},
    "C300": {"status": "out_for_delivery", "carrier": "USPS", "estimated_delivery": "2026-12-14"},
    "C301": {"status": "delayed", "carrier": "DHL", "estimated_delivery": "2026-12-23"},
}


def lookup_order_status(order_id: str) -> dict:
    """Return the status of an order, or a not_found error."""
    key = str(order_id).strip().upper()
    if key not in FAKE_ORDERS:
        return {"error": "not_found", "message": f"No order with ID {order_id!r} exists."}
    return {"order_id": key, **FAKE_ORDERS[key]}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_order_status",
            "description": (
                "Look up the current shipping status of an order by its ID. "
                "Returns the status, carrier and estimated delivery date, "
                "or a not_found error if no such order exists."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID as the customer wrote it, e.g. 'A123'.",
                    }
                },
                "required": ["order_id"],
            },
        },
    }
]

TOOL_FUNCTIONS = {"lookup_order_status": lookup_order_status}


def run_tool(name: str, arguments_json: str) -> dict:
    """Execute a tool requested by the model and return its result."""
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": f"unknown tool: {name}"}
    try:
        arguments = json.loads(arguments_json or "{}")
        return function(**arguments)
    except (ValueError, TypeError) as exc:
        # Report bad arguments to the model instead of crashing.
        return {"error": f"{type(exc).__name__}: {exc}"}


def answer_question(client: Groq, question: str, show_raw: bool = False) -> str:
    """Ask the model a question, run any tools it requests, and return its answer."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for round_number in range(1, MAX_ROUNDS + 1):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=TEMPERATURE,
        )
        choice = response.choices[0]
        message = choice.message
        print(f"\n[model call {round_number}] finish_reason={choice.finish_reason}")
        if show_raw:
            print(response.model_dump_json(indent=2, exclude_none=True))

        if not message.tool_calls:
            return message.content or "(empty response)"

        messages.append(message)  # the API needs its own tool request in the history
        for call in message.tool_calls:
            print(f"  TOOL CALL   -> {call.function.name}({call.function.arguments})")
            result = run_tool(call.function.name, call.function.arguments)
            print(f"  TOOL RESULT <- {json.dumps(result)}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,  # links the result to the model's request
                    "name": call.function.name,
                    "content": json.dumps(result),
                }
            )

    return "Stopped: the model kept requesting tools without giving an answer."


def main() -> None:
    parser = argparse.ArgumentParser(description="Order-status assistant using Groq tool calling.")
    parser.add_argument("question", nargs="?", help="question to ask (default: run demo questions)")
    parser.add_argument("--raw", action="store_true", help="print raw API responses")
    args = parser.parse_args()

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        sys.exit("GROQ_API_KEY is not set. Copy .env.example to .env and add your key.")

    client = Groq(api_key=api_key)
    questions = [args.question] if args.question else DEMO_QUESTIONS

    try:
        for question in questions:
            print(f"\n{'=' * 60}\nUSER: {question}\n{'=' * 60}")
            answer = answer_question(client, question, show_raw=args.raw)
            print(f"\nFINAL ANSWER:\n{answer}")
    except APIStatusError as err:
        hint = API_ERROR_HINTS.get(err.status_code, "")
        sys.exit(f"\nGroq API error {err.status_code}: {err.message}\n{hint}")
    except APIConnectionError:
        sys.exit("\nCould not reach the Groq API. Check your internet connection.")


if __name__ == "__main__":
    main()
