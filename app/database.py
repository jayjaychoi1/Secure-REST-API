import os #allows python to read env variables

from dotenv import load_dotenv #loads variables from env file
from sqlalchemy import create_engine #creating engine -> engine manages connection app <-> postgresql
from sqlalchemy.orm import declarative_base, sessionmaker #session maker makes a session factory -> creates new session to work with DBs

load_dotenv() #variables from env file becomes available to use 

DATABASE_URL = os.environ["DATABASE_URL"]   # e.g. postgresql://user:pass@localhost:5432/store
engine = create_engine(DATABASE_URL, pool_pre_ping=True) #checks connection before use
SessionLocal = sessionmaker(autoflush=False, autocommit=False, bind=engine) #factory that is used to make a db connection. 
Base = declarative_base() #base class for ORM models. sqlalchemy know which models corresponds to which class


def get_db(): #gives each request its own session, used with Depends(get_db)
    db = SessionLocal() #open a session
    try:
        yield db #the endpoint runs here
    finally:
        db.close() #always closes, even if the endpoint crashed
