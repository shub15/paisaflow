"""
Budget Tier API Router - Endpoints for three-tier budget management.
Handles tier status, expense checking, forecasting, and analytics.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from ..database import get_db
from ..models.user import User
from ..services.budget_tier_service import BudgetTierService
from ..schemas.budget_tier import (
    BudgetTierStatus,
    BudgetTierForecast,
    ExpenseCheck,
    ExpenseCheckResult,
    BudgetTierHistory
)
from ..utils.security import get_current_active_user

router = APIRouter(prefix="/budget-tiers", tags=["Budget Tiers"])


@router.get("/current", response_model=dict)
async def get_current_tier(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current month's budget tier status.
    
    Returns comprehensive information including:
    - Current tier (survival, comfortable, or surplus)
    - Budget thresholds for all three tiers
    - Month-to-date income and expenses
    - Recommended spending limits
    - Days remaining in month
    
    **Budget Tiers**:
    - **Survival**: Based on P10 income (worst case) - Essential expenses only
    - **Comfortable**: Based on P50 income (median) - Balanced spending
    - **Surplus**: Based on P90 income (best case) - Save and invest
    """
    try:
        service = BudgetTierService(db)
        tier_status = await service.get_current_tier_status(current_user.id)
        return tier_status
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve budget tier status: {str(e)}"
        )


@router.post("/check-expense", response_model=ExpenseCheckResult)
async def check_expense_impact(
    expense: ExpenseCheck,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Check the impact of a potential expense on your budget tier.
    
    **Use this before making a purchase** to understand:
    - Whether the expense is affordable
    - If it will change your budget tier
    - Impact as percentage of income
    - Remaining budget after expense
    
    **Request Body**:
    ```json
    {
        "amount": 2000.0,
        "category": "entertainment"
    }
    ```
    
    **Returns**: Detailed impact analysis with recommendation
    """
    try:
        service = BudgetTierService(db)
        impact = await service.check_expense_impact(current_user.id, expense)
        return impact
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check expense impact: {str(e)}"
        )


@router.get("/forecast", response_model=List[BudgetTierForecast])
async def get_tier_forecast(
    months_ahead: int = Query(default=3, ge=1, le=12),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get forecasted budget tiers for future months.
    
    Uses LSTM income predictions to forecast likely budget tier
    for upcoming months.
    
    **Query Parameters**:
    - months_ahead: Number of months to forecast (1-12, default: 3)
    
    **Returns**: List of forecasted tiers with confidence scores
    
    **Example**: `/budget-tiers/forecast?months_ahead=6`
    """
    try:
        service = BudgetTierService(db)
        forecasts = await service.get_tier_forecast(current_user.id, months_ahead)
        return forecasts
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate forecast: {str(e)}"
        )


@router.get("/history", response_model=List[dict])
async def get_tier_history(
    months_back: int = Query(default=6, ge=1, le=24),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get historical budget tier performance.
    
    **Query Parameters**:
    - months_back: Number of months to retrieve (1-24, default: 6)
    
    **Returns**: Historical data including:
    - Tier for each month
    - Income and expenses
    - Savings rate
    - Tier change frequency
    
    **Example**: `/budget-tiers/history?months_back=12`
    """
    try:
        service = BudgetTierService(db)
        history = await service.get_tier_history(current_user.id, months_back)
        return history
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve history: {str(e)}"
        )


@router.get("/analytics", response_model=dict)
async def get_tier_analytics(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get comprehensive budget tier analytics.
    
    **Returns**:
    - Tier distribution (days spent in each tier)
    - Average tier
    - Best and worst performing months
    - Personalized recommendations
    - Savings trends
    """
    try:
        service = BudgetTierService(db)
        
        # Get current status
        current_status = await service.get_current_tier_status(current_user.id)
        
        # Get historical data
        history = await service.get_tier_history(current_user.id, months_back=6)
        
        # Calculate analytics
        if history:
            tier_counts = {}
            total_savings = 0
            total_income = 0
            
            for month_data in history:
                tier = month_data['tier']
                tier_counts[tier] = tier_counts.get(tier, 0) + 1
                total_savings += month_data['net_income']
                total_income += month_data['total_income']
            
            # Find best and worst months
            best_month = max(history, key=lambda x: x['savings_rate']) if history else None
            worst_month = min(history, key=lambda x: x['savings_rate']) if history else None
            
            # Calculate average tier
            tier_scores = {'survival': 1, 'comfortable': 2, 'surplus': 3}
            avg_score = sum(tier_scores.get(m['tier'], 1) for m in history) / len(history)
            if avg_score >= 2.5:
                avg_tier = 'surplus'
            elif avg_score >= 1.5:
                avg_tier = 'comfortable'
            else:
                avg_tier = 'survival'
            
            # Generate recommendations
            recommendations = []
            if current_status['current_tier'] == 'survival':
                recommendations.append("Focus on increasing income sources")
                recommendations.append("Reduce non-essential expenses")
                recommendations.append("Build emergency fund when possible")
            elif current_status['current_tier'] == 'comfortable':
                recommendations.append("Maintain current spending habits")
                recommendations.append("Allocate surplus to reserves")
                recommendations.append("Consider skill development investments")
            else:  # surplus
                recommendations.append("Excellent! Maximize reserve contributions")
                recommendations.append("Invest in long-term growth")
                recommendations.append("Consider opportunity fund allocation")
            
            overall_savings_rate = (total_savings / total_income * 100) if total_income > 0 else 0
            
            return {
                "current_month": current_status,
                "tier_distribution": tier_counts,
                "average_tier": avg_tier,
                "best_performing_month": {
                    "month": best_month['month'],
                    "year": best_month['year'],
                    "tier": best_month['tier'],
                    "savings_rate": best_month['savings_rate']
                } if best_month else None,
                "worst_performing_month": {
                    "month": worst_month['month'],
                    "year": worst_month['year'],
                    "tier": worst_month['tier'],
                    "savings_rate": worst_month['savings_rate']
                } if worst_month else None,
                "overall_savings_rate": overall_savings_rate,
                "recommendations": recommendations,
                "months_analyzed": len(history)
            }
        else:
            return {
                "current_month": current_status,
                "tier_distribution": {},
                "average_tier": current_status['current_tier'],
                "recommendations": ["Start tracking your income and expenses to get personalized insights"],
                "months_analyzed": 0
            }
            
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate analytics: {str(e)}"
        )


@router.get("/spending-limit", response_model=dict)
async def get_spending_limit(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get recommended daily and monthly spending limits.
    
    Calculates safe spending limits based on:
    - Current budget tier
    - Month-to-date income and expenses
    - Days remaining in month
    
    **Returns**:
    - Daily spending limit
    - Monthly spending limit
    - Already spent amount
    - Remaining budget
    """
    try:
        service = BudgetTierService(db)
        tier_status = await service.get_current_tier_status(current_user.id)
        
        return {
            "current_tier": tier_status['current_tier'],
            "daily_limit": tier_status.get('recommended_daily_limit', 0),
            "monthly_limit": tier_status.get('recommended_spending_limit', 0),
            "spent_so_far": tier_status['month_to_date_expenses'],
            "remaining_budget": tier_status['month_to_date_income'] - tier_status['month_to_date_expenses'],
            "days_remaining": tier_status.get('days_remaining_in_month', 0)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to calculate spending limit: {str(e)}"
        )


@router.get("/progress", response_model=dict)
async def get_tier_progress(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get progress towards next budget tier.
    
    Shows how much more income is needed to reach the next tier
    and estimated timeline.
    
    **Returns**:
    - Current tier
    - Next tier
    - Income needed for next tier
    - Progress percentage
    - Estimated days to next tier (if trending positively)
    """
    try:
        service = BudgetTierService(db)
        tier_status = await service.get_current_tier_status(current_user.id)
        
        current_tier = tier_status['current_tier']
        current_income = tier_status['month_to_date_income']
        
        # Determine next tier and required income
        if current_tier == 'survival':
            next_tier = 'comfortable'
            required_income = tier_status['comfortable_budget']
        elif current_tier == 'comfortable':
            next_tier = 'surplus'
            required_income = tier_status['surplus_budget']
        else:  # surplus
            next_tier = None
            required_income = None
        
        if next_tier:
            income_needed = required_income - current_income
            progress_percentage = (current_income / required_income * 100) if required_income > 0 else 0
            
            return {
                "current_tier": current_tier,
                "next_tier": next_tier,
                "current_income": current_income,
                "required_income": required_income,
                "income_needed": max(0, income_needed),
                "progress_percentage": min(100, progress_percentage),
                "message": f"You need ₹{income_needed:.2f} more to reach {next_tier} tier" if income_needed > 0 else f"Congratulations! You've reached {next_tier} tier!"
            }
        else:
            return {
                "current_tier": current_tier,
                "next_tier": None,
                "current_income": current_income,
                "message": "🎉 You're at the highest tier! Focus on building reserves and investing."
            }
            
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to calculate progress: {str(e)}"
        )
