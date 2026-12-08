import os
import json
from uuid import uuid4

import httpx
from a2a.types import AgentCard


ORDERS_AGENT_URL = os.getenv(
    "ORDERS_AGENT_URL",
    "http://127.0.0.1:10004/"
)


class OrdersA2AClient:

    async def execute(
        self,
        operation: str,
        arguments: dict,
        authorization: str
    ) -> dict:

        async with httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=False
        ) as client:

            card_response = await client.get(
                f"{ORDERS_AGENT_URL.rstrip('/')}/.well-known/agent-card.json"
            )

            card_response.raise_for_status()

            agent_card = AgentCard.model_validate(
                card_response.json()
            )

            # Do not forward credentials to an unexpected endpoint.
            if agent_card.url.rstrip("/") != ORDERS_AGENT_URL.rstrip("/"):
                raise ValueError("Unexpected agent endpoint")

            payload = {
                "operation": operation,
                "arguments": arguments
            }

            request_id = str(uuid4())

            request = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "message/send",
                "params": {
                    "message": {
                        "role": "user",
                        "messageId": str(uuid4()),
                        "parts": [
                            {
                                "kind": "text",
                                "text": json.dumps(payload)
                            }
                        ]
                    }
                }
            }

            response = await client.post(
                agent_card.url,
                json=request,
                headers={
                    "Authorization": authorization
                }
            )

            response.raise_for_status()

            result = response.json()

            if result.get("id") != request_id:
                raise ValueError("Unexpected response ID")

            if "error" in result:
                return {
                    "status": False,
                    "message": "A2A request failed"
                }

            message = result["result"]

            if message.get("kind") != "message":
                raise ValueError("Unexpected A2A response")

            for part in message.get("parts", []):

                if part.get("kind") == "text":
                    return json.loads(part["text"])

            raise ValueError("No response text received")