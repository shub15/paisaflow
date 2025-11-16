"""
Authentication API endpoints.
Handles user registration, login, and token management.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..schemas.user import UserCreate, UserResponse
from ..schemas.auth import Token, LoginResponse
from ..services.auth_service import AuthService
from ..utils.security import get_current_user
from ..models.user import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new user account.
    
    - **email**: Valid email address (must be unique)
    - **password**: Minimum 8 characters with uppercase, lowercase, and digit
    - **full_name**: User's full name
    - **phone**: Optional phone number
    - **occupation**: Optional occupation type
    """
    return await AuthService.register_user(user_data, db)


@router.post("/login", response_model=LoginResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """
    Login with email and password to receive JWT access token.
    
    - **username**: User's email (OAuth2 spec uses 'username' field)
    - **password**: User's password
    
    Returns JWT token that must be included in Authorization header:
    `Authorization: Bearer <token>`
    """
    # Authenticate user
    user = await AuthService.authenticate_user(form_data.username, form_data.password, db)
    
    # Generate token
    token = AuthService.create_user_token(user)
    
    # Return token with user info
    return LoginResponse(
        access_token=token.access_token,
        token_type=token.token_type,
        user=UserResponse.model_validate(user).model_dump()
    )


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """
    Logout current user.
    
    Note: JWT tokens are stateless, so logout is client-side.
    Client should discard the token. For enhanced security,
    implement token blacklisting with Redis.
    """
    return {
        "message": "Successfully logged out",
        "detail": "Please discard your access token on the client side"
    }


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """
    Get current authenticated user's profile information.
    
    Requires valid JWT token in Authorization header.
    """
    return UserResponse.model_validate(current_user)


@router.post("/refresh", response_model=Token)
async def refresh_token(current_user: User = Depends(get_current_user)):
    """
    Refresh JWT access token for current user.
    
    Use this endpoint to get a new token before the current one expires.
    Requires valid (non-expired) token in Authorization header.
    """
    return AuthService.create_user_token(current_user)
