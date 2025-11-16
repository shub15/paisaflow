"""
Authentication service layer.
Handles user registration, login, and token generation.
"""
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from ..models.user import User
from ..schemas.user import UserCreate, UserResponse
from ..schemas.auth import Token
from ..utils.security import verify_password, get_password_hash, create_access_token
from ..config import get_settings

settings = get_settings()


class AuthService:
    """Service class for authentication operations"""
    
    @staticmethod
    async def register_user(user_data: UserCreate, db: AsyncSession) -> UserResponse:
        """
        Register a new user.
        
        Args:
            user_data: User registration data
            db: Database session
        
        Returns:
            UserResponse object
        
        Raises:
            HTTPException: If email or phone already exists
        """
        # Check if email exists
        result = await db.execute(select(User).where(User.email == user_data.email))
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Check if phone exists (if provided)
        if user_data.phone:
            result = await db.execute(select(User).where(User.phone == user_data.phone))
            if result.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phone number already registered"
                )
        
        # Create new user
        hashed_password = get_password_hash(user_data.password)
        new_user = User(
            email=user_data.email,
            phone=user_data.phone,
            full_name=user_data.full_name,
            occupation=user_data.occupation,
            preferred_language=user_data.preferred_language,
            hashed_password=hashed_password,
            is_active=True,
            is_verified=False,
            onboarding_completed=False
        )
        
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        
        return UserResponse.model_validate(new_user)
    
    @staticmethod
    async def authenticate_user(email: str, password: str, db: AsyncSession) -> User:
        """
        Authenticate user with email and password.
        
        Args:
            email: User email
            password: Plain text password
            db: Database session
        
        Returns:
            User object if authentication successful
        
        Raises:
            HTTPException: If credentials are invalid
        """
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )
        
        if not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive"
            )
        
        # Update last login
        user.last_login = datetime.utcnow()
        await db.commit()
        
        return user
    
    @staticmethod
    def create_user_token(user: User) -> Token:
        """
        Create JWT access token for authenticated user.
        
        Args:
            user: User object
        
        Returns:
            Token object with access token
        """
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"user_id": user.id, "email": user.email},
            expires_delta=access_token_expires
        )
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
