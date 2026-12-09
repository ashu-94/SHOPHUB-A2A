import asyncio
from uuid import uuid4
from unittest.mock import patch

import pytest

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from orchestrator.graph import build_graph


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_approval_flow(decision, monkeypatch):

    monkeypatch.setenv("MODEL_PROVIDER", "fake")

    identity = {
        "user": "staff_a",
        "merchant": "merchant_a"
    }

    order = {
        "id": "1002",
        "merchant": "merchant_a",
        "status": "PAID",
        "total": 200
    }

    async def mock_execute(*args, **kwargs):

        return {
            "status": True,
            "data": order
        }

    async def run():

        with patch(
            "orchestrator.tools.OrdersA2AClient.execute",
            side_effect=mock_execute
        ) as mock_client:

            graph = build_graph(
                authorization="Bearer dummy",
                checkpointer=InMemorySaver(),
                identity=identity
            )

            config = {
                "configurable": {
                    "thread_id": str(uuid4())
                },
                "recursion_limit": 15
            }

            result = await graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            content="Refund order 1002"
                        )
                    ]
                },
                config=config
            )

            # Verify that the graph pauses.
            assert "__interrupt__" in result

            interrupt_data = (
                result["__interrupt__"][0].value
            )

            proposal = interrupt_data["proposal"]

            assert str(proposal["order_id"]) == "1002"
            assert proposal["merchant"] == "merchant_a"
            assert proposal["amount"] == 200
            assert proposal["approval_status"] == "PENDING"

            # Only lookup is allowed before approval.
            assert mock_client.call_count == 1
            assert (
                mock_client.call_args.kwargs["operation"]
                == "lookup_order"
            )

            print("Proposal created successfully")

            # Resume the interrupted graph.
            await graph.ainvoke(
                Command(
                    resume={
                        "proposal_id": proposal["proposal_id"],
                        "decision": decision
                    }
                ),
                config=config
            )

            snapshot = await graph.aget_state(config)

            assert not snapshot.next

            # At this stage, no mutation is implemented.
            assert mock_client.call_count == 1

            print(f"Graph resumed with decision: {decision}")

    asyncio.run(run())