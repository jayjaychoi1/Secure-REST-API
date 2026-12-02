#tests/test_orders.py
import pytest
from models import Product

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
        {"product_id": 1, "quantity": 0},       #quantity must be > 0
        {"product_id": 1, "quantity": -3},
        {"product_id": 1},                      #missing quantity
        {"product_id": "abc", "quantity": 1},   #wrong type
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
    assert resp.json()["quantity"] == 2          #untouched by the PATCH


def test_customer_cannot_delete_order(client, user_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers).json()
    assert client.delete(f"/orders/{order['id']}", headers=user_headers).status_code == 403


def test_admin_can_delete_order(client, user_headers, admin_headers, product):
    order = client.post("/orders", json={"product_id": product.id, "quantity": 1}, headers=user_headers).json()
    assert client.delete(f"/orders/{order['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/orders/{order['id']}", headers=admin_headers).status_code == 404


#--- pagination and filtering ---


def make_orders(client, headers, product_id, quantities): #places one order per quantity, returns them in creation order
    return [
        client.post("/orders", json={"product_id": product_id, "quantity": q}, headers=headers).json()
        for q in quantities
    ]


def test_limit_caps_the_page_size(client, user_headers, product):
    make_orders(client, user_headers, product.id, [1, 2, 3])
    orders = client.get("/orders", params={"limit": 2}, headers=user_headers).json()
    assert [o["quantity"] for o in orders] == [1, 2]


def test_skip_moves_to_the_next_page(client, user_headers, product):
    make_orders(client, user_headers, product.id, [1, 2, 3])
    orders = client.get("/orders", params={"skip": 1, "limit": 2}, headers=user_headers).json()
    assert [o["quantity"] for o in orders] == [2, 3]


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 101},       #over the cap
        {"limit": 0},         #page size must be at least 1
        {"skip": -1},         #can't skip a negative number of rows
        {"status": "banana"}, #not one of the 5 statuses
    ],
)
def test_invalid_list_params_are_422(client, user_headers, params):
    assert client.get("/orders", params=params, headers=user_headers).status_code == 422


def test_filter_by_status(client, user_headers, product):
    first, second = make_orders(client, user_headers, product.id, [1, 2])
    client.patch(f"/orders/{second['id']}", json={"status": "paid"}, headers=user_headers)

    orders = client.get("/orders", params={"status": "paid"}, headers=user_headers).json()
    assert [o["id"] for o in orders] == [second["id"]]


def test_filter_by_product_id(client, db_session, user_headers, product):
    mouse = Product(name="Mouse", category="electronics", price=19.99, stock=5) #a second product to filter against
    db_session.add(mouse)
    db_session.commit()
    make_orders(client, user_headers, product.id, [1])
    mouse_order, = make_orders(client, user_headers, mouse.id, [2])

    orders = client.get("/orders", params={"product_id": mouse.id}, headers=user_headers).json()
    assert [o["id"] for o in orders] == [mouse_order["id"]]


def test_admin_lists_everyones_orders(client, user_headers, other_user_headers, admin_headers, product):
    make_orders(client, user_headers, product.id, [1])
    make_orders(client, other_user_headers, product.id, [2])

    orders = client.get("/orders", headers=admin_headers).json()
    assert len(orders) == 2
