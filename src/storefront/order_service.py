"""Typed checkout, fulfillment, receipt, and customer update workflow."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Callable
from uuid import uuid4

from pydantic import BaseModel, Field

from .experiment_assignment import Assignment


class OrderStatus(StrEnum):
    CHECKED_OUT = "checked_out"
    FULFILLED = "fulfilled"
    RECEIPT_SENT = "receipt_sent"
    CUSTOMER_UPDATED = "customer_updated"


class CheckoutItem(BaseModel):
    sku: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0)


class CheckoutRequest(BaseModel):
    user_id: str = Field(min_length=1)
    email: str = Field(min_length=3)
    items: list[CheckoutItem] = Field(min_length=1)


class OrderView(BaseModel):
    order_id: str
    user_id: str
    bucket: str
    status: OrderStatus
    total: Decimal


@dataclass
class StoredOrder:
    view: OrderView
    email: str


class OrderService:
    def __init__(self, assign: Callable[[str], Assignment]) -> None:
        self.assign = assign
        self.orders: dict[str, StoredOrder] = {}

    def checkout(self, request: CheckoutRequest) -> OrderView:
        assignment = self.assign(request.user_id)
        total = sum(
            (item.unit_price * item.quantity for item in request.items),
            start=Decimal("0"),
        )
        view = OrderView(
            order_id=uuid4().hex,
            user_id=assignment.user_id,
            bucket=assignment.bucket,
            status=OrderStatus.CHECKED_OUT,
            total=total,
        )
        self.orders[view.order_id] = StoredOrder(view=view, email=request.email)
        return view

    def advance(self, order_id: str) -> OrderView:
        order = self.orders[order_id]
        next_status = {
            OrderStatus.CHECKED_OUT: OrderStatus.FULFILLED,
            OrderStatus.FULFILLED: OrderStatus.RECEIPT_SENT,
            OrderStatus.RECEIPT_SENT: OrderStatus.CUSTOMER_UPDATED,
            OrderStatus.CUSTOMER_UPDATED: OrderStatus.CUSTOMER_UPDATED,
        }
        order.view.status = next_status[order.view.status]
        return order.view

    def get(self, order_id: str) -> OrderView:
        return self.orders[order_id].view
