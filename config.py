import os
from dotenv import load_dotenv

load_dotenv()
SECRET_KEY = os.environ["SECRET_KEY"]
if not SECRET_KEY.strip():
    raise ValueError("SECRET_KEY must not be empty")
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=1440
DATABASE_URL= os.environ.get("DATABASE_URL","postgresql://postgres@localhost/finsight")
