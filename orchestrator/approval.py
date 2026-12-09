from uuid import uuid4


ALLOWED_TRANSITIONS = {
    "refund": {
        "PAID",
        "DELIVERED"
    },
    "cancel": {
        "PLACED",
        "PAID"
    }
}


TARGET_STATUS = {
    "refund": "REFUNDED",
    "cancel": "CANCELLED"
}


def create_proposal(
    action: str,
    order: dict,
    identity: dict
) -> dict:

    if action not in ALLOWED_TRANSITIONS:
        raise ValueError("Unsupported action")

    merchant = identity.get("merchant")

    if not merchant:
        raise PermissionError("No merchant assigned")

    if order.get("merchant") != merchant:
        raise PermissionError("Order not found")

    current_status = order["status"]

    if current_status not in ALLOWED_TRANSITIONS[action]:
        raise ValueError(
            f"Cannot {action} order in {current_status} status"
        )

    return {
        "proposal_id": str(uuid4()),
        "order_id": order["id"],
        "merchant": merchant,
        "requested_by": identity["user"],
        "action": action,
        "current_status": current_status,
        "proposed_status": TARGET_STATUS[action],
        "amount": order["total"],
        "approval_status": "PENDING"
    }