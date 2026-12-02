from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


#a schema describes the shape of the data going in or out the API, meaning the JSON
#all schemas posted below

class OrderCreate(BaseModel): #schema of inputs client must input to make new order. no id/status/created_at -> server/db sets those
    user_id: int
    product_id: int
    quantity: int = Field(gt=0)


class OrderUpdate(BaseModel): #schema for editing an order. all fields optional -> client sends only what it wants to change
    quantity: int | None = Field(default=None, gt=0)
    status: str | None = None


class OrderOut(BaseModel): #schema of what server sends back, includes fields the server set
    model_config = ConfigDict(from_attributes=True) #lets it read straight from a sqlalchemy Order row instead of needing a dict

    id: int
    user_id: int
    product_id: int
    quantity: int
    status: str
    created_at: datetime
