"""
Pydantic schemas for user-related API requests and responses.
Provides validation, serialization, and documentation.
"""
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime
from enum import Enum


class SubscriptionTier(str, Enum):
    FREE = "free"
    PREMIUM = "premium"


class UserPreferences(BaseModel):
    """User preferences for notifications and recommendations"""
    notification_enabled: bool = True
    whatsapp_alerts: bool = False
    email_alerts: bool = True
    language: str = "en"
    currency: str = "INR"
    risk_tolerance: str = "moderate"  # "conservative", "moderate", "aggressive"


class UserBase(BaseModel):
    """Base user schema with common fields"""
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: Optional[str] = Field(None, pattern=r"^\+?[1-9]\d{9,14}$")
    occupation: Optional[str] = None
    preferred_language: str = "en"


class UserCreate(UserBase):
    """Schema for user registration"""
    password: str = Field(..., min_length=8, max_length=100)
    
    @validator('password')
    def validate_password(cls, v):
        """Ensure password meets security requirements"""
        if not any(char.isdigit() for char in v):
            raise ValueError('Password must contain at least one digit')
        if not any(char.isupper() for char in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(char.islower() for char in v):
            raise ValueError('Password must contain at least one lowercase letter')
        return v


class UserUpdate(BaseModel):
    """Schema for updating user profile"""
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    occupation: Optional[str] = None
    preferred_language: Optional[str] = None
    preferences: Optional[UserPreferences] = None


class UserResponse(UserBase):
    """Schema for user response (excludes sensitive data)"""
    id: int
    subscription_tier: SubscriptionTier
    is_active: bool
    is_verified: bool
    onboarding_completed: bool
    avg_monthly_income: float
    income_volatility_score: float
    created_at: datetime
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True  # Pydantic v2 (was orm_mode in v1)


class UserProfile(BaseModel):
    """Detailed user profile with financial summary"""
    id: int
    email: EmailStr
    full_name: str
    phone: Optional[str]
    occupation: Optional[str]
    subscription_tier: SubscriptionTier
    avg_monthly_income: float
    income_volatility_score: float
    total_transactions: int
    total_income: float
    total_expenses: float
    created_at: datetime
    
    class Config:
        from_attributes = True
