"""Run one checkout and print each visible order transition."""

import argparse

from storefront.experiment_assignment import assign_checkout
from storefront.infrai_client import InfraiClient
from storefront.order_service import CheckoutItem, CheckoutRequest, OrderService


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", required=True, help="Existing Infrai user ID for your API key")
    parser.add_argument("--email", required=True, help="Checkout receipt recipient")
    args = parser.parse_args()

    client = InfraiClient()
    service = OrderService(lambda user_id: assign_checkout(client, user_id))
    try:
        order = service.checkout(
            CheckoutRequest(
                user_id=args.user_id,
                email=args.email,
                items=[CheckoutItem(sku="canvas-tote", quantity=2, unit_price="24.00")],
            )
        )
        print(order.model_dump(mode="json"))
        for _step in range(3):
            print(service.advance(order.order_id).model_dump(mode="json"))
    finally:
        client.close()


if __name__ == "__main__":
    main()
