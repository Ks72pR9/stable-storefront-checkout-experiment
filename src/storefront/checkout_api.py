"""FastAPI entry point for the storefront order workflow."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .experiment_assignment import assign_checkout
from .infrai_client import InfraiClient, InfraiError
from .order_service import CheckoutRequest, OrderService, OrderView

app = FastAPI(title="Storefront checkout experiment")
infrai = InfraiClient()
orders = OrderService(lambda user_id: assign_checkout(infrai, user_id))


@app.post("/orders", response_model=OrderView, status_code=201)
def create_order(request: CheckoutRequest) -> OrderView:
    try:
        return orders.checkout(request)
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=status, detail={"code": exc.code}) from exc


@app.post("/orders/{order_id}/advance", response_model=OrderView)
def advance_order(order_id: str) -> OrderView:
    try:
        return orders.advance(order_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Order not found") from exc


@app.get("/orders/{order_id}", response_model=OrderView)
def get_order(order_id: str) -> OrderView:
    try:
        return orders.get(order_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Order not found") from exc
