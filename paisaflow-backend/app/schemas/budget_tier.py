"""
Pydantic schemas for Budget Tier models.
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, List
from datetime import datetime


class BudgetTierBase(BaseModel):
    """Base budget tier thresholds"""
    survival_budget: float = Field(..., ge=0, description="Budget based on P10 income")
    comfortable_budget: float = Field(..., ge=0, description="Budget based on P50 income")
    surplus_budget: float = Field(..., ge=0, description="Budget based on P90 income")


class BudgetTierStatus(BudgetTierBase):
    """Current budget tier status"""
    month: int = Field(..., ge=1, le=12)
    year: int
    current_tier: str = Field(..., description="Current tier: survival, comfortable, or surplus")
    month_to_date_income: float
    month_to_date_expenses: float
    net_income: float
    recommended_spending_limit: Optional[float]
    recommended_daily_limit: Optional[float]
    days_remaining_in_month: Optional[int]
    
    class Config:
        from_attributes = True


class BudgetTierForecast(BaseModel):
    """Forecasted budget tiers for future months"""
    month: int
    year: int
    predicted_tier: str
    survival_budget: float
    comfortable_budget: float
    surplus_budget: float
    confidence: float = Field(..., ge=0, le=1)


class ExpenseCheck(BaseModel):
    """Request to check expense impact"""
    amount: float = Field(..., gt=0, description="Expense amount")
    category: Optional[str] = Field(None, description="Expense category")


class ExpenseCheckResult(BaseModel):
    """Result of expense impact check"""
    current_tier: str
    tier_after_expense: str
    tier_will_change: bool
    is_affordable: bool
    impact_percentage: float
    remaining_budget: float
    message: str


class BudgetTierHistory(BaseModel):
    """Historical budget tier performance"""
    month: int
    year: int
    tier: str
    total_income: float
    total_expenses: float
    savings_rate: float
    tier_changes: int


class BudgetTierAnalytics(BaseModel):
    """Analytics for budget tier performance"""
    current_month: BudgetTierStatus
    tier_distribution: Dict[str, int] = Field(
        ...,
        description="Count of days in each tier",
        example={"survival": 10, "comfortable": 15, "surplus": 5}
    )
    average_tier: str
    best_performing_month: Optional[Dict]
    worst_performing_month: Optional[Dict]
    recommendations: List[str]


class BudgetTierCreate(BaseModel):
    """Create new budget tier entry"""
    month: int = Field(..., ge=1, le=12)
    year: int
    survival_budget: float = Field(..., ge=0)
    comfortable_budget: float = Field(..., ge=0)
    surplus_budget: float = Field(..., ge=0)


class BudgetTierUpdate(BaseModel):
    """Update budget tier"""
    month_to_date_income: Optional[float] = Field(None, ge=0)
    month_to_date_expenses: Optional[float] = Field(None, ge=0)
    current_tier: Optional[str] = None
