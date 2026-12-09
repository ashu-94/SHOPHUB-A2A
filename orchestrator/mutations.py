import os

import httpx

from orchestrator.approval import (
    ALLOWED_TRANSITIONS,
    TARGET_STATUS
)


STORE_API_URL = os.getenv(
    "STORE_API_URL",
    "http://127.0.0.1:8001"
)


async def execute_mutation(
    proposal: dict,
    decision: str,
    authorization: str,
    identity: dict
) -> dict:

    # 1. Require explicit approval

    if decision != "approve":

        return {
            "status": False,
            "message": "Mutation not approved"
        }

    # 2. Validate merchant and user

    if (
        not identity.get("merchant")
        or proposal.get("merchant") != identity.get("merchant")
        or proposal.get("requested_by") != identity.get("user")
    ):

        return {
            "status": False,
            "message": "Proposal not found"
        }

    # 3. Validate action

    action = proposal.get("action")

    if action not in ALLOWED_TRANSITIONS:

        return {
            "status": False,
            "message": "Unsupported action"
        }

    order_id = str(proposal["order_id"])

    endpoint = f"{STORE_API_URL}/orders/{action}"

    headers = {
        "Authorization": authorization
    }

    try:

        async with httpx.AsyncClient(
            timeout=10.0
        ) as client:

            # 4. Recheck the current order

            lookup = await client.get(
                f"{STORE_API_URL}/orders/lookup",
                params={"id": order_id},
                headers=headers
            )

            lookup.raise_for_status()

            result = lookup.json()

            if result.get("status") is not True:

                return {
                    "status": False,
                    "message": "Order not found"
                }

            order = result["data"]

            # 5. Prevent cross-merchant execution

            if order.get("merchant") != identity["merchant"]:

                return {
                    "status": False,
                    "message": "Order not found"
                }

            # 6. Prevent stale proposals

            if (
                order["status"] != proposal["current_status"]
                or order["total"] != proposal["amount"]
                or order["status"] not in ALLOWED_TRANSITIONS[action]
                or proposal["proposed_status"] != TARGET_STATUS[action]
            ):

                return {
                    "status": False,
                    "message": "Order has changed. Create a new proposal."
                }

            # 7. Execute the approved mutation

            response = await client.post(
                endpoint,
                headers=headers,
                json={"id": order_id}
            )

            if response.status_code == 404:

                return {
                    "status": False,
                    "message": "Order not found"
                }

            if response.status_code == 409:

                return {
                    "status": False,
                    "message": "Order status conflict"
                }

            response.raise_for_status()

            # 8. Verify the updated order

            verification = await client.get(
                f"{STORE_API_URL}/orders/lookup",
                params={"id": order_id},
                headers=headers
            )

            verification.raise_for_status()

            updated = verification.json()

            if (
                updated.get("status") is not True
                or updated["data"].get("merchant") != identity["merchant"]
                or updated["data"].get("status") != TARGET_STATUS[action]
            ):

                return {
                    "status": False,
                    "message": "Order change could not be verified"
                }

            return {
                "status": True,
                "order_id": order_id,
                "action": action,
                "new_status": TARGET_STATUS[action],
                "message": f"Order {order_id} successfully {TARGET_STATUS[action].lower()}"
            }

    except (httpx.HTTPError, ValueError, KeyError, TypeError):

        return {
            "status": False,
            "message": "Order change could not be confirmed"
        }