import json

import httpx

from langchain_core.tools import tool

from orchestrator.a2a_client import OrdersA2AClient


def create_tools(authorization: str):

    client = OrdersA2AClient()

    async def call_agent(operation: str, arguments: dict):

        try:
            result = await client.execute(
                operation=operation,
                arguments=arguments,
                authorization=authorization
            )

            return json.dumps(result)

        except (httpx.HTTPError, ValueError, KeyError, TypeError):

            return json.dumps({
                "status": False,
                "message": "Orders service request failed"
            })

    @tool
    async def list_orders(status: str | None = None) -> str:
        """List orders belonging to the authenticated merchant."""

        return await call_agent(
            "list_orders",
            {"status": status}
        )

    @tool
    async def lookup_order(order_id: int) -> str:
        """Retrieve a specific order by its order ID."""

        return await call_agent(
            "lookup_order",
            {"order_id": order_id}
        )

    return [list_orders, lookup_order]