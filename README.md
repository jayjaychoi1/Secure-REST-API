# Secure Orders API

Orders API that allows a user to access and manipulate a virtual store as a client. The user is able to perform CRUD operations in a secure manner. 

Built with FastAPI, SQLAlchemy 2, Pydantic v2 and PostgreSQL, with JWT authentication.

## Project structure

```
app/
  main.py        # FastAPI app and all routes
  database.py    # engine, SessionLocal, get_db
  models.py      # SQLAlchemy models: User, Product, Order
  schemas.py     # Pydantic models: OrderCreate/OrderUpdate/OrderOut, ProductOut, UserCreate/UserOut
  auth.py        # password hashing and JWT helpers
  .env           # secrets, git-ignored
tests/           # pytest suite, runs against a separate store_test database
demo.py          # httpx script that walks through the whole API
```

## Setup

Requirements: Python 3.12+, Docker, and the course Postgres database (schema.sql + seed.sql) running in a container.

1. Create and activate a virtual environment, then install the dependencies:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Create `app/.env`:

   ```
   DATABASE_URL=postgresql+psycopg2://postgres:<password>@localhost:5432/postgres
   TEST_DATABASE_URL=postgresql+psycopg2://postgres:<password>@localhost:5432/store_test
   SECRET_KEY=<any long random string>
   ```

   The `+psycopg2` part names the database driver. SQLAlchemy 2.1 uses psycopg 3 for a plain `postgresql://` URL, but this project installs `psycopg2-binary`.

3. Create the test database (only needed for the tests):

   ```powershell
   docker exec -it pg psql -U postgres -c "CREATE DATABASE store_test;"
   ```

## Run

```powershell
python -m fastapi dev app/main.py
```

Open http://127.0.0.1:8000/docs, click **Authorize**, and log in with a seed user (`user1@example.com` / `password123`).

## Endpoints

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | /register | anyone | 201, 409 if the email is taken |
| POST | /token | anyone | returns a JWT, 401 on bad credentials |
| GET | /me | logged in | |
| POST | /orders | logged in | 400 if the product doesn't exist |
| GET | /orders | logged in | own orders only, admin sees all |
| GET | /orders/{id} | owner or admin | 404 / 403 |
| PATCH | /orders/{id} | owner or admin | 404 / 403 |
| DELETE | /orders/{id} | admin | 204 |
| GET | /products | logged in | |
| GET | /products/{id} | logged in | 404 |

`GET /orders` and `GET /products` take `skip` (default 0) and `limit` (default 20, max 100). 
`GET /orders` can also filter by `status` and `product_id`, ex: `/orders?status=paid&product_id=3&limit=10`.

## Authentication and authorization

1. `POST /register` creates the user. The password is hashed with bcrypt, and only the hash is stored.
2. `POST /token` checks the email and password and returns a JWT that holds the user's id. It expires after 30 minutes.
3. The client sends the token on every other request as `Authorization: Bearer <token>`.
4. `get_current_user` decodes the token, loads the user from the database and passes it to the route.

- **401:** no token, a fake or expired token, a deleted user, or a wrong email/password at `/token`.
- **403:** logged in but not allowed, for example someone else's order, or a non-admin calling `DELETE /orders/{id}`.

New users from `/register` are always customers. Otherwise anyone could sign themselves up as an admin.

## Validation

Pydantic rejects bad input with **422** before it reaches the database:

- `quantity` must be 1–10, the same rule as the database CHECK.
- `status` must be one of `pending`, `paid`, `shipped`, `delivered`, `cancelled`.
- `email` must be a valid email address, and `password` must be at least 6 characters.
- `limit` must be 1–100, and `skip` can't be negative.
- In PATCH, fields can be left out, but an explicit `null` is rejected because the columns are NOT NULL.

Other errors: **400** for an order with a product that doesn't exist, **404** for a missing order or product, **409** for an email that is already registered.

## Demo

With the server running, in a second terminal:

```powershell
python demo.py
```

`demo.py` calls every route and prints each status code and response. Ada registers, logs in, creates, lists, filters and updates her order. Another customer gets 403 on Ada's order. Finally a seed admin lists all orders and deletes Ada's.

## Tests

```powershell
python -m pytest -v
```

The tests use `store_test`, never the real database. Tables are created before each test and dropped after it.


## Windows notes

If Smart App Control blocks `pip.exe` or `pytest.exe`, run them through Python instead (`python -m pip`, `python -m pytest`), as all the commands above do.
