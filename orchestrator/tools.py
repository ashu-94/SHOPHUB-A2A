import json

import httpx

from langchain_core.tools import tool

from orchestrator.a2a_client import OrdersA2AClient
from orchestrator.approval import create_proposal


def create_tools(authorization: str,identity: dict | None = None):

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

    @tool
    async def propose_refund(order_id: int) -> str:
        """Create a refund proposal requiring human approval."""

        return await build_proposal(
            "refund",
            order_id
        )

    @tool
    async def propose_cancel(order_id: int) -> str:
        """Create a cancellation proposal requiring human approval."""

        return await build_proposal(
            "cancel",
            order_id
        )

    
    async def build_proposal(action: str, order_id: int) -> str:
        """Build a proposal for a specific order."""

        if not identity or not identity.get("merchant"):
            return json.dumps({
                "status": False,
                "message": "No merchant assigned"
            })

        raw_result = await call_agent(
            "lookup_order",
            {"order_id": order_id}
        )

        result = json.loads(raw_result)

        if result.get("status") is not True:
            return json.dumps(result)

        try:

            proposal = create_proposal(
                action,
                result["data"],
                identity
            )

            return json.dumps({
                "status": True,
                "proposal": proposal
            })

        except (PermissionError, ValueError) as exc:

            return json.dumps({
                "status": False,
                "message": str(exc)
            })

    return [list_orders, lookup_order, propose_refund, propose_cancel]