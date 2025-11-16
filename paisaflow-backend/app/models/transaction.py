"""
Transaction model for income and expense tracking.
Supports multiple ingestion methods: manual, OCR, SMS, voice.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Enum, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base
import enum


class TransactionType(str, enum.Enum):
    INCOME = "income"
    EXPENSE = "expense"


class TransactionSource(str, enum.Enum):
    MANUAL = "manual"
    OCR = "ocr"
    SMS = "sms"
    VOICE = "voice"
    API = "api"


class TransactionCategory(str, enum.Enum):
    # Income categories
    GIG_WORK = "gig_work"
    FREELANCE = "freelance"
    DAILY_WAGE = "daily_wage"
    COMMISSION = "commission"
    OTHER_INCOME = "other_income"
    
    # Expense categories
    FOOD = "food"
    TRANSPORT = "transport"
    RENT = "rent"
    UTILITIES = "utilities"
    HEALTHCARE = "healthcare"
    ENTERTAINMENT = "entertainment"
    SAVINGS = "savings"
    INVESTMENT = "investment"
    OTHER_EXPENSE = "other_expense"


class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Transaction Details
    amount = Column(Float, nullable=False)
    transaction_type = Column(Enum(TransactionType), nullable=False)
    category = Column(Enum(TransactionCategory), nullable=False)
    description = Column(Text)
    
    # Source Information
    source = Column(Enum(TransactionSource), default=TransactionSource.MANUAL)
    source_metadata = Column(Text)  # JSON string with source-specific data
    
    # Payment Details
    payment_method = Column(String)  # "cash", "upi", "card", "bank_transfer"
    is_recurring = Column(Boolean, default=False)
    
    # Date/Time
    transaction_date = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Validation & Processing
    is_validated = Column(Boolean, default=True)
    needs_review = Column(Boolean, default=False)
    
    # Relationships
    user = relationship("User", back_populates="transactions")
