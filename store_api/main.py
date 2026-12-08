
from threading import Lock

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from store_api.auth import (
    Identity,
    get_identity,
    require_merchant,
)

from store_api.data import OrderStatus, seed_orders


class OrderAction(BaseModel):
    id: str


def create_app():

    app = FastAPI(title="ShopHub Mock Store")

    orders = seed_orders()

    lock = Lock()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/auth/me")
    def me(identity: Identity = Depends(get_identity)):
        return {
            "user": identity.user,
            "merchant": identity.merchant,
        }

    @app.get("/orders")
    def list_orders(
        status: OrderStatus | None = None,
        identity: Identity = Depends(require_merchant)
    ):
        with lock:
            return [
                order.copy()
                for order in orders.values()
                if order["merchant"] == identity.merchant
                and (
                    status is None
                    or order["status"] == status.value
                )
            ]

    def owned_order(order_id: str, identity: Identity):

        order = orders.get(order_id)

        if (
            order is None
            or order["merchant"] != identity.merchant
        ):
            return None

        return order

    @app.get("/orders/lookup")
    def lookup(
        id: str,
        identity: Identity = Depends(require_merchant)
    ):
        with lock:
            order = owned_order(id, identity)

            if order is None:
                return {
                    "status": False,
                    "message": "Order not found",
                }

            return {
                "status": True,
                "data": order.copy(),
            }

    def transition(order_id, identity, allowed, target):

        with lock:
            order = owned_order(order_id, identity)

            if order is None:
                raise HTTPException(
                    404, "Order not found"
                )

            if order["status"] not in allowed:
                raise HTTPException(
                    409, "Invalid state transition"
                )

            order["status"] = target

            return {
                "status": True,
                "data": order.copy(),
            }

    @app.post("/orders/refund")
    def refund(
        body: OrderAction,
        identity: Identity = Depends(require_merchant)
    ):
        return transition(
            body.id,
            identity,
            {"PAID", "DELIVERED"},
            "REFUNDED",
        )

    @app.post("/orders/cancel")
    def cancel(
        body: OrderAction,
        identity: Identity = Depends(require_merchant)
    ):
        return transition(
            body.id,
            identity,
            {"PLACED", "PAID"},
            "CANCELLED",
        )

    return app


app = create_app()
