from fastapi import FastAPI
from app.database import Base, engine
from app.routers import auth
from app.routers import auth, social

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

# Include auth router without repeating the prefix
app.include_router(auth.router)
app.include_router(social.router)