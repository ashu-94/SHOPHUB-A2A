import os
import re
import json

from uuid import uuid4

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage
)

from langchain_openai import ChatOpenAI


class FakeLLM:

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):

        last_message = messages[-1]

        # 1. Handle tool responses
        if isinstance(last_message, ToolMessage):

            try:
                result = json.loads(last_message.content)

            except (ValueError, TypeError):
                return AIMessage(
                    content="Unable to process the tool response."
                )

            if not isinstance(result, dict):
                return AIMessage(
                    content="Invalid response from orders service."
                )

            if result.get("status") is not True:
                return AIMessage(
                    content=result.get("message") or "Request failed"
                )

            data = result.get("data")

            return AIMessage(
                content=json.dumps(data)
            )

        # 2. Find the latest user message
        user_message = next(
            (
                message.content
                for message in reversed(messages)
                if isinstance(message, HumanMessage)
            ),
            ""
        )

        text = str(user_message).lower()

        match = re.search(r"\b\d{4}\b", text)

        # 3. Detect refund and cancellation requests
        is_refund = bool(
            re.search(r"\brefund\b", text)
        )

        is_cancel = bool(
            re.search(r"\bcancel\b", text)
        )

        # 4. Handle mutation proposals
        if is_refund or is_cancel:

            if is_refund and is_cancel:

                return AIMessage(
                    content="Please specify refund or cancellation."
                )

            if not match:

                return AIMessage(
                    content="Please provide the order ID."
                )

            operation = (
                "propose_refund"
                if is_refund
                else "propose_cancel"
            )

            arguments = {
                "order_id": int(match.group())
            }

        # 5. Handle order lookup
        elif match:

            operation = "lookup_order"

            arguments = {
                "order_id": int(match.group())
            }

        # 6. Handle list orders
        elif "order" in text:

            operation = "list_orders"

            arguments = {}

            statuses = [
                "PLACED",
                "PAID",
                "SHIPPED",
                "DELIVERED",
                "CANCELLED",
                "REFUNDED"
            ]

            for status in statuses:

                if re.search(
                    rf"\b{status.lower()}\b",
                    text
                ):

                    arguments["status"] = status

                    break

        # 7. Handle unrelated requests
        else:

            return AIMessage(
                content="I can help you with store orders."
            )

        # 8. Return structured tool call
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": operation,
                    "args": arguments,
                    "id": str(uuid4()),
                    "type": "tool_call"
                }
            ]
        )


def get_model():

    mode = os.getenv(
        "MODEL_PROVIDER",
        "fake"
    ).lower()

    if mode == "fake":
        return FakeLLM()

    if mode == "openai":

        return ChatOpenAI(
            model=os.getenv(
                "OPENAI_MODEL",
                "gpt-4o-mini"
            ),
            temperature=0
        )

    raise ValueError("Unsupported model provider")