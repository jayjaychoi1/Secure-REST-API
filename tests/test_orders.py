# tests/test_orders.py
import pytest


def test_create_order_for_current_user(client, user_headers, product):
    resp = client.post("/orders", json={"product_id": product.id, "quantity": 2}, headers=user_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["quantity"] == 2
    assert body["status"] == "pending"


def test_create_order_requires_login(client, product):
    resp = client.post("/orders", json={"product_id": product.id, "quantity": 1})
    assert resp.status_code == 401


def test_create_order_with_unknown_product_is_400(client, user_headers):
    resp = client.post("/orders", json={"product_id": 9999, "quantity": 1}, headers=user_headers)
    assert resp.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"product_id": 1, "quantity": 0},       # quantity must be > 0
        {"product_id": 1, "quantity": -3},
        {"product_id": 1},                      # missing quantity
        {"product_id": "abc", "quantity": 1},   # wrong type
    ],
)
def test_invalid_order_payload_is_422(client, user_headers, payload):
    resp = client.post("/orders", json=payload, headers=user_headers)
    assert resp.status_code == 422


def test_get_missing_order_is_404(client, user_headers):
    assert client.get("/orders/9999", headers=user_headers).status_code == 404


def test_cannot_view_another_users_order(client, user_headers, other_user_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers).json()
    resp = client.get(f"/orders/{order['id']}", headers=other_user_headers)
    assert resp.status_code == 403


def test_list_shows_only_own_orders(client, user_headers, other_user_headers, product):
    client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers)
    client.post("/orders", json={"product_id": product.id, "quantity": 5}, headers=other_user_headers)

    orders = client.get("/orders", headers=user_headers).json()
    assert len(orders) == 1
    assert orders[0]["quantity"] == 1


def test_patch_updates_only_sent_fields(client, user_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 2}, headers=user_headers).json()
    resp = client.patch(f"/orders/{order['id']}", json={"status": "shipped"}, headers=user_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "shipped"
    assert resp.json()["quantity"] == 2          # untouched by the PATCH


def test_customer_cannot_delete_order(client, user_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers).json()
    assert client.delete(f"/orders/{order['id']}", headers=user_headers).status_code == 403


def test_admin_can_delete_order(client, user_headers, admin_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers).json()
    assert client.delete(f"/orders/{order['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/orders/{order['id']}", headers=admin_headers).status_code == 404
