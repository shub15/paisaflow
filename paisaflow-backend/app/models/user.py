"""
User model for authentication and profile management.
Stores user credentials, subscription status, and preferences.
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum, Float, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base
import enum


class SubscriptionTier(str, enum.Enum):
    FREE = "free"
    PREMIUM = "premium"


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    
    # Profile
    full_name = Column(String, nullable=False)
    occupation = Column(String)  # "gig_worker", "freelancer", "vendor"
    preferred_language = Column(String, default="en")
    
    # Subscription
    subscription_tier = Column(Enum(SubscriptionTier), default=SubscriptionTier.FREE)
    subscription_expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # User State
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    onboarding_completed = Column(Boolean, default=False)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True))
    
    # Income Profile (cached for quick access)
    avg_monthly_income = Column(Float, default=0.0)
    income_volatility_score = Column(Float, default=0.0)  # 0-100
    
    # Preferences (JSON)
    preferences = Column(JSON, default={})
    
    # Relationships
    transactions = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    behavior_logs = relationship("UserBehaviorLog", back_populates="user", cascade="all, delete-orphan")
    reserve = relationship("Reserve", back_populates="user", uselist=False, cascade="all, delete-orphan")
    budget_tiers = relationship("BudgetTier", back_populates="user", cascade="all, delete-orphan")

