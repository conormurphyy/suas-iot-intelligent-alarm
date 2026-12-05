# Users Routes

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from api import models
from api.database import get_db
from api.schemas import Token, UserCreate, UserPublic, UserPrivate, UserUpdate
from auth import create_access_token, CurrentUser
from datetime import timedelta
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from auth import hash_password, verify_password, verify_access_token
from config import settings
router = APIRouter(prefix="/api/users", tags=["Users"])


# Create User
@router.post("/", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db: Annotated[Session, Depends(get_db)]):
    result = db.execute(select(models.User).where(func.lower(models.User.username) == func.lower(user.username)))
    existing_user = result.scalars().first()
    if existing_user:
        raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail="Username already exists")
    result = db.execute(select(models.User).where(func.lower(models.User.email) == func.lower(user.email)))
    existing_email = result.scalars().first()
    if existing_email:
        raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST, detail="Email already exists")
    
    new_user = models.User(
        username=user.username,
        email=user.email.lower(),
        password_hash=hash_password(user.password),
        image_file=user.image_file,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/token", response_model=Token)
async def login_for_access_token(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: Annotated[Session, Depends(get_db)]):
    # Look up the user by their email address (case-insensitive)
    # Note: OAuth2PasswordRequestForm uses "username" field for email                              (email)
    result = await db.execute(select(models.User).where(func.lower(models.User.email) == form_data.username.lower()))
    user = result.scalars().first()
    # Verify the user exists and the password is correct
    # Don't reveal whether the email or password was incorrect for security reasons

    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    # Create an access token with the user_id as the subject
    access_token_expires = timedelta(minutes=settings.access_token_expires_minutes)
    access_token = create_access_token(data={"sub": str(user.id)}, expires_delta=access_token_expires)

    return Token(access_token=access_token, token_type="bearer")

@router.get("/me", response_model=UserPrivate)
async def get_current_user(current_user: CurrentUser):
    return current_user

# Get User by ID
@router.get("/{user_id}", response_model=UserPublic)
def get_user(user_id: int, db: Annotated[Session, Depends(get_db)]):
    result = db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if user:
        return user
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id {user_id} not found")


# Get All Users
@router.get("/", response_model=list[UserPublic])
def get_all_users(db: Annotated[Session, Depends(get_db)]):
    result = db.execute(select(models.User))
    users = result.scalars().all()
    if not users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No users found")
    return users


# Update User Full
@router.put("/{user_id}", response_model=UserPrivate)
def update_user(user_id: int, user_update: UserUpdate, db: Annotated[Session, Depends(get_db)]):
    result = db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user_update.username is not None and user_update.username != user.username:
        result = db.execute(select(models.User).where(models.User.username == user_update.username))
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST,
                                detail="Username already exists")
    if user_update.email is not None and user_update.email != user.email:
        result = db.execute(select(models.User).where(models.User.email == user_update.email))
        existing_email = result.scalars().first()
        if existing_email:
            raise HTTPException(status_code = status.HTTP_400_BAD_REQUEST,
                                detail="Email already exists")
    if user_update.username is not None:
        user.username = user_update.username
    if user_update.email is not None:
        user.email = user_update.email
    if user_update.password is not None:
        user.password = user_update.password
    if user_update.image_file is not None:
        user.image_file = user_update.image_file
    db.commit()
    db.refresh(user)
    return user


# Update User Partial
@router.patch("/{user_id}", response_model=UserPrivate)
def update_user_partial(current_user: CurrentUser, user_id: int, user: UserUpdate, db: Annotated[Session, Depends(get_db)]):
    if user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this user")
    
    result = db.execute(select(models.User).where(models.User.id == user_id))
    existing_user = result.scalars().first()

    if existing_user:
        if user.username is not None:
            existing_user.username = user.username
        if user.email is not None:
            existing_user.email = user.email
        if user.password is not None:
            existing_user.password = user.password
        if user.image_file is not None:
            existing_user.image_file = user.image_file
        db.commit()
        db.refresh(existing_user)
        return existing_user
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id {user_id} not found")


# Delete User
@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(current_user: CurrentUser, user_id: int, db: Annotated[Session, Depends(get_db)]):
    if user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this user")

    result = db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id {user_id} not found")
    db.delete(user)
    db.commit()
    return
    