import pytest

from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from orchestrator.hitl import human_approval


class ApprovalState(TypedDict, total=False):

    proposal: dict
    approval_decision: str


@pytest.fixture
def proposal():

    return {
        "proposal_id": "proposal-001",
        "order_id": "1002",
        "merchant": "merchant_a",
        "requested_by": "staff_a",
        "action": "refund",
        "current_status": "PAID",
        "proposed_status": "REFUNDED",
        "amount": 200,
        "approval_status": "PENDING"
    }


@pytest.fixture
def graph():

    builder = StateGraph(ApprovalState)

    builder.add_node(
        "human_approval",
        human_approval
    )

    builder.add_edge(START, "human_approval")

    builder.add_edge("human_approval", END)

    return builder.compile(
        checkpointer=InMemorySaver()
    )


@pytest.fixture
def config():

    return {
        "configurable": {
            "thread_id": "approval-test"
        }
    }


def test_interrupt(graph, proposal, config):

    result = graph.invoke(
        {"proposal": proposal},
        config=config
    )

    assert "__interrupt__" in result

    payload = result["__interrupt__"][0].value

    assert payload["type"] == "approval_required"

    assert payload["proposal"] == proposal

    assert "approval_decision" not in result


@pytest.mark.parametrize(
    "decision",
    ["approve", "reject"]
)
def test_resume(graph, proposal, config, decision):

    graph.invoke(
        {"proposal": proposal},
        config=config
    )

    result = graph.invoke(
        Command(
            resume={
                "proposal_id": proposal["proposal_id"],
                "decision": decision
            }
        ),
        config=config
    )

    assert result["approval_decision"] == decision

    assert not result.get("__interrupt__")

    assert graph.get_state(config).next == ()


def test_invalid_decision(graph, proposal, config):

    graph.invoke(
        {"proposal": proposal},
        config=config
    )

    with pytest.raises(
        ValueError,
        match="Decision must be approve or reject"
    ):

        graph.invoke(
            Command(
                resume={
                    "proposal_id": proposal["proposal_id"],
                    "decision": "execute"
                }
            ),
            config=config
        )


def test_wrong_proposal_id(graph, proposal, config):

    graph.invoke(
        {"proposal": proposal},
        config=config
    )

    with pytest.raises(
        ValueError,
        match="Proposal ID mismatch"
    ):

        graph.invoke(
            Command(
                resume={
                    "proposal_id": "wrong-proposal",
                    "decision": "approve"
                }
            ),
            config=config
        )