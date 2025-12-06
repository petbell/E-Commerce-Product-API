
from typing import Annotated
from  fastapi import Depends
from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy.orm import sessionmaker
#from app.core. config import settings


# ============= DATABASE SETUP =============
sqlite_url = "sqlite:///store_db.db"
connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args, echo=False)

def create_db_and_table():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session

SessionDep = Annotated[Session, Depends(get_session)]
