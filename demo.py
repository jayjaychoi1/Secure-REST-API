#demo.py: walks through the whole API against a running server
#start the server first:  python -m fastapi dev app/main.py
#then in a second terminal: python demo.py
import httpx

BASE_URL = "http://127.0.0.1:8000"


def show(label, resp): #prints the status code and the JSON body of one request
    print(f"\n--- {label} | got {resp.status_code}")
    if resp.content: #204 has no body
        print(resp.json())


def login(c, email, password): #returns the header every protected request needs
    resp = c.post("/token", data={"username": email, "password": password}) #/token takes a form, so data= not json=
    show(f"login as {email}", resp)
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


with httpx.Client(base_url=BASE_URL) as c:
    #AUTH
    show("register Ada (409 if she already exists from an earlier run)",
         c.post("/register", json={"email": "ada@example.com", "password": "secret", "full_name": "Ada Lovelace"}))
    show("register Ada again -> 409",
         c.post("/register", json={"email": "ada@example.com", "password": "secret", "full_name": "Ada Lovelace"}))
    show("wrong password -> 401", c.post("/token", data={"username": "ada@example.com", "password": "wrong"}))
    auth = login(c, "ada@example.com", "secret")
    show("GET /me", c.get("/me", headers=auth))
    show("GET /me without a token -> 401", c.get("/me"))

    #PRODUCTS
    show("GET /products?limit=3", c.get("/products", params={"limit": 3}, headers=auth))
    show("GET /products/3", c.get("/products/3", headers=auth))
    show("GET /products/999999 -> 404", c.get("/products/999999", headers=auth))

    #ORDERS
    order = c.post("/orders", json={"product_id": 3, "quantity": 2}, headers=auth)
    show("POST /orders", order)
    order_id = order.json()["id"]
    show("POST /orders with a missing product -> 400",
         c.post("/orders", json={"product_id": 999999, "quantity": 1}, headers=auth))
    show("POST /orders with quantity 0 -> 422", c.post("/orders", json={"product_id": 3, "quantity": 0}, headers=auth))

    show("GET /orders (only Ada's)", c.get("/orders", headers=auth))
    show("GET /orders?status=pending&product_id=3", c.get("/orders", params={"status": "pending", "product_id": 3}, headers=auth))
    show("GET /orders?limit=500 -> 422 (capped at 100)", c.get("/orders", params={"limit": 500}, headers=auth))
    show(f"GET /orders/{order_id}", c.get(f"/orders/{order_id}", headers=auth))
    show(f"PATCH /orders/{order_id} status=paid", c.patch(f"/orders/{order_id}", json={"status": "paid"}, headers=auth))
    show("PATCH with a made-up status -> 422", c.patch(f"/orders/{order_id}", json={"status": "banana"}, headers=auth))
    show("Ada tries DELETE -> 403", c.delete(f"/orders/{order_id}", headers=auth))

    #ANOTHER CUSTOMER (seed user, password123 comes from the course seed data)
    other = login(c, "user1@example.com", "password123")
    show("user1 looks at Ada's order -> 403", c.get(f"/orders/{order_id}", headers=other))

    #ADMIN (seed admin)
    admin = login(c, "user16@example.com", "password123")
    show("admin GET /orders?limit=3 (everyone's orders)", c.get("/orders", params={"limit": 3}, headers=admin))
    show(f"admin DELETE /orders/{order_id} -> 204", c.delete(f"/orders/{order_id}", headers=admin)) #also cleans up the demo order
    show(f"GET /orders/{order_id} after delete -> 404", c.get(f"/orders/{order_id}", headers=admin))
