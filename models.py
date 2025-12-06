from fastapi import Depends
from database import engine, create_engine, SessionDep
from sqlmodel import SQLModel, Field

class Product (SQLModel, table = True):
    product_id : int | None = Field(default=None, primary_key=True)
    product_name : str  = Field (index=True, unique=True)
    slug : str  = Field (index=True, unique=True)
    in_stock : bool = Field (default= True)
    price : float  = Field()
    tax  : float = Field()