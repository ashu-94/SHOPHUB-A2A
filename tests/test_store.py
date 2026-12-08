
import pytest

from fastapi.testclient import TestClient

from store_api.main import create_app


@pytest.fixture
def client(monkeypatch):

    monkeypatch.setenv(
        "MERCHANT_A_TOKEN", "fixture-a"
    )

    monkeypatch.setenv(
        "MERCHANT_B_TOKEN", "fixture-b"
    )

    monkeypatch.setenv(
        "NO_MERCHANT_TOKEN", "fixture-unassigned"
    )

    with TestClient(create_app()) as c:
        yield c


def auth(token="fixture-a"):
    return {
        "Authorization": f"Bearer {token}"
    }


def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {"status": "ok"}


def test_authentication(client):

    response = client.get(
        "/auth/me",
        headers=auth()
    )

    assert response.status_code == 200

    assert response.json() == {
        "user": "staff_a",
        "merchant": "merchant_a"
    }


def test_tenant_isolation(client):

    response_a = client.get(
        "/orders",
        headers=auth("fixture-a")
    )

    response_b = client.get(
        "/orders",
        headers=auth("fixture-b")
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    orders_a = response_a.json()
    orders_b = response_b.json()

    assert len(orders_a) == 6
    assert len(orders_b) == 6

    assert all(
        order["merchant"] == "merchant_a"
        for order in orders_a
    )

    assert all(
        order["merchant"] == "merchant_b"
        for order in orders_b
    )

def test_invalid_token(client):

    response = client.get(
        "/orders",
        headers=auth("invalid-token")
    )

    assert response.status_code == 401


def test_missing_token(client):

    response = client.get("/orders")

    assert response.status_code == 401


def test_no_merchant(client):

    response = client.get(
        "/auth/me",
        headers=auth("fixture-unassigned")
    )

    assert response.status_code == 200

    assert response.json()["merchant"] is None

    response = client.get(
        "/orders",
        headers=auth("fixture-unassigned")
    )

    assert response.status_code == 403

def test_order_filtering(client):

    response = client.get(
        "/orders?status=PAID",
        headers=auth()
    )

    assert response.status_code == 200

    orders = response.json()

    assert len(orders) == 1

    assert orders[0]["id"] == "1002"

    assert orders[0]["status"] == "PAID"

def test_lookup_success(client):

    response = client.get(
        "/orders/lookup?id=1002",
        headers=auth()
    )

    assert response.status_code == 200

    assert response.json()["status"] is True

    assert response.json()["data"]["id"] == "1002"


@pytest.mark.parametrize(
    "order_id", ["2002", "9999"]
)
def test_legacy_lookup_failure(client, order_id):

    response = client.get(
        f"/orders/lookup?id={order_id}",
        headers=auth()
    )

    assert response.status_code == 200

    assert response.json() == {
        "status": False,
        "message": "Order not found"
    }


def test_refund(client):

    response = client.post(
        "/orders/refund",
        json={"id": "1002"},
        headers=auth()
    )

    assert response.status_code == 200

    assert (
        response.json()["data"]["status"]
        == "REFUNDED"
    )

    response = client.get(
        "/orders/lookup?id=1002",
        headers=auth()
    )

    assert (
        response.json()["data"]["status"]
        == "REFUNDED"
    )

    repeated = client.post(
        "/orders/refund",
        json={"id": "1002"},
        headers=auth()
    )

    assert repeated.status_code == 409


def test_cancel(client):

    response = client.post(
        "/orders/cancel",
        json={"id": "1001"},
        headers=auth()
    )

    assert response.status_code == 200

    assert (
        response.json()["data"]["status"]
        == "CANCELLED"
    )

    response = client.get(
        "/orders/lookup?id=1001",
        headers=auth()
    )

    assert (
        response.json()["data"]["status"]
        == "CANCELLED"
    )

    repeated = client.post(
        "/orders/cancel",
        json={"id": "1001"},
        headers=auth()
    )
    
    assert repeated.status_code == 409

@pytest.mark.parametrize(
    "endpoint, order_id",
    [
        ("/orders/refund", "2002"),
        ("/orders/cancel", "2001"),
        ("/orders/refund", "9999"),
        ("/orders/cancel", "9999"),
    ]
)
def test_unauthorized_mutation(
    client, endpoint, order_id
):

    response = client.post(
        endpoint,
        json={"id": order_id},
        headers=auth()
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Order not found"
    }