from database import get_db #gives each request its own db session
from models import Order, User, Product #ORM model -> the orders table
from schemas import OrderCreate, OrderOut, OrderUpdate #pydantic schemas -> shape of the JSON in and out

from sqlalchemy.orm import Session #type hint for a db session

from fastapi import FastAPI, HTTPException, Response, status, Depends #FastAPI = the app, HTTPException = send errors like 404, Response = send a custom response
from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm
)
from auth import (create_access_token, decode_access_token, verify_password)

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
    return user #the endpoint gets this as current_user

def require_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")

#CREATE a new order
@app.post("/orders", response_model=OrderOut, status_code=201) #POST /orders, response shaped by OrderOut, 201 = created
def create_order(
    payload: OrderCreate, #payload = request JSON, checked against OrderCreate
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
):
    order = Order(**payload.model_dump(), status="pending") #turn the JSON into an Order row, status starts as pending
    db.add(order) #stage the new row
    db.commit() #save it to the database (INSERT)
    db.refresh(order) #reload it to get fields the db made (id, created_at)
    return order #send it back, OrderOut turns it into JSON


#READ all orders
@app.get("/orders", response_model=list[OrderOut]) #GET /orders, returns a list of orders
def list_orders(
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
):
    orders = db.query(Order).all() #get every row in orders (SELECT * FROM orders)
    return orders #send the list back as JSON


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
    
    return order #send the order back as JSON


#UPDATE an order (PATCH = partial, only fields the client sent)
@app.patch("/orders/{order_id}", response_model=OrderOut) #PATCH /orders/5
def update_order(
    order_id: int, #id from the URL
    payload: OrderUpdate, #changes from the JSON body
    db: Session = Depends(get_db), #get_db opens the session and closes it after the request
):
    order = db.get(Order, order_id) #find the row by its id

    if order is None: #no order with that id
        raise HTTPException(status_code=404, detail="Order not found") #send a 404 error

    for field, value in payload.model_dump(exclude_unset=True).items(): #only the fields the client sent -> untouched columns keep their values
        setattr(order, field, value) #same as order.status = "shipped", but for any field name

    db.commit() #save the changes (UPDATE)
    db.refresh(order) #reload the row from the db
    return order #send the updated order back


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
    db.commit() #actually delete it (DELETE)
    return Response(status_code=204) #204 = success with empty body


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

@app.get("/me") #shows who is logged in
def read_me(current_user: User = Depends(get_current_user)): #only runs with a valid token
    return {"id": current_user.id, "email": current_user.email, "role": current_user.role}

