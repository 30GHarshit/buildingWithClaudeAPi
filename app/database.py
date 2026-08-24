import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()

Database_url = os.getenv("DATABASE_URL")
engine = create_engine(Database_url)

Session_local = sessionmaker(autocommit =False ,autoflush=False, bind =engine)

Base = declarative_base()

def get_db():    
    db = Session_local()
    try :
        yield db
    finally :
        db.close()
