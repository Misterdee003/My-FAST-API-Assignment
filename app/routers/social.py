# app/routers/social.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models, schemas, utils
from fastapi.security import OAuth2PasswordBearer
import jwt

router = APIRouter(tags=["Social"])

# OAuth2 scheme for reading token from Authorization header: "Bearer <token>"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """
    Decode JWT from Authorization header and return the User model instance.
    Raises 401 if invalid / expired / user not found.
    """
    try:
        payload = jwt.decode(token, utils.SECRET_KEY, algorithms=[utils.ALGORITHM])
        email: str = payload.get("sub")
        if not email:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


# ----------------- TWEETS -----------------
@router.post("/tweets/", response_model=schemas.TweetOut)
def create_tweet(payload: schemas.TweetCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Create a tweet for the authenticated user.
    """
    tweet = models.Tweet(content=payload.content, owner_id=current_user.id)
    db.add(tweet)
    db.commit()
    db.refresh(tweet)
    return tweet


@router.get("/tweets/user/{user_id}", response_model=List[schemas.TweetOut])
def get_user_tweets(user_id: int, skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """
    Get tweets by a specific user (paginated).
    """
    return db.query(models.Tweet).filter(models.Tweet.owner_id == user_id).order_by(models.Tweet.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/tweets/feed", response_model=List[schemas.TweetOut])
def get_home_feed(skip: int = 0, limit: int = 10, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Home feed: tweets by users the current user follows (plus optionally the user's own tweets).
    """
    # get list of IDs the user follows
    following = db.query(models.Follow).filter(models.Follow.follower_id == current_user.id).all()
    following_ids = [f.following_id for f in following]

    # include own tweets so feed is not empty
    user_ids = following_ids + [current_user.id]

    tweets = db.query(models.Tweet).filter(models.Tweet.owner_id.in_(user_ids)).order_by(models.Tweet.created_at.desc()).offset(skip).limit(limit).all()
    return tweets


# ----------------- FOLLOW -----------------
@router.post("/users/{user_id}/follow")
def follow_user(user_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Follow another user.
    """
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")

    # ensure target exists
    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    # check existing follow
    existing = db.query(models.Follow).filter(models.Follow.follower_id == current_user.id, models.Follow.following_id == user_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already following")

    follow = models.Follow(follower_id=current_user.id, following_id=user_id)
    db.add(follow)
    db.commit()
    return {"message": "Now following user"}


@router.delete("/users/{user_id}/follow")
def unfollow_user(user_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Unfollow a user.
    """
    existing = db.query(models.Follow).filter(models.Follow.follower_id == current_user.id, models.Follow.following_id == user_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Not following")
    db.delete(existing)
    db.commit()
    return {"message": "Unfollowed user"}


# ----------------- LIKE -----------------
@router.post("/tweets/{tweet_id}/like")
def like_tweet(tweet_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Like a tweet.
    """
    tweet = db.query(models.Tweet).filter(models.Tweet.id == tweet_id).first()
    if not tweet:
        raise HTTPException(status_code=404, detail="Tweet not found")

    existing = db.query(models.Like).filter(models.Like.user_id == current_user.id, models.Like.tweet_id == tweet_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already liked")

    like = models.Like(user_id=current_user.id, tweet_id=tweet_id)
    db.add(like)
    db.commit()
    return {"message": "Tweet liked"}


@router.delete("/tweets/{tweet_id}/like")
def unlike_tweet(tweet_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Unlike a tweet.
    """
    existing = db.query(models.Like).filter(models.Like.user_id == current_user.id, models.Like.tweet_id == tweet_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Like not found")
    db.delete(existing)
    db.commit()
    return {"message": "Tweet unliked"}


# ----------------- RETWEET -----------------
@router.post("/tweets/{tweet_id}/retweet")
def retweet(tweet_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Retweet a tweet (creates a Retweet record; not creating a new Tweet copy).
    """
    tweet = db.query(models.Tweet).filter(models.Tweet.id == tweet_id).first()
    if not tweet:
        raise HTTPException(status_code=404, detail="Tweet not found")

    existing = db.query(models.Retweet).filter(models.Retweet.user_id == current_user.id, models.Retweet.tweet_id == tweet_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already retweeted")

    r = models.Retweet(user_id=current_user.id, tweet_id=tweet_id)
    db.add(r)
    db.commit()
    return {"message": "Retweeted"}


# ----------------- PROFILES -----------------
@router.get("/me", response_model=schemas.ProfileOut)
def my_profile(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """
    Return basic profile stats for the authenticated user.
    """
    tweets_count = db.query(models.Tweet).filter(models.Tweet.owner_id == current_user.id).count()
    followers_count = db.query(models.Follow).filter(models.Follow.following_id == current_user.id).count()
    following_count = db.query(models.Follow).filter(models.Follow.follower_id == current_user.id).count()

    return {
        "id": current_user.id,
        "username": getattr(current_user, "username", ""),
        "bio": getattr(current_user, "bio", ""),
        "tweets_count": tweets_count,
        "followers_count": followers_count,
        "following_count": following_count,
    }


@router.get("/users/{user_id}", response_model=schemas.ProfileOut)
def user_profile(user_id: int, db: Session = Depends(get_db)):
    """
    Public profile for any user.
    """
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    tweets_count = db.query(models.Tweet).filter(models.Tweet.owner_id == user_id).count()
    followers_count = db.query(models.Follow).filter(models.Follow.following_id == user_id).count()
    following_count = db.query(models.Follow).filter(models.Follow.follower_id == user_id).count()

    return {
        "id": user.id,
        "username": getattr(user, "username", ""),
        "bio": getattr(user, "bio", ""),
        "tweets_count": tweets_count,
        "followers_count": followers_count,
        "following_count": following_count,
    }