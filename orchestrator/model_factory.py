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

        # Generate an answer after receiving a tool result.
        if isinstance(last_message, ToolMessage):

            result = json.loads(last_message.content)

            if result.get("status") is not True:
                return AIMessage(
                    content=result.get("message", "Request failed")
                )

            data = result.get("data")

            return AIMessage(
                content=json.dumps(data)
            )

        # Find the latest user message.
        user_message = next(
            (
                message.content
                for message in reversed(messages)
                if isinstance(message, HumanMessage)
            ),
            ""
        )

        text = user_message.lower()

        match = re.search(r"\b\d{4}\b", text)

        if "refund" in text or "cancel" in text:

            return AIMessage(
                content="Order changes require human approval."
            )

        if match:

            operation = "lookup_order"

            arguments = {
                "order_id": int(match.group())
            }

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

        else:

            return AIMessage(
                content="I can help you with store orders."
            )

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