import json
import httpx

from a2a.server.agent_execution import (
    AgentExecutor,
    RequestContext
)
from a2a.server.events import EventQueue
from a2a.utils import new_agent_text_message
from a2a.types import UnsupportedOperationError
from a2a.utils.errors import ServerError

from orders_agent.agent import OrdersAgent


class OrdersAgentExecutor(AgentExecutor):

    def __init__(self):
        self.agent = OrdersAgent()

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue
    ) -> None:

        try:
            headers = (
                context.call_context.state.get("headers", {})
                if context.call_context
                else {}
            )

            authorization = headers.get("authorization")

            if not authorization:
                raise PermissionError("Authorization required")

            payload = json.loads(context.get_user_input())

            if not isinstance(payload, dict):
                raise ValueError("Invalid request")

            operation = payload.get("operation")
            arguments = payload.get("arguments", {})

            if not isinstance(operation, str):
                raise ValueError("Invalid operation")

            if not isinstance(arguments, dict):
                raise ValueError("Invalid arguments")

            result = await self.agent.execute(
                operation=operation,
                arguments=arguments,
                authorization=authorization
            )

        except PermissionError:
            result = {
                "status": False,
                "message": "Access denied"
            }

        except httpx.HTTPStatusError:
            result = {
                "status": False,
                "message": "Store API request rejected"
            }

        except httpx.RequestError:
            result = {
                "status": False,
                "message": "Store API unavailable"
            }

        except (ValueError, TypeError):
            result = {
                "status": False,
                "message": "Invalid request"
            }

        await event_queue.enqueue_event(
            new_agent_text_message(json.dumps(result))
        )

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue
    ) -> None:

        raise ServerError(
            error=UnsupportedOperationError()
        )