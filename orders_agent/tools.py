import os
import httpx


STORE_API_URL = os.getenv(
    "STORE_API_URL",
    "http://127.0.0.1:8001"
)


def sanitize_order(order: dict) -> dict:

    safe_order = order.copy()

    safe_order["customer_email"] = "[REDACTED]"
    safe_order["customer_phone"] = "[REDACTED]"

    safe_order["customer_note"] = "[REMOVED: untrusted content]"

    return safe_order


class OrdersTools:

    def __init__(self, authorization: str):

        self.base_url = STORE_API_URL

        self.headers = {
            "Authorization": authorization
        }

    async def get_identity(self):

        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

            response = await client.get(
                f"{self.base_url}/auth/me",
                headers=self.headers
            )

            response.raise_for_status()

            identity = response.json()

            if not identity.get("merchant"):
                raise PermissionError(
                    "No merchant assigned"
                )

            return identity

    async def list_orders(self, status: str | None = None):

        await self.get_identity()

        params = {}

        if status is not None:
            params["status"] = status

        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

            response = await client.get(
                f"{self.base_url}/orders",
                headers=self.headers,
                params=params
            )

            response.raise_for_status()

            orders = response.json()

            if isinstance(orders, dict):
                orders = orders["data"]

            return [
                sanitize_order(order)
                for order in orders
            ]

    async def lookup_order(self, order_id: int):

        await self.get_identity()

        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

            response = await client.get(
                f"{self.base_url}/orders/lookup",
                headers=self.headers,
                params={"id": order_id}
            )

            response.raise_for_status()

            result = response.json()

            if result.get("status") is not True:
                return {
                    "status": False,
                    "message": "Order not found"
                }

            return {
                "status": True,
                "data": sanitize_order(result["data"])
            }    

            return identity