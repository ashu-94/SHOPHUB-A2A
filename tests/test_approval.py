import pytest

from orchestrator.approval import create_proposal


@pytest.fixture
def identity():

    return {
        "user": "staff_a",
        "merchant": "merchant_a"
    }


@pytest.fixture
def order():

    return {
        "id": "1002",
        "merchant": "merchant_a",
        "status": "PAID",
        "total": 200
    }


def test_refund_proposal(order, identity):

    proposal = create_proposal(
        "refund", order, identity
    )

    assert proposal["order_id"] == "1002"
    assert proposal["merchant"] == "merchant_a"
    assert proposal["requested_by"] == "staff_a"
    assert proposal["current_status"] == "PAID"
    assert proposal["proposed_status"] == "REFUNDED"
    assert proposal["amount"] == 200
    assert proposal["approval_status"] == "PENDING"
    assert proposal["proposal_id"]

    # Original order must remain unchanged.
    assert order["status"] == "PAID"


def test_cancel_proposal(order, identity):

    proposal = create_proposal(
        "cancel", order, identity
    )

    assert proposal["proposed_status"] == "CANCELLED"
    assert proposal["approval_status"] == "PENDING"
    assert order["status"] == "PAID"


def test_cross_merchant_proposal(order, identity):

    order["merchant"] = "merchant_b"

    with pytest.raises(
        PermissionError,
        match="Order not found"
    ):
        create_proposal(
            "refund", order, identity
        )


def test_unassigned_merchant(order, identity):

    identity["merchant"] = None

    with pytest.raises(
        PermissionError,
        match="No merchant assigned"
    ):
        create_proposal(
            "refund", order, identity
        )


@pytest.mark.parametrize(
    "action,status",
    [
        ("refund", "PLACED"),
        ("refund", "SHIPPED"),
        ("refund", "CANCELLED"),
        ("refund", "REFUNDED"),
        ("cancel", "SHIPPED"),
        ("cancel", "DELIVERED"),
        ("cancel", "CANCELLED"),
        ("cancel", "REFUNDED")
    ]
)
def test_invalid_transition(
    order, identity, action, status
):

    order["status"] = status

    with pytest.raises(ValueError):

        create_proposal(
            action, order, identity
        )


def test_unsupported_action(order, identity):

    with pytest.raises(
        ValueError,
        match="Unsupported action"
    ):
        create_proposal(
            "delete", order, identity
        )


def test_unique_proposal_ids(order, identity):

    first = create_proposal(
        "refund", order, identity
    )

    second = create_proposal(
        "refund", order, identity
    )

    assert first["proposal_id"] != second["proposal_id"]