from database import get_db #gives each request its own db session
from models import Order, User, Product #ORM model -> the orders table
from schemas import OrderCreate, OrderOut, OrderStatus, OrderUpdate, ProductOut, UserCreate, UserOut #pydantic schemas -> shape of the JSON in and out

from sqlalchemy.orm import Session #type hint for a db session

from fastapi import FastAPI, HTTPException, Response, status, Depends, Query #Query = rules for ?key=value params,FastAPI = the app, HTTPException = send errors like 404, Response = send a custom response
from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm
)
from auth import (create_access_token, decode_access_token, hash_password, verify_password)

app = FastAPI(title="Orders API") #creates the app, title shows up in /docs

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token") #bearer token is in the header of the word bearer
def get_current_user( #checks the token on every protected request, returns the logged-in user
    token: str = Depends(oauth2_scheme), #pulls the token out of the "Authorization: Bearer ..." header, 401 if missing
    db: Session = Depends(get_db), #a db session for this request
) -> User:
    user_id = decode_access_token(token) #user id from the token, None if fake or expired
    
    if user_id is None: #token is bad
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )
        
    user = db.get(User, user_id) #using PK
    if user is None: #token is valid but the user was deleted
        raise HTTPException(
            status_code=401,
            detail="User no longer exists",
        )
        
    return user

def require_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")

#CREATE a new order
@app.post("/orders", response_model=OrderOut, status_code=201) #POST /orders, response shaped by OrderOut, 201 = created
def create_order(
    payload: OrderCreate, #payload = request JSON, checked against OrderCreate
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
    current_user: User = Depends(get_current_user), #who is ordering comes from the token, 401 if not logged in
):
    if db.get(Product, payload.product_id) is None: #400, not 404: the URL is fine, the body points at a missing product
        raise HTTPException(status_code=400, detail="Product not found")

    order = Order(**payload.model_dump(), user_id=current_user.id, status="pending") #the order always belongs to the logged-in user
    db.add(order)
    db.commit()
    db.refresh(order)
    
    return order


#READ all orders
@app.get("/orders", response_model=list[OrderOut]) #GET /orders?status=paid&product_id=3&skip=0&limit=20
def list_orders(
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
    current_user: User = Depends(get_current_user), #401 if not logged in
    status: OrderStatus | None = None, #optional filter, None = not sent, ?status=banana -> 422
    product_id: int | None = None, #optional filter
    skip: int = Query(0, ge=0), #how many rows to skip, can't be negative
    limit: int = Query(20, ge=1, le=100), #page size, capped so nobody pulls all 30k orders at once
):
    query = db.query(Order) #start with every order, then narrow it down

    if current_user.role != "admin": #customers only see their own orders, admins see all
        query = query.filter(Order.user_id == current_user.id)
    if status is not None:
        query = query.filter(Order.status == status)
    if product_id is not None:
        query = query.filter(Order.product_id == product_id)

    orders = query.order_by(Order.id).offset(skip).limit(limit).all() #order_by so pages don't shuffle between requests
    
    return orders


#READ one order
@app.get("/orders/{order_id}", response_model=OrderOut) #GET /orders/5 -> order_id = 5
def get_order(
    order_id: int, #order_id comes from the URL, must be an int
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
    current_user: User = Depends(get_current_user)
):
    order = db.get(Order, order_id) #find the row by its id, None if it doesn't exist

    if order is None: #no order with that id
        raise HTTPException(status_code=404, detail="Order not found") #stop and send a 404 error

    if (order.user_id != current_user.id and current_user.role != "admin"): #not your order and not an admin -> blocked
        raise HTTPException(status_code=403, detail="Not authorized to access this order") #403 -> forbidden
    
    return order


#UPDATE an order (PATCH = partial, only fields the client sent)
@app.patch("/orders/{order_id}", response_model=OrderOut) #PATCH /orders/5
def update_order(
    order_id: int, #id from the URL
    payload: OrderUpdate, #changes from the JSON body
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
    current_user: User = Depends(get_current_user), #401 if not logged in
):
    order = db.get(Order, order_id) #find the row by its id

    if order is None: #no order with that id
        raise HTTPException(status_code=404, detail="Order not found") #send a 404 error

    if (order.user_id != current_user.id and current_user.role != "admin"): #same ownership rule as GET one
        raise HTTPException(status_code=403, detail="Not authorized to access this order")

    for field, value in payload.model_dump(exclude_unset=True).items(): #only the fields the client sent -> untouched columns keep their values
        setattr(order, field, value) #same as order.status = "shipped", but for any field name

    db.commit()
    db.refresh(order)
    return order


#DELETE an order
@app.delete("/orders/{order_id}", status_code=204) #DELETE /orders/5, 204 = success with no body
def delete_order(
    order_id: int, #id from the URL
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
    admin: User = Depends(require_admin),
):
    order = db.get(Order, order_id) #find the row by its id

    if order is None: #no order with that id
        raise HTTPException(status_code=404, detail="Order not found") #send a 404 error

    db.delete(order) #mark the row for deletion
    db.commit()
    return Response(status_code=204)


#READ all products
@app.get("/products", response_model=list[ProductOut]) #any logged-in user, no role check
def list_products(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user), #only here to force login, not used inside
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100), #same cap as /orders
):
    products = db.query(Product).order_by(Product.id).offset(skip).limit(limit).all()

    return products


#READ one product
@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user), #only here to force login
):
    product = db.get(Product, product_id)

    if product is None: #404 here (not 400 like POST /orders) because the missing thing is in the URL
        raise HTTPException(status_code=404, detail="Product not found")

    return product


@app.post("/token")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = (
        db.query(User)
        .filter(User.email == form_data.username)
        .first()
    )
    if user is None or not verify_password(
        form_data.password,
        user.hashed_password, #password hashed in db
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.get("/me", response_model=UserOut) #shows who is logged in, UserOut keeps the hash out
def read_me(current_user: User = Depends(get_current_user)): #only runs with a valid token
    return current_user

@app.post("/register", response_model=UserOut, status_code=201) #201 = new user created
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first() is not None: #email already taken
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password), #store only the hash, never the password itself
        role="customer", #new sign-ups are always customers, never admins
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return user
