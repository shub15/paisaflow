"""
Pydantic schemas for Reserve models.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ReserveBase(BaseModel):
    """Base schema for reserve data"""
    immediate_access_balance: float = Field(default=0.0, ge=0)
    short_term_buffer_balance: float = Field(default=0.0, ge=0)
    stability_fund_balance: float = Field(default=0.0, ge=0)
    opportunity_fund_balance: float = Field(default=0.0, ge=0)


class ReserveTargets(BaseModel):
    """Reserve target amounts"""
    immediate_access_target: float = Field(ge=0)
    short_term_buffer_target: float = Field(ge=0)
    stability_fund_target: float = Field(ge=0)
    opportunity_fund_target: float = Field(ge=0)


class ReserveStatus(ReserveBase, ReserveTargets):
    """Complete reserve status with balances and targets"""
    total_balance: float
    total_target: float
    completion_percentage: float
    last_allocation_date: Optional[datetime]
    last_withdrawal_date: Optional[datetime]
    
    class Config:
        from_attributes = True


class ReserveLayerStatus(BaseModel):
    """Status of a single reserve layer"""
    layer: str
    name: str
    description: str
    balance: float
    target: float
    completion_percentage: float
    is_complete: bool


class ReserveAllocation(BaseModel):
    """Request to allocate funds to a reserve layer"""
    layer: str = Field(..., description="Layer name: immediate_access, short_term_buffer, stability_fund, opportunity_fund")
    amount: float = Field(..., gt=0, description="Amount to allocate")
    note: Optional[str] = Field(None, max_length=500)


class ReserveWithdrawal(BaseModel):
    """Request to withdraw funds from a reserve layer"""
    layer: str = Field(..., description="Layer name")
    amount: float = Field(..., gt=0, description="Amount to withdraw")
    reason: str = Field(..., max_length=200, description="Reason for withdrawal")
    note: Optional[str] = Field(None, max_length=500)


class ReserveTransactionResponse(BaseModel):
    """Response for reserve transaction"""
    id: int
    transaction_type: str
    layer: str
    amount: float
    reason: Optional[str]
    note: Optional[str]
    balance_after: float
    transaction_date: datetime
    
    class Config:
        from_attributes = True


class ReserveRecommendation(BaseModel):
    """Recommended reserve allocation"""
    available_amount: float
    recommendations: dict = Field(
        ...,
        description="Recommended allocation per layer",
        example={
            "immediate_access": 1000.0,
            "short_term_buffer": 500.0,
            "stability_fund": 0.0,
            "opportunity_fund": 0.0
        }
    )
    rationale: str
    priority_layer: str
