import asyncio

from uuid import uuid4
from unittest.mock import patch, AsyncMock

import pytest

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from orchestrator.graph import build_graph


@pytest.mark.parametrize("decision", ["approve", "reject"])
@pytest.mark.parametrize("action", ["refund", "cancel"])
def test_approval_flow(decision, action, monkeypatch):

    monkeypatch.setenv("MODEL_PROVIDER", "fake")

    identity = {
        "user": "staff_a",
        "merchant": "merchant_a"
    }

    authorization = "Bearer dummy"

    order = {
        "id": "1002",
        "merchant": "merchant_a",
        "status": "PAID",
        "total": 200
    }

    target_status = (
        "REFUNDED"
        if action == "refund"
        else "CANCELLED"
    )

    async def mock_execute(*args, **kwargs):

        return {
            "status": True,
            "data": order
        }

    async def run():

        with patch(
            "orchestrator.tools.OrdersA2AClient.execute",
            side_effect=mock_execute
        ) as mock_client, patch(
            "orchestrator.graph.execute_mutation",
            new_callable=AsyncMock
        ) as mock_mutation:

            mock_mutation.return_value = {
                "status": True,
                "order_id": "1002",
                "action": action,
                "new_status": target_status,
                "message": (
                    f"Order 1002 successfully "
                    f"{target_status.lower()}"
                )
            }

            graph = build_graph(
                authorization=authorization,
                checkpointer=InMemorySaver(),
                identity=identity
            )

            config = {
                "configurable": {
                    "thread_id": str(uuid4())
                },
                "recursion_limit": 15
            }

            # 1. Request an order change

            result = await graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            content=f"{action} order 1002"
                        )
                    ]
                },
                config=config
            )

            # 2. Verify that the graph pauses

            assert "__interrupt__" in result

            interrupt_data = (
                result["__interrupt__"][0].value
            )

            proposal = interrupt_data["proposal"]

            assert str(proposal["order_id"]) == "1002"
            assert proposal["merchant"] == "merchant_a"
            assert proposal["amount"] == 200
            assert proposal["action"] == action
            assert proposal["proposed_status"] == target_status
            assert proposal["approval_status"] == "PENDING"

            # 3. Verify no mutation before approval

            assert mock_client.call_count == 1

            assert (
                mock_client.call_args.kwargs["operation"]
                == "lookup_order"
            )

            mock_mutation.assert_not_called()

            print("Proposal created successfully")
            print("No mutation before human approval")

            # 4. Resume graph with human decision

            result = await graph.ainvoke(
                Command(
                    resume={
                        "proposal_id": proposal["proposal_id"],
                        "decision": decision
                    }
                ),
                config=config
            )

            # 5. Verify graph completion

            snapshot = await graph.aget_state(config)

            assert not snapshot.next
            assert snapshot.values.get("proposal") is None

            # 6. Verify approval or rejection

            if decision == "approve":

                mock_mutation.assert_awaited_once_with(
                    proposal=proposal,
                    decision="approve",
                    authorization=authorization,
                    identity=identity
                )

                assert (
                    target_status.lower()
                    in result["messages"][-1].content.lower()
                )

                print(f"{action} executed after approval")

            else:

                mock_mutation.assert_not_called()

                assert (
                    "rejected"
                    in result["messages"][-1].content.lower()
                )

                print("Proposal rejected. No mutation executed")

            assert mock_client.call_count == 1

    asyncio.run(run())