"""
Pydantic schemas for ML predictions and recommendations.
Handles income forecasts, budget tiers, and reserve strategies.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class IncomePrediction(BaseModel):
    """Income forecast with percentiles"""
    p10_income: float = Field(..., description="Worst-case income (10th percentile)")
    p50_income: float = Field(..., description="Median income (50th percentile)")
    p90_income: float = Field(..., description="Best-case income (90th percentile)")
    confidence_score: float = Field(..., ge=0, le=1, description="Prediction confidence")


class BudgetTier(BaseModel):
    """Budget recommendation for a specific tier"""
    tier_name: str  # "Survival", "Comfortable", "Surplus"
    total_budget: float
    recommended_allocation: dict[str, float]  # Category -> Amount mapping
    reserve_contribution: float
    discretionary_spending: float


class ReserveStrategy(BaseModel):
    """Four-layer reserve fund recommendations"""
    immediate_access: dict = Field(
        ...,
        description="1 week expenses in savings account"
    )
    short_term_buffer: dict = Field(
        ...,
        description="3 weeks in liquid funds"
    )
    stability_fund: dict = Field(
        ...,
        description="2-3 months in fixed deposits"
    )
    opportunity_fund: dict = Field(
        ...,
        description="Skill development and growth"
    )
    
    @staticmethod
    def create_layer(target: float, current: float, progress: float) -> dict:
        return {
            "target_amount": target,
            "current_amount": current,
            "progress_percentage": progress,
            "remaining": max(0, target - current)
        }


class PredictionResponse(BaseModel):
    """Complete prediction response for a user"""
    id: int
    user_id: int
    prediction_month: int
    prediction_year: int
    
    income_forecast: IncomePrediction
    budget_tiers: dict[str, BudgetTier]  # "survival", "comfortable", "surplus"
    reserve_strategy: ReserveStrategy
    
    recommended_tier: str  # Which tier user should follow this month
    model_version: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class PredictionRequest(BaseModel):
    """Request schema for generating predictions"""
    forecast_months: int = Field(default=3, ge=1, le=12, description="Number of months to forecast")
    include_reserve_strategy: bool = True
