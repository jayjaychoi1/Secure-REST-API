from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field

OrderStatus = Literal["pending", "paid", "shipped", "delivered", "cancelled"] #same 5 values as the db CHECK, anything else -> 422

#a schema describes the shape of the data going in or out the API, meaning the JSON
#all schemas posted below

class OrderCreate(BaseModel): #schema of inputs client must input to make new order. no id/user_id/status/created_at -> server/db sets those
    product_id: int
    quantity: int = Field(gt=0, le=10) #db CHECK allows 1 to 10, so reject the rest here with a 422


class OrderUpdate(BaseModel): #schema for editing an order. all fields optional -> client sends only what it wants to change
    quantity: int = Field(default=None, gt=0, le=10) #no "| None": can be left out, but an explicit null -> 422 (db column is NOT NULL)
    status: OrderStatus = None


class OrderOut(BaseModel): #schema of what server sends back, includes fields the server set
    model_config = ConfigDict(from_attributes=True) #lets it read straight from a sqlalchemy Order row instead of needing a dict

    id: int
    user_id: int
    product_id: int
    quantity: int
    status: str
    created_at: datetime

class ProductOut(BaseModel): #read-only, the API never creates or edits products
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    description: str | None #column is nullable, some products have none
    price: float #db gives back a dec, float turns it into a plain JSON number
    stock: int
    created_at: datetime

class UserCreate(BaseModel): #what the client sends to POST /register
    email: EmailStr 
    password: str = Field(min_length=6) #plain password, only ever hashed, never stored. 6 = the spec's demo password "secret"
    full_name: str

class UserOut(BaseModel): #what the API sends back about a user. no hashed_password, so it can never leak
    model_config = ConfigDict(from_attributes=True) #read straight from a sqlalchemy User row

    id: int
    email: str
    full_name: str
    role: str
    created_at: datetime
