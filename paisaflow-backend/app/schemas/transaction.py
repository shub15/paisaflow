"""
Pydantic schemas for transaction management.
Supports income/expense tracking with validation.
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from enum import Enum


class TransactionType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"


class TransactionSource(str, Enum):
    MANUAL = "manual"
    OCR = "ocr"
    SMS = "sms"
    VOICE = "voice"
    API = "api"


class TransactionCategory(str, Enum):
    # Income
    GIG_WORK = "gig_work"
    FREELANCE = "freelance"
    DAILY_WAGE = "daily_wage"
    COMMISSION = "commission"
    OTHER_INCOME = "other_income"
    
    # Expense
    FOOD = "food"
    TRANSPORT = "transport"
    RENT = "rent"
    UTILITIES = "utilities"
    HEALTHCARE = "healthcare"
    ENTERTAINMENT = "entertainment"
    SAVINGS = "savings"
    INVESTMENT = "investment"
    OTHER_EXPENSE = "other_expense"


class TransactionBase(BaseModel):
    """Base transaction schema"""
    amount: float = Field(..., gt=0, description="Amount must be positive")
    transaction_type: TransactionType
    category: TransactionCategory
    description: Optional[str] = Field(None, max_length=500)
    transaction_date: datetime
    payment_method: Optional[str] = None
    is_recurring: bool = False


class TransactionCreate(TransactionBase):
    """Schema for creating a transaction manually"""
    pass


class TransactionUpdate(BaseModel):
    """Schema for updating a transaction"""
    amount: Optional[float] = Field(None, gt=0)
    category: Optional[TransactionCategory] = None
    description: Optional[str] = Field(None, max_length=500)
    transaction_date: Optional[datetime] = None
    payment_method: Optional[str] = None
    is_recurring: Optional[bool] = None


class TransactionResponse(TransactionBase):
    """Schema for transaction response"""
    id: int
    user_id: int
    source: TransactionSource
    is_validated: bool
    needs_review: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class TransactionSummary(BaseModel):
    """Summary statistics for transactions"""
    total_income: float
    total_expenses: float
    net_savings: float
    transaction_count: int
    avg_daily_income: float
    avg_daily_expense: float
    period_start: datetime
    period_end: datetime


class BulkTransactionUpload(BaseModel):
    """Schema for bulk transaction upload (OCR result)"""
    transactions: list[TransactionCreate]
    source: TransactionSource
    source_file: Optional[str] = None
