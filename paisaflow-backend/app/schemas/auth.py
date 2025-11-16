"""
Pydantic schemas for authentication endpoints.
Handles login, token management, and password operations.
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class Token(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # Seconds until expiration


class TokenData(BaseModel):
    """Data stored in JWT token payload"""
    user_id: Optional[int] = None
    email: Optional[str] = None


class LoginRequest(BaseModel):
    """Schema for user login"""
    email: EmailStr
    password: str = Field(..., min_length=1)


class LoginResponse(BaseModel):
    """Response after successful login"""
    access_token: str
    token_type: str = "bearer"
    user: dict  # UserResponse serialized


class PasswordReset(BaseModel):
    """Schema for password reset request"""
    email: EmailStr


class PasswordChange(BaseModel):
    """Schema for changing password"""
    old_password: str
    new_password: str = Field(..., min_length=8, max_length=100)


class RefreshToken(BaseModel):
    """Schema for token refresh"""
    refresh_token: str
