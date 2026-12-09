import asyncio

from uuid import uuid4
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from orchestrator.persistence import get_checkpointer


class TestState(TypedDict):
    order_id: str


def remember_order(state: TestState):

    return {
        "order_id": state["order_id"]
    }


def build_test_graph(checkpointer):

    builder = StateGraph(TestState)

    builder.add_node("remember", remember_order)

    builder.add_edge(START, "remember")

    builder.add_edge("remember", END)

    return builder.compile(
        checkpointer=checkpointer
    )


async def main():

    config = {
        "configurable": {
            "thread_id": f"persistence-test-{uuid4()}"
        }
    }

    async with get_checkpointer() as checkpointer:

        graph = build_test_graph(checkpointer)

        await graph.ainvoke(
            {"order_id": "1002"},
            config=config
        )

        print("State saved successfully")

    # Previous database connection is now closed.

    async with get_checkpointer() as checkpointer:

        graph = build_test_graph(checkpointer)

        state = await graph.aget_state(config)

        print("Recovered state:", state.values)

        assert state.values["order_id"] == "1002"

        print("PostgreSQL persistence successful")


if __name__ == "__main__":

    asyncio.set_event_loop_policy(
        asyncio.WindowsSelectorEventLoopPolicy()
    )

    asyncio.run(main())