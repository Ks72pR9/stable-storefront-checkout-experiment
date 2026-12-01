from decimal import Decimal

import httpx

from storefront.experiment_assignment import Assignment, assign_checkout, stable_bucket
from storefront.infrai_client import InfraiClient
from storefront.order_service import CheckoutItem, CheckoutRequest, OrderService, OrderStatus


class FakeAssignmentSource:
    def get_user(self, user_id: str) -> dict[str, str]:
        return {"user_id": user_id}

    def get_flag_value(self, key: str, default_value: str) -> str:
        assert key == "checkout-layout-v2"
        assert default_value == "50"
        return "50"


def test_same_user_keeps_checkout_bucket() -> None:
    source = FakeAssignmentSource()

    first = assign_checkout(source, "customer-314")
    second = assign_checkout(source, "customer-314")

    assert first == second
    assert first.bucket in {"control", "treatment"}


def test_assignment_uses_canonical_user_and_flag_value() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/auth/user/get/customer-alias":
            data = {"user_id": "canonical-customer"}
        else:
            assert request.url.path == "/v1/flags/get_value/checkout-layout-v2"
            assert request.url.params["default"] == "50"
            assert "default_value" not in request.url.params
            data = {"value": "100", "variant": "rollout"}
        return httpx.Response(200, json={"ok": True, "data": data})

    client = InfraiClient(api_key="test-key", transport=httpx.MockTransport(respond))
    try:
        assignment = assign_checkout(client, "customer-alias")
    finally:
        client.close()

    assert assignment == Assignment(
        "canonical-customer", "checkout-layout-v2",
        stable_bucket("canonical-customer", "checkout-layout-v2", 100),
    )
    assert assignment.bucket == "treatment"


def test_order_moves_through_storefront_updates() -> None:
    service = OrderService(
        lambda user_id: Assignment(user_id, "checkout-layout-v2", "treatment")
    )
    order = service.checkout(
        CheckoutRequest(
            user_id="customer-314",
            email="shopper@example.com",
            items=[CheckoutItem(sku="mug", quantity=2, unit_price="12.50")],
        )
    )

    assert order.total == Decimal("25.00")
    assert order.bucket == "treatment"
    assert service.advance(order.order_id).status is OrderStatus.FULFILLED
    assert service.advance(order.order_id).status is OrderStatus.RECEIPT_SENT
    assert service.advance(order.order_id).status is OrderStatus.CUSTOMER_UPDATED
