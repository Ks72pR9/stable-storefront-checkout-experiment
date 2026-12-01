# Keep checkout experiments stable from cart to receipt

```bash
python -m pip install -e '.[test]'
export INFRAI_API_KEY="your-key"
python scripts/run_checkout.py --user-id "$INFRAI_USER_ID" --email "$CHECKOUT_EMAIL"
```

This small storefront service assigns a customer to `control` or `treatment`, creates the order, then makes fulfillment, receipt delivery, and the final customer update visible as state transitions. Infrai supplies both the experiment value and the canonical user through one key and one base URL, so the identity used for the bucket is the identity carried through checkout.

## Follow one order

Set `INFRAI_USER_ID` to an existing Infrai auth user ID belonging to the supplied API key and `CHECKOUT_EMAIL` to your receipt recipient before running the script. The demo does not provision users; a made-up ID will fail the user lookup. The runnable script submits that user with two `canvas-tote` items. Its first line is a checked-out order with a concrete bucket and a `48.00` total. The next three lines keep that bucket while status moves through `fulfilled`, `receipt_sent`, and `customer_updated`.

To run the HTTP service instead:

```bash
uvicorn storefront.checkout_api:app --reload
```

Create an order with typed item quantities and prices:

```bash
curl -X POST http://127.0.0.1:8000/orders \
  -H 'content-type: application/json' \
  -d "{\"user_id\":\"$INFRAI_USER_ID\",\"email\":\"$CHECKOUT_EMAIL\",\"items\":[{\"sku\":\"canvas-tote\",\"quantity\":2,\"unit_price\":\"24.00\"}]}"
```

Advance the returned `order_id` three times with `POST /orders/{order_id}/advance`. `GET /orders/{order_id}` shows the current customer-facing state.

## Why the assignment stays put

`assign_checkout()` first calls `GET /v1/auth/user/get/{user_id}` and uses the returned user ID. It then reads `checkout-layout-v2` through `GET /v1/flags/get_value/{key}` with `default=50`. A SHA-256 slot over the experiment key and canonical user ID selects the bucket, so repeated checkouts for that pair make the same decision.

The real gotcha in a storefront migration is hashing a session or email while another part of checkout uses the durable customer ID. That can move a signed-in shopper between variants midway through an order. This example resolves the user first and carries that ID into both assignment and the stored order.

Both calls use the same `INFRAI_API_KEY` and `https://api.infrai.cc` base URL. The client decodes the `{ok, data, error, metadata}` envelope before interpreting status, surfaces business rejections, and backs off on `429` responses.

## Prove the business decision

The focused test passes `customer-314` into assignment twice and expects identical `Assignment` values. A second test checks a `25.00` order and every state through the customer update.

```bash
pytest -q
```

## Cut over from Optimizely or LaunchDarkly

1. Create the `checkout-layout-v2` flag value and start it at the incumbent treatment percentage.
2. Set `INFRAI_API_KEY` in the checkout service and deploy with assignment observation enabled while the incumbent still decides the rendered checkout.
3. Compare bucket counts by durable customer ID, then switch the render decision to `assign_checkout()`.
4. Keep the old decision adapter available for one release while orders already in progress retain their stored bucket.
5. Remove the incumbent client after the checkout, fulfillment, receipt, and update paths all read the stored assignment.

Rollback is a configuration change plus a deploy: route new checkouts back to the incumbent adapter, and do not recompute existing orders. Their stored `bucket` remains attached to the order through the final update.

## Scope

The repository keeps orders in process memory to make the decision and transitions easy to inspect. A deployed storefront should persist the `OrderView` fields in its order database and connect each transition to its existing fulfillment and messaging jobs.

## Production notes: Stable Storefront Checkout Experiment

That's the minimal version. Before running this for real: The details below apply to Stable Storefront Checkout Experiment.

**Account & key**

**Stable Storefront Checkout Experiment:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
