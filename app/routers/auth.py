from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app.database import get_db
from app.models import User
from app.schemas import (
    UserCreate, UserOut, LoginRequest, VerifyEmailRequest,
    ForgotPasswordRequest, ResetPasswordRequest
)
from app import utils

router = APIRouter(prefix="/auth", tags=["Authentication"])

# REGISTER
@router.post("/register", response_model=UserOut)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    code = utils.generate_code()
    db_user = User(
        email=user.email,
        hashed_password=utils.hash_password(user.password),
        verify_code=code
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    print(f"Verification code for {user.email}: {code}")
    return db_user


# VERIFY EMAIL
@router.post("/verify-email")
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user or user.verify_code != data.code:
        raise HTTPException(status_code=400, detail="Invalid verification code")
    user.is_verified = True
    user.verify_code = None
    db.commit()
    return {"message": "Email Verified"}


# LOGIN
@router.post("/login")
def login(creds: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == creds.email).first()
    if not user or not utils.verify_password(creds.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid Credentials")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    token = utils.create_access_token({"sub": user.email})
    return {"access_token": token, "token_type": "bearer"}


# FORGOT PASSWORD
@router.post("/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    code = utils.generate_code()
    user.reset_code = code
    user.reset_expires_at = datetime.utcnow() + timedelta(minutes=15)
    db.commit()
    print(f"Password reset code for {req.email}: {code}")
    return {"message": "Reset code sent to your email"}


# RESET PASSWORD
@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.reset_code != req.code:
        raise HTTPException(status_code=400, detail="Invalid reset code")
    if user.reset_expires_at and user.reset_expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Reset code expired")
    user.hashed_password = utils.hash_password(req.new_password)
    user.reset_code = None
    user.reset_expires_at = None
    db.commit()
    return {"message": "Password updated"}