from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: EmailStr
    is_verified: bool
    class Config:
        from_attributes = True

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str



    # For Tweets#
class TweetCreate(BaseModel):
    content: str

class TweetOut(BaseModel):
    id: int
    content: str
    owner_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class ProfileOut(BaseModel):
    id: int
    username: str
    bio: Optional[str] = None
    tweets_count: int
    followers_count: int
    following_count: int

    class Config:
        from_attributes = True