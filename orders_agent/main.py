import os

from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore

from a2a.types import (
    AgentCard,
    AgentSkill,
    AgentCapabilities
)

from orders_agent.agent_executor import OrdersAgentExecutor


AGENT_URL = os.getenv(
    "ORDERS_AGENT_URL",
    "http://127.0.0.1:10004/"
)


list_orders_skill = AgentSkill(
    id="list_orders",
    name="List Orders",
    description="List orders belonging to the authenticated merchant",
    tags=["orders", "list", "status"],
    examples=[
        "Show all orders",
        "Show paid orders"
    ]
)


lookup_order_skill = AgentSkill(
    id="lookup_order",
    name="Lookup Order",
    description="Retrieve a specific order belonging to the authenticated merchant",
    tags=["orders", "lookup"],
    examples=[
        "Find order 1002",
        "What is the status of order 1002?"
    ]
)


agent_card = AgentCard(
    name="ShopHub Orders Agent",
    description="Secure merchant-scoped order support agent. Bearer authorization required.",
    url=AGENT_URL,
    version="1.0.0",
    default_input_modes=["text/plain"],
    default_output_modes=["text/plain"],
    capabilities=AgentCapabilities(
        streaming=False
    ),
    skills=[
        list_orders_skill,
        lookup_order_skill
    ],
    security_schemes={
        "bearerAuth": {
            "type": "http",
            "scheme": "bearer"
        }
    },
    security=[{"bearerAuth": []}]
)


request_handler = DefaultRequestHandler(
    agent_executor=OrdersAgentExecutor(),
    task_store=InMemoryTaskStore()
)


server = A2AStarletteApplication(
    agent_card=agent_card,
    http_handler=request_handler
)


app = server.build()