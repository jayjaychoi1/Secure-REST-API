import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from jose import JWTError, jwt #used to decode tokens

from passlib.context import CryptContext

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)

def hash_password(plain: str) -> str: #plain is the password in its original form
    return pwd_context.hash(plain)

#will return true is pwds match
def verify_password(plain: str, hashed: str) -> str: 
    return pwd_context.verify(plain, hashed)

#gv token generation
def create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta( #calculating when token should expire
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": str(user_id), 
               "exp": expire
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    
def decode_access_token(token: str) -> int | None: #int -> good, None -> bad
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM] #list
        )
        return int(payload.get("sub")) #sub field storing user id
    except (JWTError, KeyError, ValueError):
        return None
    